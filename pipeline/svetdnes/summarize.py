"""Shrnutí událostí ve 30 jazycích.

1. Anglický základ: jeden požadavek se všemi událostmi → titulek, shrnutí,
   proč je to důležité, místo, kategorie + úvod dne.
2. Překlady: anglický základ (malý JSON) se přeloží po dávkách
   TRANSLATE_BATCH jazyků na požadavek.

Při free tieru Gemini je to 1 + ceil(29 / 4) = 9 požadavků denně. Když cokoli
selže, report vznikne stejně: bez základu extraktivně (původní titulky),
bez překladu jazyka aplikace ukáže angličtinu.

Konfigurace (proměnné prostředí):
  GEMINI_API_KEY        klíč (bez něj se AI přeskočí)
  SVETDNES_LLM_BASE_URL OpenAI-kompatibilní endpoint (výchozí Gemini)
  SVETDNES_MODEL        ID modelu; prázdné = vybere se automaticky
"""

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .categories import CATEGORIES, guess_category
from .models import Event

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
MAX_ARTICLES = 6
MAX_SNIPPET = 350
TRANSLATE_BATCH = 4
PAUSE_S = 6.0

# Stejná sada jako u ostatních aplikací (KdyNaposled, WhereWasI) + angličtina.
LANGUAGES: dict[str, str] = {
    "cs": "Czech", "sk": "Slovak", "pl": "Polish", "hu": "Hungarian", "ro": "Romanian",
    "de": "German", "fr": "French", "es": "Spanish", "pt-BR": "Brazilian Portuguese",
    "it": "Italian", "nl": "Dutch", "sv": "Swedish", "da": "Danish", "nb": "Norwegian Bokmål",
    "fi": "Finnish", "ru": "Russian", "uk": "Ukrainian", "tr": "Turkish", "el": "Greek",
    "ja": "Japanese", "ko": "Korean", "zh-Hans": "Simplified Chinese",
    "zh-Hant": "Traditional Chinese", "ar": "Arabic", "he": "Hebrew", "hi": "Hindi",
    "id": "Indonesian", "th": "Thai", "vi": "Vietnamese",
}

SYSTEM_PROMPT = """You are the editor of a daily digest of the world's most significant news.
Write factual, neutral, plain English. Use only facts present in the source material;
never add, speculate or editorialize. If sources disagree on key facts (casualty
figures, responsibility), say so explicitly. Reply with one valid JSON object only."""

BATCH_PROMPT = """Below are today's {n} most significant events, each with headlines and
standfirsts from different newsrooms. The order is fixed; do not change it.

{blocks}

Return a JSON object:
{{
  "overview": "2-3 sentences introducing the digest: what dominates the world today (do not list everything)",
  "events": [
    {{
      "id": "event id exactly as given",
      "title": "headline, max 90 characters, factual, no trailing period",
      "summary": "2-3 sentences: what happened, where, who is involved - only facts from the sources",
      "why": "one sentence on why it matters - only if the sources support it, otherwise \\"\\"",
      "location": "country or region (e.g. \\"Ukraine\\"), or \\"\\"",
      "category": "one of: {categories}"
    }}
  ]
}}
"events" must contain all {n} events."""

TRANSLATOR_PROMPT = """You are a professional news translator. Translate faithfully and naturally
for native readers, keeping a neutral news register. Use each language's established
names for people and places (e.g. Czech "Kim Čong-un", "Kyjev"; German "Kiew").
Do not add or drop information. Reply with one valid JSON object only."""

TRANSLATE_PROMPT = """Translate this news digest into these languages: {languages}.

{source}

Return a JSON object whose keys are exactly these language codes: {codes}.
Each value: {{"overview": "...", "events": [{{"id": "...", "title": "...", "summary": "...", "why": "...", "location": "..."}}]}}
Keep every id unchanged and translate every event. Empty strings stay empty."""


class AIUnavailable(Exception):
    pass


@dataclass
class Translation:
    overview: str | None = None
    events: dict[str, dict] = field(default_factory=dict)


@dataclass
class SummaryResult:
    overview: str | None
    method: str
    translations: dict[str, Translation] = field(default_factory=dict)


class ChatClient:
    """Minimální klient OpenAI-kompatibilního chat API (bez závislostí)."""

    def __init__(self, base_url: str, key: str, model: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.key = key
        self._last_call = 0.0
        self.model = model or self._pick_model()

    def _request(self, path: str, body: dict | None = None, timeout: int = 180) -> dict:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:300].decode(errors="replace")
            raise AIUnavailable(f"HTTP {exc.code}: {detail}") from exc
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AIUnavailable(f"API nevrátilo JSON: {raw[:120]!r}") from exc

    def _pick_model(self) -> str:
        """Nejnovější obecný „flash“ model – ID se u Googlu mění často."""
        ids = [m.get("id", "") for m in self._request("/models", timeout=30).get("data", [])]
        ids = [i.split("/")[-1] for i in ids]
        bad = ("lite", "image", "tts", "audio", "live", "embedding", "thinking", "exp")
        flash = [i for i in ids if "flash" in i and not any(b in i for b in bad)]
        stable = [i for i in flash if "preview" not in i] or flash
        if not stable:
            raise AIUnavailable(f"žádný vhodný model mezi {ids[:20]}")
        version = lambda i: [int(x) for x in re.findall(r"\d+", i)[:2]] or [0]  # noqa: E731
        return max(stable, key=version)

    def complete_json(self, system: str, user: str, max_tokens: int = 8000) -> dict:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        last: Exception | None = None
        for attempt in range(3):
            wait = PAUSE_S - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            try:
                data = self._request("/chat/completions", body)
                self._last_call = time.monotonic()
                return _parse_json(data["choices"][0]["message"]["content"])
            except (AIUnavailable, KeyError, IndexError, json.JSONDecodeError) as exc:
                self._last_call = time.monotonic()
                last = exc
                transient = isinstance(exc, AIUnavailable) and re.search(r"HTTP (429|5\d\d)", str(exc))
                if not transient and not isinstance(exc, json.JSONDecodeError):
                    break
                time.sleep(20 * (attempt + 1))
        raise AIUnavailable(str(last))


def _parse_json(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?|```$", "", content, flags=re.M).strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", content, re.S)
        if not m:
            raise
        return json.loads(m.group(0))


def _clip(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:-–") + "…"


def _event_block(event: Event) -> str:
    seen, lines = set(), []
    for a in event.articles:
        if a.source.id in seen:
            continue
        seen.add(a.source.id)
        lines.append(f"- [{a.source.name}] {a.title} — {_clip(a.summary, MAX_SNIPPET)}")
        if len(lines) >= MAX_ARTICLES:
            break
    return f"### Event {event.rank} (id: {event.id})\n" + "\n".join(lines)


def apply_extractive(event: Event) -> None:
    rep = event.representative
    event.title = rep.title
    event.summary = _clip(rep.summary or rep.title, 320)
    event.why_it_matters = None
    event.location = None
    event.category = guess_category(" ".join(f"{a.title} {a.summary}" for a in event.articles[:6]))
    event.ai_summary = False


def apply_ai_item(event: Event, item: dict) -> bool:
    title = str(item.get("title", "")).strip().rstrip(".")
    summary = str(item.get("summary", "")).strip()
    if not title or not summary:
        return False
    category = str(item.get("category", "")).strip().lower()
    event.title = _clip(title, 120)
    event.summary = _clip(summary, 700)
    event.why_it_matters = str(item.get("why", "")).strip() or None
    event.location = str(item.get("location", "")).strip() or None
    event.category = category if category in CATEGORIES else guess_category(event.representative.title)
    event.ai_summary = True
    return True


def _clean_text_item(item: dict) -> dict | None:
    title = str(item.get("title", "")).strip().rstrip(".")
    summary = str(item.get("summary", "")).strip()
    if not title or not summary:
        return None
    return {
        "title": _clip(title, 160),
        "summary": _clip(summary, 900),
        "whyItMatters": str(item.get("why", "")).strip() or None,
        "location": str(item.get("location", "")).strip() or None,
    }


def make_client() -> ChatClient | None:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("SVETDNES_LLM_KEY")
    if not key:
        return None
    return ChatClient(os.environ.get("SVETDNES_LLM_BASE_URL") or DEFAULT_BASE_URL, key,
                      os.environ.get("SVETDNES_MODEL") or None)


def _summarize_english(events: list[Event], client: ChatClient) -> tuple[str | None, int]:
    prompt = BATCH_PROMPT.format(n=len(events), blocks="\n\n".join(_event_block(e) for e in events),
                                 categories=", ".join(CATEGORIES))
    out = client.complete_json(SYSTEM_PROMPT, prompt)
    items = {str(i.get("id")): i for i in out.get("events", []) if isinstance(i, dict)}
    done = sum(apply_ai_item(e, items[e.id]) for e in events if e.id in items)
    overview = str(out.get("overview", "")).strip() or None
    return (overview if done else None), done


def _translate(events: list[Event], overview: str | None, client: ChatClient,
               languages: list[str]) -> dict[str, Translation]:
    source = json.dumps({
        "overview": overview or "",
        "events": [{"id": e.id, "title": e.title, "summary": e.summary,
                    "why": e.why_it_matters or "", "location": e.location or ""} for e in events],
    }, ensure_ascii=False)
    result: dict[str, Translation] = {}
    for start in range(0, len(languages), TRANSLATE_BATCH):
        batch = languages[start:start + TRANSLATE_BATCH]
        names = ", ".join(f"{LANGUAGES[c]} ({c})" for c in batch)
        try:
            out = client.complete_json(
                TRANSLATOR_PROMPT,
                TRANSLATE_PROMPT.format(languages=names, source=source, codes=", ".join(batch)),
                max_tokens=24000,
            )
        except AIUnavailable as exc:
            log.warning("překlad %s selhal: %s", batch, exc)
            if "HTTP 429" in str(exc):
                log.warning("limit vyčerpán, další jazyky dnes vynechávám")
                break
            continue
        for code in batch:
            block = out.get(code)
            if not isinstance(block, dict):
                continue
            t = Translation(overview=(str(block.get("overview", "")).strip() or None) if overview else None)
            for item in block.get("events", []):
                if isinstance(item, dict) and (clean := _clean_text_item(item)):
                    t.events[str(item.get("id"))] = clean
            if t.events:
                result[code] = t
    return result


def summarize(events: list[Event], use_ai: bool = True,
              languages: list[str] | None = None) -> SummaryResult:
    for e in events:
        apply_extractive(e)
    if not use_ai or not events:
        return SummaryResult(None, "extractive")
    try:
        client = make_client()
    except Exception as exc:  # noqa: BLE001
        log.warning("AI klient nejde vytvořit: %s", exc)
        return SummaryResult(None, "extractive")
    if client is None:
        log.info("bez API klíče – extraktivní režim, jen angličtina")
        return SummaryResult(None, "extractive")

    overview, done = None, 0
    try:
        overview, done = _summarize_english(events, client)
        if done < len(events):
            log.warning("AI vrátila %d/%d událostí, zbytek extraktivně", done, len(events))
    except AIUnavailable as exc:
        log.warning("anglické shrnutí selhalo, zůstává extraktivní: %s", exc)

    translations = _translate(events, overview, client, list(languages or LANGUAGES))
    log.info("přeloženo do %d/%d jazyků", len(translations), len(languages or LANGUAGES))

    if done == len(events):
        method = f"llm:{client.model}"
    elif done:
        method = f"mixed:{client.model}:{done}/{len(events)}"
    else:
        method = "extractive"
    return SummaryResult(overview, method, translations)

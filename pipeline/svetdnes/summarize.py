"""České shrnutí událostí.

LLM přes libovolné OpenAI-kompatibilní API, výchozí je Google Gemini (free
tier, klíč z AI Studia v secretu GEMINI_API_KEY). Free limity jsou nízké
a mění se, proto celý den = JEDEN požadavek: všech N událostí + úvod najednou.
Když klíč chybí nebo volání selže, report se dokončí extraktivně (původní
anglický titulek a perex) – vznikne vždy.

Konfigurace (proměnné prostředí):
  GEMINI_API_KEY        klíč (bez něj se AI přeskočí)
  SVETDNES_LLM_BASE_URL výchozí Gemini OpenAI-compat endpoint
  SVETDNES_MODEL        ID modelu; prázdné = vybere se automaticky
"""

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

from .categories import CATEGORIES, guess_category
from .models import Event

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
MAX_ARTICLES = 6
MAX_SNIPPET = 350

SYSTEM_PROMPT = """Jsi editor denního přehledu světových událostí pro české čtenáře.
Píšeš věcně, srozumitelně a spisovnou češtinou. Nehodnotíš, nespekuluješ, nepřidáváš
fakta, která nejsou v podkladech. Když se zdroje v podstatných údajích (čísla obětí,
odpovědnost) rozcházejí, výslovně to uveď. Jména a místa piš v obvyklém českém tvaru
(Kim Čong-un, Si Ťin-pching, Kyjev). Odpovídáš výhradně validním JSON objektem."""

BATCH_PROMPT = """Níže je {n} nejvýznamnějších událostí dne. U každé jsou titulky a perexy
článků různých redakcí. Pořadí je dané a neměň ho.

{blocks}

Vrať JSON objekt:
{{
  "overview": "2–3 věty úvodu přehledu: co dnes ve světě dominuje (nevyjmenovávej vše)",
  "events": [
    {{
      "id": "id události přesně podle podkladů",
      "title": "český titulek, max 90 znaků, věcný, bez tečky na konci",
      "summary": "2–3 věty: co se stalo, kde, kdo je zapojen – jen fakta z podkladů",
      "why": "jedna věta, proč je to významné – jen pokud to plyne z podkladů, jinak \\"\\"",
      "location": "země nebo region česky (např. \\"Ukrajina\\"), nebo \\"\\"",
      "category": "jedna z: {categories}"
    }}
  ]
}}
Pole "events" musí obsahovat všech {n} událostí."""


class AIUnavailable(Exception):
    pass


class ChatClient:
    """Minimální klient OpenAI-kompatibilního chat API (bez závislostí)."""

    def __init__(self, base_url: str, key: str, model: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.key = key
        self.model = model or self._pick_model()

    def _request(self, path: str, body: dict | None = None, timeout: int = 120) -> dict:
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

    def complete_json(self, system: str, user: str, max_tokens: int = 6000) -> dict:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        last: Exception | None = None
        for attempt in range(3):
            try:
                data = self._request("/chat/completions", body)
                return _parse_json(data["choices"][0]["message"]["content"])
            except (AIUnavailable, KeyError, IndexError, json.JSONDecodeError) as exc:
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
    return f"### Událost {event.rank} (id: {event.id})\n" + "\n".join(lines)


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


def make_client() -> ChatClient | None:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("SVETDNES_LLM_KEY")
    if not key:
        return None
    return ChatClient(os.environ.get("SVETDNES_LLM_BASE_URL") or DEFAULT_BASE_URL, key,
                      os.environ.get("SVETDNES_MODEL") or None)


def summarize(events: list[Event], use_ai: bool = True) -> tuple[str | None, str]:
    """Vyplní texty událostí. Vrací (úvodní přehled, popis použité metody)."""
    for e in events:
        apply_extractive(e)
    if not use_ai or not events:
        return None, "extractive"
    try:
        client = make_client()
        if client is None:
            log.info("bez API klíče – extraktivní režim")
            return None, "extractive"
        prompt = BATCH_PROMPT.format(n=len(events), blocks="\n\n".join(_event_block(e) for e in events),
                                     categories=", ".join(CATEGORIES))
        out = client.complete_json(SYSTEM_PROMPT, prompt)
    except Exception as exc:  # noqa: BLE001 – AI je bonus, report musí vzniknout
        log.warning("AI shrnutí selhalo, zůstává extraktivní: %s", exc)
        return None, "extractive"

    items = {str(i.get("id")): i for i in out.get("events", []) if isinstance(i, dict)}
    done = sum(apply_ai_item(e, items[e.id]) for e in events if e.id in items)
    if done < len(events):
        log.warning("AI vrátila %d/%d událostí, zbytek extraktivně", done, len(events))
    overview = str(out.get("overview", "")).strip() or None
    method = f"llm:{client.model}" if done == len(events) else f"mixed:{client.model}:{done}/{len(events)}"
    return (overview if done else None), (method if done else "extractive")

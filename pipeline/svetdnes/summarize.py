"""Shrnutí a překlady vlastními open-source modely – bez placeného API.

Oba modely běží v GitHub Actions přes llama.cpp (llama-server), který nabízí
OpenAI-kompatibilní endpoint. U veřejného repozitáře je runner zdarma.

  shrnutí  – Gemma 4 E4B (Apache 2.0): po jedné události, výstup JSON podle schématu
  překlady – Hy-MT3 1.8B (Apache 2.0): specializovaný překladač, po jednotlivých textech

Malý model je spolehlivější po kouscích než s jedním obřím JSONem, proto se
nic neposílá hromadně. Když cokoli selže, report vznikne stejně: bez shrnutí
extraktivně (původní titulek a perex), bez překladu aplikace ukáže angličtinu.

Proměnné prostředí:
  SVETDNES_SUMMARY_URL   např. http://127.0.0.1:8080/v1 (Gemma)
  SVETDNES_TRANSLATE_URL např. http://127.0.0.1:8081/v1 (Hy-MT)
"""

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

from .categories import CATEGORIES, guess_category

log = logging.getLogger(__name__)

MAX_ARTICLES = 6
MAX_SNIPPET = 350

# Kód → název jazyka pro překladač (Hy-MT chce plné anglické názvy).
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
figures, responsibility), say so."""

EVENT_PROMPT = """Headlines and standfirsts from different newsrooms about ONE news event:

{articles}

Write a JSON object with:
- "title": a factual headline, max 90 characters, no trailing period
- "summary": 2-3 sentences on what happened, where and who is involved, using only these sources
- "why": one sentence on why it matters, only if the sources support it, otherwise ""
- "location": the country or region (e.g. "Ukraine"), or ""
- "category": one of {categories}"""

OVERVIEW_PROMPT = """Today's most significant world events, in order:

{events}

Write a JSON object {{"overview": "..."}} where overview is 2-3 sentences introducing the
digest: what dominates the world today. Do not list every event. Use only these facts."""

TRANSLATE_PROMPT = ("Translate the following text into {language}. Note that you should only output "
                    "the translated result without any additional explanation:\n\n{text}")

EVENT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "why": {"type": "string"},
        "location": {"type": "string"},
        "category": {"type": "string", "enum": list(CATEGORIES)},
    },
    "required": ["title", "summary", "why", "location", "category"],
}
OVERVIEW_SCHEMA = {"type": "object", "properties": {"overview": {"type": "string"}}, "required": ["overview"]}


class LLMUnavailable(Exception):
    pass


class ChatClient:
    """Minimální klient OpenAI-kompatibilního API (llama-server)."""

    def __init__(self, base_url: str, timeout: int = 900):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _post(self, body: dict) -> str:
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        last: Exception | None = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read())
                choice = data["choices"][0]
                message = choice["message"]
                content = (message.get("content") or "").strip()
                if not content:
                    # Model si celý limit „promyslel“ a na odpověď nezbylo – víc
                    # pokusů nepomůže, ale z úvah se dá vytáhnout hotový JSON.
                    log.warning("prázdná odpověď (finish_reason=%s, reasoning %d znaků)",
                                choice.get("finish_reason"), len(message.get("reasoning_content") or ""))
                    content = (message.get("reasoning_content") or "").strip()
                return content
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError) as exc:
                last = exc
                time.sleep(5 * (attempt + 1))
        raise LLMUnavailable(str(last))

    def complete_json(self, system: str | None, user: str, schema: dict, max_tokens: int = 700) -> dict:
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
        body = {"model": "local", "messages": messages, "temperature": 0.2, "max_tokens": max_tokens,
                "response_format": {"type": "json_object", "schema": schema},
                # Gemma 4 jinak nejdřív „přemýšlí“ a sežere tím celý limit tokenů.
                "chat_template_kwargs": {"enable_thinking": False}}
        content = self._post(body)
        try:
            return _parse_json(content)
        except json.JSONDecodeError:
            log.warning("neplatný JSON od modelu: %r", content[:300])
            raise

    def translate(self, text: str, language: str, max_tokens: int = 700) -> str:
        body = {"model": "local", "temperature": 0.3, "top_p": 0.6, "top_k": 20, "repeat_penalty": 1.05,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": TRANSLATE_PROMPT.format(language=language, text=text)}]}
        return self._post(body).strip()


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


# ---------------------------------------------------------------- shrnutí (EN)

def context_block(context: list[dict]) -> str:
    return "\n".join(f"- [{c['source']}] {c['title']} — {_clip(c.get('summary', ''), MAX_SNIPPET)}"
                     for c in context[:MAX_ARTICLES])


def summarize_event(event: dict, client: ChatClient) -> bool:
    """Přepíše texty události v reportu (dict). Vrací, jestli se to povedlo."""
    out = client.complete_json(SYSTEM_PROMPT,
                               EVENT_PROMPT.format(articles=context_block(event["_context"]),
                                                   categories=", ".join(CATEGORIES)),
                               EVENT_SCHEMA)
    title = str(out.get("title", "")).strip().rstrip(".")
    summary = str(out.get("summary", "")).strip()
    why = str(out.get("why", "")).strip()
    if not title or not summary:
        return False
    # Číslo, které ve zdrojích není, je vymyšlené – pak raději jen titulek.
    known = numbers(" ".join(f"{c['title']} {c.get('summary', '')}" for c in event["_context"]))
    if not numbers(f"{title} {summary} {why}") <= known:
        log.warning("shrnutí %s obsahuje čísla mimo zdroje – zahazuji", event["id"])
        return False
    category = str(out.get("category", "")).strip().lower()
    event["title"] = _clip(title, 120)
    event["summary"] = _clip(summary, 700)
    event["whyItMatters"] = str(out.get("why", "")).strip() or None
    event["location"] = str(out.get("location", "")).strip() or None
    event["category"] = category if category in CATEGORIES else event["category"]
    event["aiSummary"] = True
    return True


def summarize_report(report: dict, client: ChatClient | None) -> None:
    """Anglická shrnutí + úvod. Bez klienta nebo při chybě zůstane extraktivní text."""
    if client is None:
        log.info("bez modelu pro shrnutí – zůstává extraktivní text")
        return
    done = 0
    for event in report["events"]:
        try:
            done += summarize_event(event, client)
        except Exception as exc:  # noqa: BLE001 – shrnutí je bonus, report musí vzniknout
            log.warning("shrnutí události %s selhalo: %s", event["id"], exc)
    if done:
        lines = "\n".join(f"{e['rank']}. {e['title']} – {e['summary']}".rstrip(" –") for e in report["events"])
        try:
            report["overview"] = str(client.complete_json(SYSTEM_PROMPT, OVERVIEW_PROMPT.format(events=lines),
                                                          OVERVIEW_SCHEMA, 400).get("overview", "")).strip() or None
        except Exception as exc:  # noqa: BLE001
            log.warning("úvod selhal: %s", exc)
    total = len(report["events"])
    report["summarizer"] = "local-llm" if done == total else (f"mixed:{done}/{total}" if done else "extractive")
    log.info("shrnuto %d/%d událostí", done, total)


# ---------------------------------------------------------------- překlady

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹०१२३४५६७८९０１２３４５６７８９",
                        "0123456789" * 4)
_NUMBER = re.compile(r"\d{1,3}(?:[   .,']\d{3})+(?!\d)|\d+(?:[.,]\d+)?")


def numbers(text: str) -> set[str]:
    """Čísla jako holé číslice, nezávisle na písmu a oddělovačích:
    „1,500“ = „1 500“ = „1.500“, „3.5“ = „3,5“, „٢٤“ = „24“."""
    return {re.sub(r"\D", "", n).lstrip("0") or "0" for n in _NUMBER.findall(text.translate(_DIGITS))}


def _plausible(source: str, translated: str) -> bool:
    """Zprávy nesmí měnit fakta: každé číslo z originálu musí být i v překladu."""
    if not translated:
        return False
    if len(translated) > 4 * len(source) + 40:   # model se rozpovídal
        return False
    if translated.lower().startswith(("here is", "translation:", "sure")):
        return False
    return numbers(source) <= numbers(translated)


def _clean(text: str) -> str:
    text = text.strip().strip("\"“”„«»")
    return re.sub(r"\s+\n", "\n", text)


def translate_report(report: dict, client: ChatClient, languages: list[str]) -> dict[str, dict]:
    """{lang: {"overview": str|None, "events": {id: texty}}} – jen úplně přeložené události."""
    result: dict[str, dict] = {}
    for code in languages:
        name = LANGUAGES[code]
        started = time.monotonic()

        def tr(text: str | None) -> str | None:
            if not text:
                return None
            out = _clean(client.translate(text, name))
            return out if _plausible(text, out) else None

        try:
            events: dict[str, dict] = {}
            for e in report["events"]:
                title = tr(e["title"])
                summary = tr(e["summary"]) if e["summary"] else ""
                if not title or summary is None:
                    continue
                events[e["id"]] = {
                    "title": title.rstrip("."),
                    "summary": summary,
                    "whyItMatters": tr(e.get("whyItMatters")),
                    "location": tr(e.get("location")),
                }
            overview = tr(report.get("overview"))
        except LLMUnavailable as exc:
            log.warning("překladač nedostupný (%s): %s", code, exc)
            break
        if events:
            result[code] = {"overview": overview, "events": events}
        log.info("překlad %s: %d/%d událostí za %.0f s", code, len(events), len(report["events"]),
                 time.monotonic() - started)
    return result


def client_from_env(var: str) -> ChatClient | None:
    url = os.environ.get(var)
    return ChatClient(url) if url else None

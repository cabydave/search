"""České shrnutí událostí.

Primárně přes GitHub Models (v GitHub Actions zdarma přes GITHUB_TOKEN
s oprávněním models: read). Free tier má denní a minutové limity, proto:
- jeden požadavek na událost + jeden na úvodní přehled (~11 denně),
- pauza mezi požadavky,
- při vyčerpání limitu nebo chybě oprávnění se zbytek doplní extraktivně
  (původní anglický titulek a perex) – report vznikne vždy.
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

ENDPOINT = "https://models.github.ai/inference/chat/completions"
DEFAULT_MODEL = "openai/gpt-4.1-mini"
PAUSE_S = 5.0          # free tier „low“ modelů: ~15 požadavků/min
MAX_ARTICLES = 8
MAX_SNIPPET = 400

SYSTEM_PROMPT = """Jsi editor denního přehledu světových událostí pro české čtenáře.
Píšeš věcně, srozumitelně a spisovnou češtinou. Nehodnotíš, nespekuluješ, nepřidáváš
fakta, která nejsou v podkladech. Když se zdroje v podstatných údajích (čísla obětí,
odpovědnost) rozcházejí, výslovně to uveď. Jména a místa piš v obvyklém českém tvaru.
Odpovídáš výhradně validním JSON objektem."""

EVENT_PROMPT = """Podklady jsou titulky a perexy článků různých redakcí o jedné události:

{articles}

Vrať JSON s klíči:
- "title": český titulek události, max 90 znaků, bez tečky na konci, věcný (ne clickbait)
- "summary": 2–3 věty, co se stalo, kde, kdo je zapojen; jen fakta z podkladů
- "why": jedna věta, proč je událost významná – jen pokud to z podkladů plyne, jinak ""
- "location": země nebo region česky (např. "Ukrajina", "Blízký východ"), nebo ""
- "category": jedna z hodnot {categories}"""

OVERVIEW_PROMPT = """Toto jsou nejvýznamnější události dne podle počtu nezávislých zdrojů:

{events}

Napiš úvod denního přehledu: 2–3 věty, které shrnou, co dnes ve světě dominuje.
Nevyjmenovávej všechno, nepřidávej nic mimo podklady.
Vrať JSON {{"overview": "..."}}"""


class AIUnavailable(Exception):
    """Limit vyčerpán nebo token nemá oprávnění – zbytek dne bez AI."""


class GitHubModels:
    def __init__(self, token: str, model: str = DEFAULT_MODEL):
        self.token = token
        self.model = model
        self._last_call = 0.0
        self.calls = 0

    def complete_json(self, system: str, user: str, max_tokens: int = 600) -> dict:
        wait = PAUSE_S - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        for attempt in range(2):
            req = urllib.request.Request(
                ENDPOINT,
                data=json.dumps(body).encode(),
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = json.loads(resp.read())
                self._last_call = time.monotonic()
                self.calls += 1
                return _parse_json(data["choices"][0]["message"]["content"])
            except urllib.error.HTTPError as exc:
                self._last_call = time.monotonic()
                detail = exc.read()[:300].decode(errors="replace")
                if exc.code in (401, 403):
                    raise AIUnavailable(f"HTTP {exc.code} (chybí models: read?): {detail}") from exc
                if exc.code == 429:
                    retry_after = int(exc.headers.get("Retry-After") or 0)
                    if attempt == 0 and 0 < retry_after <= 60:
                        time.sleep(retry_after)
                        continue
                    raise AIUnavailable(f"limit vyčerpán: {detail}") from exc
                raise
        raise AIUnavailable("opakovaný limit")


def _parse_json(content: str) -> dict:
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


def _articles_block(event: Event) -> str:
    seen, lines = set(), []
    for a in event.articles:
        if a.source.id in seen:
            continue
        seen.add(a.source.id)
        lines.append(f"[{a.source.name}] {a.title}\n{_clip(a.summary, MAX_SNIPPET)}")
        if len(lines) >= MAX_ARTICLES:
            break
    return "\n\n".join(lines)


def apply_extractive(event: Event) -> None:
    rep = event.representative
    event.title = rep.title
    event.summary = _clip(rep.summary or rep.title, 320)
    event.why_it_matters = None
    event.location = None
    event.category = guess_category(" ".join(f"{a.title} {a.summary}" for a in event.articles[:6]))
    event.ai_summary = False


def apply_ai(event: Event, client: GitHubModels) -> None:
    prompt = EVENT_PROMPT.format(articles=_articles_block(event), categories=", ".join(CATEGORIES))
    out = client.complete_json(SYSTEM_PROMPT, prompt)
    title = str(out.get("title", "")).strip().rstrip(".")
    summary = str(out.get("summary", "")).strip()
    if not title or not summary:
        raise ValueError(f"neúplná odpověď modelu: {out}")
    category = str(out.get("category", "")).strip().lower()
    event.title = _clip(title, 120)
    event.summary = _clip(summary, 700)
    event.why_it_matters = (str(out.get("why", "")).strip() or None)
    event.location = (str(out.get("location", "")).strip() or None)
    event.category = category if category in CATEGORIES else guess_category(event.representative.title)
    event.ai_summary = True


def summarize(events: list[Event], use_ai: bool = True) -> tuple[str | None, str]:
    """Vyplní texty událostí. Vrací (úvodní přehled, popis použité metody)."""
    token = os.environ.get("GITHUB_TOKEN") if use_ai else None
    if not token:
        for e in events:
            apply_extractive(e)
        return None, "extractive"

    client = GitHubModels(token, os.environ.get("SVETDNES_MODEL", DEFAULT_MODEL))
    ai_ok = True
    for e in events:
        if ai_ok:
            try:
                apply_ai(e, client)
                continue
            except AIUnavailable as exc:
                log.warning("AI vypnuto pro zbytek běhu: %s", exc)
                ai_ok = False
            except Exception as exc:  # noqa: BLE001
                log.warning("AI shrnutí události %s selhalo: %s", e.id, exc)
        apply_extractive(e)

    overview = None
    if ai_ok:
        lines = "\n".join(f"{e.rank}. {e.title} – {e.summary}" for e in events)
        try:
            overview = str(client.complete_json(SYSTEM_PROMPT, OVERVIEW_PROMPT.format(events=lines),
                                                max_tokens=400).get("overview", "")).strip() or None
        except Exception as exc:  # noqa: BLE001
            log.warning("úvodní přehled selhal: %s", exc)

    ai_count = sum(e.ai_summary for e in events)
    method = f"github-models:{client.model}" if ai_count == len(events) else \
        f"mixed:{client.model}:{ai_count}/{len(events)}" if ai_count else "extractive"
    return overview, method

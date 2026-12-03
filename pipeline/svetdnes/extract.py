"""Extraktivní texty – fungují vždy, i bez jakéhokoli modelu."""

from .categories import guess_category
from .models import Event


def _clip(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:-–") + "…"


def apply_extractive(event: Event) -> None:
    rep = event.representative
    event.title = rep.title
    event.summary = _clip(rep.summary or rep.title, 320)
    event.why_it_matters = None
    event.location = None
    event.category = guess_category(" ".join(f"{a.title} {a.summary}" for a in event.articles[:6]))
    event.ai_summary = False


def context(event: Event, limit: int = 6) -> list[dict]:
    """Podklady pro model: jeden článek od každé redakce."""
    seen, out = set(), []
    for a in event.articles:
        if a.source.id in seen:
            continue
        seen.add(a.source.id)
        out.append({"source": a.source.name, "title": a.title, "summary": a.summary[:600]})
        if len(out) >= limit:
            break
    return out

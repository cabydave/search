"""Stažení RSS/Atom feedů. Výpadek jednoho zdroje nesmí shodit celý běh."""

import calendar
import logging
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit

import feedparser

from .models import Article
from .sources import Source
from .text import clean_html

log = logging.getLogger(__name__)

USER_AGENT = "Mozilla/5.0 (compatible; SvetDnesBot/1.0; +https://github.com)"
TIMEOUT_S = 20

# Rubriky, které do přehledu světových událostí nepatří.
_SKIP_URL = re.compile(
    r"/(sport|sports|football|cricket|tennis|entertainment|culture|arts?|lifestyle|travel|food|"
    r"style|fashion|celebrity|showbiz|horoscopes?|puzzles?|crosswords?|games|podcasts?|"
    r"opinion|opinions|commentisfree|comment|editorials?|letters|obituaries|reviews?)/",
    re.IGNORECASE,
)
_SKIP_TITLE = re.compile(
    r"^(opinion|analysis|letters?|quiz|in pictures|photos?|watch|podcast|explainer|"
    r"the week in|morning briefing|evening briefing|news quiz|word of the day)\b",
    re.IGNORECASE,
)
_SKIP_ANYWHERE = re.compile(r"sponsored|paid content|partner content|advertorial", re.IGNORECASE)


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), "", ""))


def _download(source: Source) -> bytes:
    req = urllib.request.Request(source.url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        return resp.read()


def _entry_date(entry, fallback: datetime) -> tuple[datetime, bool]:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        parsed = entry.get(key)
        if parsed:
            return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc), True
    return fallback, False


def parse_feed(source: Source, payload: bytes, now: datetime) -> list[Article]:
    feed = feedparser.parse(payload)
    articles = []
    for entry in feed.entries:
        title = clean_html(entry.get("title"))
        link = entry.get("link") or ""
        if not title or not link.startswith("http"):
            continue
        if _SKIP_URL.search(link) or _SKIP_TITLE.search(title) or _SKIP_ANYWHERE.search(title):
            continue
        published, known = _entry_date(entry, now)
        if published > now + timedelta(hours=1):   # rozbité datum v budoucnosti
            published, known = now, False
        articles.append(Article(
            source=source,
            title=title,
            summary=clean_html(entry.get("summary") or entry.get("description"))[:1200],
            url=link.strip(),
            published=published,
            date_known=known,
        ))
    return articles


def fetch_all(sources, now: datetime, max_age_hours: float = 36) -> tuple[list[Article], dict[str, str]]:
    """Vrátí články z posledních max_age_hours a stav každého zdroje (ok / chyba)."""
    status: dict[str, str] = {}
    collected: list[Article] = []

    def work(source: Source):
        try:
            return source, parse_feed(source, _download(source), now), None
        except Exception as exc:  # noqa: BLE001 – jakákoli chyba zdroje je jen varování
            return source, [], f"{type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(max_workers=8) as pool:
        for source, items, error in pool.map(work, sources):
            if error:
                status[source.id] = f"error: {error}"
                log.warning("zdroj %s selhal: %s", source.id, error)
                continue
            fresh = [a for a in items if now - a.published <= timedelta(hours=max_age_hours)]
            status[source.id] = f"ok: {len(fresh)}/{len(items)}"
            collected.extend(fresh)

    # Stejná URL ve více feedech téhož zdroje = jeden článek.
    seen: set[str] = set()
    unique = []
    for a in collected:
        key = canonical_url(a.url)
        if key in seen:
            continue
        seen.add(key)
        unique.append(a)
    return unique, status

"""python -m svetdnes --out ../docs/api"""

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .cluster import cluster_articles
from .fetch import fetch_all
from .publish import build_report, publish
from .rank import rank_events
from .sources import SOURCES
from .summarize import summarize

log = logging.getLogger("svetdnes")
PRAGUE = ZoneInfo("Europe/Prague")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Denní přehled nejvýznamnějších světových událostí")
    p.add_argument("--out", type=Path, required=True, help="výstupní složka JSON API")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--max-age", type=float, default=30, help="okno v hodinách")
    p.add_argument("--no-ai", action="store_true", help="jen extraktivní shrnutí")
    p.add_argument("--dry-run", action="store_true", help="nic nezapisovat, vypsat žebříček")
    p.add_argument("--min-sources-ok", type=int, default=8,
                   help="méně funkčních zdrojů = chyba (ochrana před prázdným reportem)")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    now = datetime.now(timezone.utc)
    date = now.astimezone(PRAGUE).date().isoformat()

    articles, status = fetch_all(SOURCES, now, max_age_hours=args.max_age)
    ok = [k for k, v in status.items() if v.startswith("ok")]
    for k, v in sorted(status.items()):
        log.info("zdroj %-12s %s", k, v)
    if len(ok) < args.min_sources_ok:
        log.error("funkčních zdrojů jen %d – report nezveřejňuji", len(ok))
        return 1

    clusters = cluster_articles(articles)
    events = rank_events(clusters, now, date, top_n=args.top)
    log.info("článků %d, shluků %d, vybráno %d", len(articles), len(clusters), len(events))

    result = summarize(events, use_ai=not args.no_ai)
    overview, method = result.overview, result.method

    if args.dry_run:
        for e in events:
            print(f"\n#{e.rank} score={e.score} zdroje={len(e.voting_sources)} regiony={','.join(e.regions)}"
                  f" [{e.category}]\n   {e.title}\n   {e.summary[:200]}")
            for a in e.articles[:6]:
                print(f"     - {a.source.id}: {a.title}")
        if overview:
            print("\nPŘEHLED:", overview)
        for lang, t in sorted(result.translations.items()):
            first = next(iter(t.events.values()), {})
            print(f"  [{lang}] {first.get('title', '')}")
        return 0

    report = build_report(date, now, events, overview, method, {
        "sources": len(ok),
        "articles": len(articles),
        "clusters": len(clusters),
    }, languages=list(result.translations))
    publish(args.out, report, result.translations)
    log.info("report %s zapsán do %s (%s, jazyků %d)", date, args.out, method, len(result.translations) + 1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

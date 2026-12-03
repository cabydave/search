"""Pipeline po etapách (v GitHub Actions běží jako samostatné joby):

  python -m svetdnes collect   --state state.json
  python -m svetdnes summarize --state state.json            # SVETDNES_SUMMARY_URL
  python -m svetdnes translate --state state.json --langs cs,sk --out tr.json   # SVETDNES_TRANSLATE_URL
  python -m svetdnes publish   --state state.json --translations 'tr*.json' --out ../docs/api

  python -m svetdnes run --out /tmp/api [--dry-run]           # vše najednou (lokálně)
"""

import argparse
import glob
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .cluster import cluster_articles
from .extract import apply_extractive, context
from .fetch import fetch_all
from .publish import build_report, publish
from .rank import rank_events
from .sources import SOURCES
from .summarize import LANGUAGES, client_from_env, summarize_report, translate_report

log = logging.getLogger("svetdnes")
PRAGUE = ZoneInfo("Europe/Prague")


def collect(top: int, max_age: float, min_sources_ok: int) -> dict | None:
    now = datetime.now(timezone.utc)
    date = now.astimezone(PRAGUE).date().isoformat()
    articles, status = fetch_all(SOURCES, now, max_age_hours=max_age)
    ok = [k for k, v in status.items() if v.startswith("ok")]
    for k, v in sorted(status.items()):
        log.info("zdroj %-12s %s", k, v)
    if len(ok) < min_sources_ok:
        log.error("funkčních zdrojů jen %d – report nezveřejňuji", len(ok))
        return None
    clusters = cluster_articles(articles)
    events = rank_events(clusters, now, date, top_n=top)
    for e in events:
        apply_extractive(e)
    log.info("článků %d, shluků %d, vybráno %d", len(articles), len(clusters), len(events))
    report = build_report(date, now, events, None, "extractive",
                          {"sources": len(ok), "articles": len(articles), "clusters": len(clusters)})
    for e_json, e in zip(report["events"], events):
        e_json["_context"] = context(e)
    return report


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Denní přehled nejvýznamnějších světových událostí")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("collect")
    c.add_argument("--state", type=Path, required=True)
    run = sub.add_parser("run")
    for sp in (c, run):
        sp.add_argument("--top", type=int, default=10)
        sp.add_argument("--max-age", type=float, default=30)
        sp.add_argument("--min-sources-ok", type=int, default=8)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--langs", default="", help="čárkou oddělené kódy, prázdné = žádné překlady")

    s = sub.add_parser("summarize")
    s.add_argument("--state", type=Path, required=True)

    t = sub.add_parser("translate")
    t.add_argument("--state", type=Path, required=True)
    t.add_argument("--langs", required=True)
    t.add_argument("--out", type=Path, required=True)

    pub = sub.add_parser("publish")
    pub.add_argument("--state", type=Path, required=True)
    pub.add_argument("--translations", default="", help="glob souborů z kroku translate")
    pub.add_argument("--out", type=Path, required=True)

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.cmd == "collect":
        report = collect(args.top, args.max_age, args.min_sources_ok)
        if report is None:
            return 1
        save(args.state, report)
        return 0

    if args.cmd == "summarize":
        report = load(args.state)
        summarize_report(report, client_from_env("SVETDNES_SUMMARY_URL"))
        save(args.state, report)
        return 0

    if args.cmd == "translate":
        langs = [code for code in args.langs.split(",") if code in LANGUAGES]
        client = client_from_env("SVETDNES_TRANSLATE_URL")
        translations = translate_report(load(args.state), client, langs) if client else {}
        save(args.out, translations)
        return 0

    if args.cmd == "publish":
        report = load(args.state)
        translations: dict[str, dict] = {}
        for f in sorted(glob.glob(args.translations)) if args.translations else []:
            translations.update(load(Path(f)))
        publish(args.out, report, translations)
        log.info("report %s zapsán (%s, jazyků %d)", report["date"], report["summarizer"], len(translations) + 1)
        return 0

    # run – vše najednou
    report = collect(args.top, args.max_age, args.min_sources_ok)
    if report is None:
        return 1
    summarize_report(report, client_from_env("SVETDNES_SUMMARY_URL"))
    langs = [code for code in args.langs.split(",") if code in LANGUAGES]
    client = client_from_env("SVETDNES_TRANSLATE_URL")
    translations = translate_report(report, client, langs) if (client and langs) else {}
    if args.dry_run:
        for e in report["events"]:
            print(f"\n#{e['rank']} [{e['category']}] zdroje={e['sourceCount']} {e['title']}\n   {e['summary'][:220]}")
        if report.get("overview"):
            print("\nPŘEHLED:", report["overview"])
        for lang, t in translations.items():
            first = next(iter(t["events"].values()), {})
            print(f"  [{lang}] {first.get('title', '')}")
        return 0
    publish(args.out, report, translations)
    return 0


if __name__ == "__main__":
    sys.exit(main())

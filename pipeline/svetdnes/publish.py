"""Zápis statického JSON API.

api/latest.json                    – poslední report (angličtina + všechna data)
api/reports/YYYY-MM-DD.json        – archiv
api/index.json                     – seznam reportů (nejnovější první)

Texty v dalších jazycích leží vedle v malých souborech, aby se články,
skóre a odkazy neopakovaly 30× za den:

api/latest.<lang>.json             – {language, date, overview, events: {id: texty}}
api/reports/YYYY-MM-DD.<lang>.json
api/index.<lang>.json              – seznam s titulky v daném jazyce

Aplikace stáhne základ + svůj jazyk a sloučí je; chybějící událost nebo
jazyk = angličtina.
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .models import Event

SCHEMA_VERSION = 1
_LANG_FILE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.([A-Za-z-]+)\.json$")
_BASE_FILE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def event_to_json(e: Event) -> dict:
    return {
        "id": e.id,
        "rank": e.rank,
        "score": e.score,
        "category": e.category,
        "title": e.title,
        "summary": e.summary,
        "whyItMatters": e.why_it_matters,
        "location": e.location,
        "sourceCount": len(e.voting_sources),
        "regions": e.regions,
        "firstSeen": _iso(e.first_seen),
        "lastSeen": _iso(e.last_seen),
        "aiSummary": e.ai_summary,
        "articles": [
            {
                "source": a.source.name,
                "title": a.title,
                "url": a.url,
                "publishedAt": _iso(a.published) if a.date_known else None,
            }
            for a in e.articles[:20]
        ],
    }


def build_report(date: str, generated_at: datetime, events: list[Event], overview: str | None,
                 summarizer: str, stats: dict, languages: list[str] | None = None) -> dict:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "date": date,
        "generatedAt": _iso(generated_at),
        "summarizer": summarizer,
        "overview": overview,
        "stats": stats,
        "languages": sorted(languages or []),
        "events": [event_to_json(e) for e in events],
    }


def translation_to_json(date: str, language: str, t: dict) -> dict:
    return {"schemaVersion": SCHEMA_VERSION, "language": language, "date": date,
            "overview": t.get("overview"), "events": t["events"]}


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def publish(out_dir: Path, report: dict, translations: dict[str, dict] | None = None) -> None:
    translations = translations or {}
    report = {k: v for k, v in report.items()}
    report["events"] = [{k: v for k, v in e.items() if not k.startswith("_")} for e in report["events"]]
    report["languages"] = sorted(translations)
    date = report["date"]
    reports = out_dir / "reports"
    reports.mkdir(parents=True, exist_ok=True)

    # Opakovaný běh téhož dne: staré jazykové soubory pryč, ať nezůstane
    # překlad jiné sady událostí.
    for f in reports.glob(f"{date}.*.json"):
        f.unlink()
    for f in out_dir.glob("latest.*.json"):
        f.unlink()

    _write(reports / f"{date}.json", report)
    _write(out_dir / "latest.json", report)
    for lang, t in translations.items():
        data = translation_to_json(date, lang, t)
        _write(reports / f"{date}.{lang}.json", data)
        _write(out_dir / f"latest.{lang}.json", data)

    _write_indexes(out_dir)


def _write_indexes(out_dir: Path) -> None:
    reports = out_dir / "reports"
    base: dict[str, dict] = {}
    texts: dict[str, dict[str, dict]] = {}
    for f in reports.glob("*.json"):
        if m := _BASE_FILE.match(f.name):
            if (r := _read(f)) is not None:
                base[m.group(1)] = r
        elif m := _LANG_FILE.match(f.name):
            if (t := _read(f)) is not None:
                texts.setdefault(m.group(2), {})[m.group(1)] = t

    def entry(date: str, r: dict, lang_texts: dict | None) -> dict:
        events = r.get("events") or []
        top = events[0] if events else None
        title = top["title"] if top else None
        if top and lang_texts and (localized := lang_texts.get("events", {}).get(top["id"])):
            title = localized["title"]
        return {"date": date, "generatedAt": r["generatedAt"], "eventCount": len(events), "topTitle": title}

    dates = sorted(base, reverse=True)
    _write(out_dir / "index.json",
           {"schemaVersion": SCHEMA_VERSION, "reports": [entry(d, base[d], None) for d in dates]})
    for lang, by_date in texts.items():
        _write(out_dir / f"index.{lang}.json",
               {"schemaVersion": SCHEMA_VERSION, "language": lang,
                "reports": [entry(d, base[d], by_date.get(d)) for d in dates]})

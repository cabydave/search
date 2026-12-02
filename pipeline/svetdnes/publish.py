"""Zápis statického JSON API.

api/latest.json            – poslední report
api/reports/YYYY-MM-DD.json – archiv
api/index.json             – seznam reportů (nejnovější první)
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import Event

SCHEMA_VERSION = 1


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
                 summarizer: str, stats: dict) -> dict:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "date": date,
        "generatedAt": _iso(generated_at),
        "summarizer": summarizer,
        "overview": overview,
        "stats": stats,
        "events": [event_to_json(e) for e in events],
    }


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def publish(out_dir: Path, report: dict) -> None:
    _write(out_dir / "reports" / f"{report['date']}.json", report)
    _write(out_dir / "latest.json", report)

    entries = []
    for f in sorted((out_dir / "reports").glob("*.json"), reverse=True):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        events = r.get("events") or []
        entries.append({
            "date": r["date"],
            "generatedAt": r["generatedAt"],
            "eventCount": len(events),
            "topTitle": events[0]["title"] if events else None,
        })
    _write(out_dir / "index.json", {"schemaVersion": SCHEMA_VERSION, "reports": entries})

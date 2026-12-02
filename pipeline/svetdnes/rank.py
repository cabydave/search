"""Skóre významnosti události.

Princip: událost je významná, když o ní nezávisle píše hodně redakcí
z různých částí světa. Konkrétně:

1. Hlasy: každý zdroj hlasuje nejvýš jednou. Převzaté články se shodným
   titulkem (typicky agenturní AP/AFP text ve více médiích) dávají dohromady
   jen jeden hlas – nejde o nezávislé pokrytí.
2. V rámci regionu mají další hlasy klesající váhu (1, 0.6, 0.36 …), takže
   osm amerických redakcí nepřebije čtyři kontinenty.
3. Bonus za počet regionů.
4. Útlum podle stáří nejnovějšího článku (poločas 18 h po prvních 6 h).
"""

import hashlib
from datetime import datetime

from .models import Cluster, Event
from .sources import Source
from .text import cosine, normalize_title

REGION_DECAY = 0.6
REGION_BONUS = 0.2
FRESH_HOURS = 6
HALF_LIFE_HOURS = 18


def voting_sources(cluster: Cluster) -> list[Source]:
    groups: dict[str, list] = {}
    for a in cluster.articles:
        groups.setdefault(normalize_title(a.title), []).append(a)
    voters: dict[str, Source] = {}
    for group in groups.values():
        if len({a.source.id for a in group}) > 1:
            best = max(group, key=lambda a: a.source.weight).source
            voters.setdefault(best.id, best)
        else:
            src = group[0].source
            voters.setdefault(src.id, src)
    return sorted(voters.values(), key=lambda s: -s.weight)


def score(cluster: Cluster, now: datetime) -> tuple[float, list[Source], list[str]]:
    voters = voting_sources(cluster)
    per_region: dict[str, list[float]] = {}
    for s in voters:
        per_region.setdefault(s.region, []).append(s.weight)
    base = 0.0
    for weights in per_region.values():
        for i, w in enumerate(sorted(weights, reverse=True)):
            base += w * (REGION_DECAY ** i)
    diversity = 1.0 + REGION_BONUS * (len(per_region) - 1)
    newest = max(a.published for a in cluster.articles)
    age_h = max(0.0, (now - newest).total_seconds() / 3600 - FRESH_HOURS)
    recency = 0.5 ** (age_h / HALF_LIFE_HOURS)
    regions = sorted(per_region, key=lambda r: -len(per_region[r]))
    return round(base * diversity * recency, 3), voters, regions


def representative(cluster: Cluster):
    """Článek nejbližší středu události; při shodě vyhraje silnější zdroj."""
    return max(cluster.articles,
               key=lambda a: (round(cosine(a.vector, cluster.centroid), 2), a.source.weight, len(a.summary)))


def rank_events(clusters: list[Cluster], now: datetime, report_date: str,
                top_n: int = 10, min_sources: int = 2) -> list[Event]:
    scored = []
    for c in clusters:
        s, voters, regions = score(c, now)
        scored.append((s, voters, regions, c))
    scored.sort(key=lambda x: -x[0])

    picked = [x for x in scored if len(x[1]) >= min_sources][:top_n]
    if len(picked) < top_n:   # slabý den – doplň i události s jedním zdrojem
        rest = [x for x in scored if x not in picked]
        picked += rest[: top_n - len(picked)]

    events = []
    for rank, (s, voters, regions, c) in enumerate(picked, start=1):
        rep = representative(c)
        arts = sorted(c.articles, key=lambda a: (-a.source.weight, a.published))
        events.append(Event(
            id=hashlib.sha1(f"{report_date}|{rep.url}".encode()).hexdigest()[:12],
            rank=rank,
            score=s,
            voting_sources=voters,
            regions=regions,
            first_seen=min(a.published for a in c.articles),
            last_seen=max(a.published for a in c.articles),
            representative=rep,
            articles=arts,
        ))
    return events

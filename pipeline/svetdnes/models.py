from dataclasses import dataclass, field
from datetime import datetime

from .sources import Source


@dataclass
class Article:
    source: Source
    title: str
    summary: str
    url: str
    published: datetime          # vždy UTC, aware
    date_known: bool = True      # False = feed datum neuvedl, použil se čas stažení
    vector: dict[str, float] = field(default_factory=dict, repr=False)


@dataclass
class Cluster:
    articles: list[Article]
    centroid: dict[str, float] = field(default_factory=dict, repr=False)

    @property
    def source_ids(self) -> set[str]:
        return {a.source.id for a in self.articles}


@dataclass
class Event:
    id: str
    rank: int
    score: float
    voting_sources: list[Source]
    regions: list[str]
    first_seen: datetime
    last_seen: datetime
    representative: Article
    articles: list[Article]
    # vyplní summarizer
    title: str = ""
    summary: str = ""
    why_it_matters: str | None = None
    location: str | None = None
    category: str = "ostatni"
    ai_summary: bool = False

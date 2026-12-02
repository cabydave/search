"""Kategorie událostí. LLM kategorii volí sám; tohle je záloha bez LLM."""

import re

CATEGORIES = {
    "konflikt": "Konflikty a bezpečnost",
    "politika": "Politika",
    "ekonomika": "Ekonomika",
    "katastrofa": "Katastrofy a neštěstí",
    "zdravi": "Zdraví",
    "veda": "Věda a technologie",
    "klima": "Klima a příroda",
    "pravo": "Právo a kriminalita",
    "spolecnost": "Společnost",
    "ostatni": "Ostatní",
}

_RULES: list[tuple[str, re.Pattern]] = [
    ("katastrofa", re.compile(r"\b(earthquake|quake|tsunami|flood\w*|wildfire\w*|hurricane|typhoon|cyclone|"
                              r"landslide|eruption|volcano|crash\w*|derail\w*|collapse\w*|explosion|blaze|"
                              r"death toll|killed in|stampede|capsiz\w*|sank|disaster)\b", re.I)),
    ("konflikt", re.compile(r"\b(war|strike[sd]?|missile\w*|drone\w*|troops|military|army|attack\w*|"
                            r"shelling|ceasefire|truce|hostage\w*|rebel\w*|militant\w*|airstrike\w*|"
                            r"invasion|offensive|nato|nuclear|weapon\w*|bomb\w*|gunmen|insurgent\w*)\b", re.I)),
    ("ekonomika", re.compile(r"\b(economy|economic|inflation|tariff\w*|trade|market\w*|stock\w*|shares|"
                             r"bank\w*|interest rate\w*|gdp|recession|oil price\w*|currency|debt|budget|"
                             r"exports?|imports?|investors?|opec)\b", re.I)),
    ("zdravi", re.compile(r"\b(virus|outbreak|pandemic|epidemic|vaccine\w*|cholera|ebola|measles|"
                          r"health|hospital\w*|disease|who\b)", re.I)),
    ("klima", re.compile(r"\b(climate|emission\w*|cop\d+|heatwave|drought|glacier\w*|biodiversity|"
                         r"deforestation|carbon|wildlife)\b", re.I)),
    ("veda", re.compile(r"\b(space|nasa|rocket|satellite|scientists?|research|artificial intelligence|"
                        r"\bai\b|chip\w*|technology|cyber\w*)\b", re.I)),
    ("pravo", re.compile(r"\b(court|trial|judge|sentenced|arrest\w*|police|charged|indict\w*|"
                         r"verdict|prison|lawsuit|murder|convicted)\b", re.I)),
    ("politika", re.compile(r"\b(election\w*|president|prime minister|parliament|government|minister|"
                            r"vote\w*|opposition|coalition|summit|talks|diplomat\w*|sanction\w*|"
                            r"protest\w*|referendum|resign\w*)\b", re.I)),
]


def guess_category(text: str) -> str:
    best, hits = "ostatni", 0
    for cat, pattern in _RULES:
        n = len(pattern.findall(text))
        if n > hits:
            best, hits = cat, n
    return best

"""Normalizace textu a TF-IDF vektory pro shlukování článků."""

import html
import math
import re
from collections import Counter

STOPWORDS = frozenset("""
a about above after again against all almost also although am among an and another any are around as at
be became because been before being below between both but by can cannot could did do does doing done down
during each either else ever every few for from further get gets got had has have having he her here hers
herself him himself his how however i if in into is it its itself just last least less let like made make
many may me might more most much must my myself near need neither never new next no nor not now of off
often on once one only or other our ours ourselves out over own per perhaps rather really said same say
says see seen she should since so some still such than that the their theirs them themselves then there
these they this those though three through thus to too two under until up upon us very via was we were
what when where whether which while who whom whose why will with within without would year years yet you
your yours yourself yourselves day days week weeks month months time times today yesterday tomorrow
people told tell tells report reports reported reporting according news live latest update updates watch
video videos photo photos picture pictures world amid amidst including former first second third
monday tuesday wednesday thursday friday saturday sunday mr mrs ms dr
""".split())

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_WORD_RE = re.compile(r"[^\W\d_][^\W_]*", re.UNICODE)


def clean_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(_TAG_RE.sub(" ", raw))
    return _WS_RE.sub(" ", text).strip()


def normalize_title(title: str) -> str:
    """Klíč pro odhalení převzatých (syndikovaných) článků se stejným titulkem."""
    return " ".join(_WORD_RE.findall(title.lower()))


def _stem(word: str) -> str:
    if len(word) > 4:
        if word.endswith("ies"):
            return word[:-3] + "y"
        if word.endswith("s") and not word.endswith(("ss", "us", "is")):
            return word[:-1]
    return word


def tokens(text: str) -> list[str]:
    out = []
    for w in _WORD_RE.findall(text.lower()):
        if len(w) < 3 or w in STOPWORDS:
            continue
        out.append(_stem(w))
    return out


def term_counts(title: str, summary: str) -> Counter:
    """Titulek váží dvojnásobně, bigramy z titulku rozliší např. north/south korea."""
    t = tokens(title)
    s = tokens(summary)[:60]
    counts: Counter = Counter()
    for w in t:
        counts[w] += 2.0
    for a, b in zip(t, t[1:]):
        counts[f"{a}_{b}"] += 1.0
    for w in s:
        counts[w] += 1.0
    return counts


def tfidf_vectors(docs: list[Counter]) -> list[dict[str, float]]:
    n = len(docs)
    df: Counter = Counter()
    for d in docs:
        df.update(d.keys())
    idf = {term: math.log((n + 1) / (freq + 1)) + 1.0 for term, freq in df.items()}
    vectors = []
    for d in docs:
        vec = {term: (1.0 + math.log(tf)) * idf[term] for term, tf in d.items() if tf > 0}
        vectors.append(normalize(vec))
    return vectors


def normalize(vec: dict[str, float]) -> dict[str, float]:
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm == 0:
        return {}
    return {k: v / norm for k, v in vec.items()}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(k, 0.0) for k, v in a.items())

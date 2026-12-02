"""Shlukování článků do událostí.

Jednoprůchodový centroidový clustering (ne single-linkage): článek se přidá
k události jen tehdy, když je podobný jejímu průměru, ne jen jednomu členovi.
Tím se zabrání řetězení typu „Ukrajina → Rusko → ropa → OPEC“ do jednoho
megashluku. Druhý průchod pak spojí shluky, které vznikly zvlášť jen kvůli
pořadí zpracování.
"""

from .models import Article, Cluster
from .text import cosine, normalize, term_counts, tfidf_vectors

# Laděno na reálném vzorku (~560 článků / 27 zdrojů): přísnější prahy
# (0.30/0.45) trhaly jednu událost do 2–3 shluků, volnější (0.25/0.35)
# drží události pohromadě bez slepování nesouvisejících témat.
JOIN_THRESHOLD = 0.25
MERGE_THRESHOLD = 0.35


def _add(target: dict[str, float], vec: dict[str, float]) -> None:
    for k, v in vec.items():
        target[k] = target.get(k, 0.0) + v


def cluster_articles(articles: list[Article],
                     join_threshold: float = JOIN_THRESHOLD,
                     merge_threshold: float = MERGE_THRESHOLD) -> list[Cluster]:
    if not articles:
        return []
    vectors = tfidf_vectors([term_counts(a.title, a.summary) for a in articles])
    for a, v in zip(articles, vectors):
        a.vector = v

    sums: list[dict[str, float]] = []
    members: list[list[Article]] = []
    centroids: list[dict[str, float]] = []

    for a in sorted(articles, key=lambda x: x.published):
        if not a.vector:
            continue
        best_i, best_sim = -1, 0.0
        for i, c in enumerate(centroids):
            sim = cosine(a.vector, c)
            if sim > best_sim:
                best_i, best_sim = i, sim
        if best_sim >= join_threshold:
            members[best_i].append(a)
            _add(sums[best_i], a.vector)
            centroids[best_i] = normalize(sums[best_i])
        else:
            sums.append(dict(a.vector))
            members.append([a])
            centroids.append(dict(a.vector))

    # Spojování po průchodech: v každém se najdou páry nad prahem (přes
    # invertovaný index, ne hrubou silou), sloučí se od nejpodobnějších a každý
    # shluk se v jednom průchodu účastní nejvýš jednoho sloučení.
    while True:
        pairs = _similar_pairs(centroids, merge_threshold)
        if not pairs:
            break
        used: set[int] = set()
        dead: set[int] = set()
        for _, i, j in pairs:
            if i in used or j in used:
                continue
            used.update((i, j))
            members[i].extend(members[j])
            _add(sums[i], sums[j])
            centroids[i] = normalize(sums[i])
            dead.add(j)
        members = [m for k, m in enumerate(members) if k not in dead]
        sums = [s for k, s in enumerate(sums) if k not in dead]
        centroids = [c for k, c in enumerate(centroids) if k not in dead]

    return [Cluster(articles=m, centroid=c) for m, c in zip(members, centroids)]


def _similar_pairs(centroids: list[dict[str, float]], threshold: float) -> list[tuple[float, int, int]]:
    postings: dict[str, list[tuple[int, float]]] = {}
    for i, c in enumerate(centroids):
        for term, w in c.items():
            postings.setdefault(term, []).append((i, w))
    acc: dict[tuple[int, int], float] = {}
    for plist in postings.values():
        if len(plist) < 2:
            continue
        for x in range(len(plist)):
            i, wi = plist[x]
            for y in range(x + 1, len(plist)):
                j, wj = plist[y]
                acc[(i, j)] = acc.get((i, j), 0.0) + wi * wj
    pairs = [(s, i, j) for (i, j), s in acc.items() if s >= threshold]
    pairs.sort(reverse=True)
    return pairs

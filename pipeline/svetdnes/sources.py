"""Seznam zdrojů.

Váha (weight) vyjadřuje, jak silný „hlas“ má zdroj při určování významnosti
události. Globální redakce s vlastní zahraniční sítí mají 1.0, menší nebo
tematicky úzké zdroje méně. Region slouží k měření, jestli o události píše
celý svět, nebo jen jeden kontinent – americké zdroje jsou v seznamu
přirozeně přeplněné, takže diverzita regionů to vyvažuje.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    url: str
    region: str
    weight: float = 1.0


REGIONS = ("europe", "americas", "asia", "mideast", "africa", "oceania")

SOURCES: tuple[Source, ...] = (
    # Evropa
    Source("bbc", "BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "europe", 1.0),
    Source("guardian", "The Guardian", "https://www.theguardian.com/world/rss", "europe", 1.0),
    Source("dw", "Deutsche Welle", "https://rss.dw.com/rdf/rss-en-world", "europe", 1.0),
    Source("france24", "France 24", "https://www.france24.com/en/rss", "europe", 1.0),
    Source("rfi", "RFI", "https://www.rfi.fr/en/rss", "europe", 0.8),
    Source("euronews", "Euronews", "https://www.euronews.com/rss?level=theme&name=news", "europe", 0.8),
    Source("skynews", "Sky News", "https://feeds.skynews.com/feeds/rss/world.xml", "europe", 0.8),
    Source("politico", "Politico Europe", "https://www.politico.eu/feed/", "europe", 0.7),
    Source("kyiv", "Kyiv Independent", "https://kyivindependent.com/news-archive/rss/", "europe", 0.5),
    # Amerika
    Source("nyt", "The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "americas", 1.0),
    Source("wapo", "The Washington Post", "https://feeds.washingtonpost.com/rss/world", "americas", 1.0),
    Source("npr", "NPR", "https://feeds.npr.org/1004/rss.xml", "americas", 0.9),
    Source("cbs", "CBS News", "https://www.cbsnews.com/latest/rss/world", "americas", 0.8),
    Source("abcus", "ABC News", "https://abcnews.go.com/abcnews/internationalheadlines", "americas", 0.8),
    Source("latimes", "Los Angeles Times", "https://www.latimes.com/world-nation/rss2.0.xml", "americas", 0.7),
    Source("cnbc", "CNBC", "https://www.cnbc.com/id/100727362/device/rss/rss.html", "americas", 0.7),
    Source("fox", "Fox News", "https://moxie.foxnews.com/google-publisher/world.xml", "americas", 0.7),
    Source("mercopress", "MercoPress", "https://en.mercopress.com/rss/", "americas", 0.5),
    # Asie
    Source("scmp", "South China Morning Post", "https://www.scmp.com/rss/91/feed", "asia", 1.0),
    Source("straits", "The Straits Times", "https://www.straitstimes.com/news/world/rss.xml", "asia", 0.9),
    Source("japantimes", "The Japan Times", "https://www.japantimes.co.jp/feed/", "asia", 0.8),
    Source("hindu", "The Hindu", "https://www.thehindu.com/news/international/feeder/default.rss", "asia", 0.8),
    Source("toi", "The Times of India", "https://timesofindia.indiatimes.com/rssfeeds/296589292.cms", "asia", 0.7),
    # Blízký východ
    Source("aljazeera", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "mideast", 1.0),
    Source("timesisrael", "The Times of Israel", "https://www.timesofisrael.com/feed/", "mideast", 0.6),
    # Afrika
    Source("africanews", "Africanews", "https://www.africanews.com/feed/rss", "africa", 0.8),
    # Oceánie
    Source("abcau", "ABC Australia", "https://www.abc.net.au/news/feed/2942460/rss.xml", "oceania", 0.9),
)

SOURCES_BY_ID = {s.id: s for s in SOURCES}

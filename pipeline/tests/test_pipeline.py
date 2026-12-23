import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from svetdnes import summarize as summ
from svetdnes.extract import apply_extractive, context
from svetdnes.cluster import cluster_articles
from svetdnes.fetch import parse_feed
from svetdnes.models import Article, Cluster
from svetdnes.publish import build_report, publish
from svetdnes.rank import rank_events, score, voting_sources
from svetdnes.sources import Source

NOW = datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc)

EU1 = Source("eu1", "Euro One", "x", "europe", 1.0)
EU2 = Source("eu2", "Euro Two", "x", "europe", 1.0)
US1 = Source("us1", "US One", "x", "americas", 1.0)
US2 = Source("us2", "US Two", "x", "americas", 1.0)
US3 = Source("us3", "US Three", "x", "americas", 1.0)
AS1 = Source("as1", "Asia One", "x", "asia", 1.0)


def art(src, title, summary="", hours_ago=1, url=None):
    return Article(src, title, summary, url or f"https://{src.id}.test/{abs(hash(title))}",
                   NOW - timedelta(hours=hours_ago))


class ClusteringTest(unittest.TestCase):
    def test_same_story_clusters_and_different_stories_do_not(self):
        arts = [
            art(EU1, "Earthquake of magnitude 7.4 strikes northern Japan, tsunami warning issued"),
            art(US1, "Powerful 7.4 earthquake hits northern Japan, tsunami warning"),
            art(AS1, "Tsunami warning after strong earthquake strikes Japan's north"),
            art(EU2, "EU leaders agree new sanctions package against Russia at Brussels summit"),
            art(US2, "European Union approves fresh Russia sanctions at Brussels summit"),
            art(US3, "Local bakery wins award for sourdough bread"),
        ]
        clusters = cluster_articles(arts)
        by_title = {a.title: i for i, c in enumerate(clusters) for a in c.articles}
        self.assertEqual(by_title[arts[0].title], by_title[arts[1].title])
        self.assertEqual(by_title[arts[0].title], by_title[arts[2].title])
        self.assertEqual(by_title[arts[3].title], by_title[arts[4].title])
        self.assertNotEqual(by_title[arts[0].title], by_title[arts[3].title])
        self.assertNotEqual(by_title[arts[5].title], by_title[arts[0].title])

    def test_empty_input(self):
        self.assertEqual(cluster_articles([]), [])


class RankingTest(unittest.TestCase):
    def test_syndicated_copies_count_as_one_vote(self):
        t = "Ship sinks off coast, dozens missing"
        c = Cluster([art(US1, t), art(US2, t), art(US3, t)])
        self.assertEqual(len(voting_sources(c)), 1)

    def test_global_coverage_beats_single_region_flood(self):
        us_only = Cluster([art(US1, "a1"), art(US2, "a2"), art(US3, "a3")])
        global_ = Cluster([art(US1, "b1"), art(EU1, "b2"), art(AS1, "b3")])
        self.assertGreater(score(global_, NOW)[0], score(us_only, NOW)[0])

    def test_old_story_decays(self):
        fresh = Cluster([art(US1, "c1", hours_ago=2), art(EU1, "c2", hours_ago=2)])
        old = Cluster([art(US1, "d1", hours_ago=28), art(EU1, "d2", hours_ago=28)])
        self.assertGreater(score(fresh, NOW)[0], score(old, NOW)[0])

    def test_single_source_events_only_fill_gaps(self):
        arts = [
            art(EU1, "Volcano erupts in Iceland forcing evacuation of town"),
            art(US1, "Iceland volcano eruption forces town evacuation"),
            art(AS1, "Cat elected honorary mayor of tiny village"),
        ]
        events = rank_events(cluster_articles(arts), NOW, "2026-12-02", top_n=2)
        self.assertEqual(len(events), 2)
        self.assertEqual(len(events[0].voting_sources), 2)
        self.assertEqual(events[0].rank, 1)


class FeedParsingTest(unittest.TestCase):
    RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
    <item><title>Real news &amp; more</title><link>https://ex.test/world/1</link>
      <description>&lt;p&gt;Body text&lt;/p&gt;</description><pubDate>Wed, 02 Dec 2026 05:00:00 GMT</pubDate></item>
    <item><title>Match report</title><link>https://ex.test/sport/2</link></item>
    <item><title>Opinion: what it means</title><link>https://ex.test/world/3</link></item>
    <item><title>Great offer - Sponsored Content</title><link>https://ex.test/world/4</link></item>
    <item><title>No date item</title><link>https://ex.test/world/5</link></item>
    </channel></rss>"""

    def test_filters_and_cleans(self):
        items = parse_feed(EU1, self.RSS, NOW)
        self.assertEqual([a.title for a in items], ["Real news & more", "No date item"])
        self.assertEqual(items[0].summary, "Body text")
        self.assertTrue(items[0].date_known)
        self.assertFalse(items[1].date_known)


class FakeClient:
    """Místo llama-serveru: vrací připravené odpovědi."""

    def __init__(self, event_reply=None, overview="A volcano dominates the day.", translations=None, error=None):
        self.event_reply, self.overview, self.translations, self.error = event_reply, overview, translations or {}, error
        self.calls = 0

    def complete_json(self, system, user, schema, max_tokens=700):
        self.calls += 1
        if self.error:
            raise self.error
        return {"overview": self.overview} if "overview" in schema["properties"] else self.event_reply

    def translate(self, text, language, max_tokens=700):
        self.calls += 1
        if self.error:
            raise self.error
        return self.translations.get((text, language), f"[{language}] {text}")


def report_with_one_event():
    arts = [art(EU1, "Volcano erupts in Iceland, 24 evacuated", "Lava reached the town of Grindavik."),
            art(US1, "Iceland volcano eruption", "Residents were evacuated.")]
    events = rank_events(cluster_articles(arts), NOW, "2026-12-02", top_n=1)
    for e in events:
        apply_extractive(e)
    report = build_report("2026-12-02", NOW, events, None, "extractive", {"sources": 2, "articles": 2, "clusters": 1})
    for ej, e in zip(report["events"], events):
        ej["_context"] = context(e)
    return report


GOOD = {"title": "Volcano erupts in Iceland.", "summary": "Lava reached Grindavik; 24 people were evacuated.",
        "why": "", "location": "Iceland", "category": "katastrofa"}


class SummarizeTest(unittest.TestCase):
    def test_extractive_without_model(self):
        report = report_with_one_event()
        summ.summarize_report(report, None)
        e = report["events"][0]
        self.assertEqual(report["summarizer"], "extractive")
        self.assertFalse(e["aiSummary"])
        self.assertEqual(e["summary"], "")          # cizí perex se nepřebírá
        self.assertEqual(e["category"], "katastrofa")

    def test_model_summary_is_applied(self):
        report = report_with_one_event()
        summ.summarize_report(report, FakeClient(GOOD))
        e = report["events"][0]
        self.assertTrue(e["aiSummary"])
        self.assertEqual(e["title"], "Volcano erupts in Iceland")
        self.assertIsNone(e["whyItMatters"])
        self.assertEqual(e["location"], "Iceland")
        self.assertEqual(report["overview"], "A volcano dominates the day.")
        self.assertEqual(report["summarizer"], "local-llm")

    def test_invented_number_is_rejected(self):
        report = report_with_one_event()
        original = report["events"][0]["title"]
        bad = dict(GOOD, summary="Lava reached Grindavik; 300 people were evacuated.")
        summ.summarize_report(report, FakeClient(bad))
        self.assertFalse(report["events"][0]["aiSummary"])
        self.assertEqual(report["events"][0]["title"], original)
        self.assertEqual(report["summarizer"], "extractive")

    def test_model_failure_keeps_extractive(self):
        report = report_with_one_event()
        summ.summarize_report(report, FakeClient(error=summ.LLMUnavailable("down")))
        self.assertEqual(report["summarizer"], "extractive")


class NumbersTest(unittest.TestCase):
    def test_numbers_are_script_and_separator_independent(self):
        self.assertEqual(summ.numbers("1,500 troops, $3.5 billion, ٢٤ dead in 2026"), {"1500", "35", "24", "2026"})
        self.assertEqual(summ.numbers("1 500 vojáků, 3,5 miliardy"), {"1500", "35"})

    def test_translation_must_keep_numbers(self):
        self.assertTrue(summ._plausible("24 killed", "24 mrtvých"))
        self.assertFalse(summ._plausible("24 killed", "20 mrtvých"))
        self.assertFalse(summ._plausible("short", "x" * 100))
        self.assertFalse(summ._plausible("short", ""))


class TranslateTest(unittest.TestCase):
    def test_translates_and_drops_unfaithful_events(self):
        report = report_with_one_event()
        summ.summarize_report(report, FakeClient(GOOD))
        e = report["events"][0]
        good = FakeClient(translations={(e["title"], "Czech"): "Na Islandu vybuchla sopka.",
                                        (e["summary"], "Czech"): "Láva zasáhla Grindavík; evakuováno 24 lidí."})
        out = summ.translate_report(report, good, ["cs"])
        self.assertEqual(out["cs"]["events"][e["id"]]["title"], "Na Islandu vybuchla sopka")
        lying = FakeClient(translations={(e["summary"], "German"): "Lava erreichte Grindavik; 20 Menschen evakuiert."})
        self.assertEqual(summ.translate_report(report, lying, ["de"]), {})

    def test_unavailable_translator_stops(self):
        report = report_with_one_event()
        client = FakeClient(error=summ.LLMUnavailable("down"))
        self.assertEqual(summ.translate_report(report, client, ["cs", "de", "fr"]), {})
        self.assertEqual(client.calls, 1)


class PublishTest(unittest.TestCase):
    def test_base_translations_and_indexes(self):
        report = report_with_one_event()
        eid = report["events"][0]["id"]
        cs = {"overview": "Úvod", "events": {eid: {"title": "Sopka", "summary": "Láva", "whyItMatters": None,
                                                   "location": None}}}
        de = {"overview": None, "events": {eid: {"title": "Vulkan", "summary": "Lava", "whyItMatters": None,
                                                 "location": None}}}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            first = json.loads(json.dumps(report)); first["date"] = "2026-12-01"
            publish(out, first, {"cs": cs})
            publish(out, report, {"cs": cs, "de": de})
            publish(out, report, {"cs": cs})     # opakovaný běh bez němčiny ji musí uklidit
            index = json.loads((out / "index.json").read_text())
            index_cs = json.loads((out / "index.cs.json").read_text())
            latest = json.loads((out / "latest.json").read_text())
            latest_cs = json.loads((out / "latest.cs.json").read_text())
            self.assertFalse((out / "latest.de.json").exists())
            self.assertFalse((out / "reports" / "2026-12-02.de.json").exists())
        self.assertEqual([r["date"] for r in index["reports"]], ["2026-12-02", "2026-12-01"])
        self.assertEqual(index_cs["reports"][0]["topTitle"], "Sopka")
        self.assertEqual(latest["languages"], ["cs"])
        self.assertNotIn("_context", latest["events"][0])
        self.assertTrue(latest["generatedAt"].endswith("Z"))
        self.assertEqual(latest_cs["events"][eid]["title"], "Sopka")


if __name__ == "__main__":
    unittest.main()

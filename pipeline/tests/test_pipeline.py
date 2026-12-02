import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from svetdnes import summarize as summ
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
    model = "gemini-test-flash"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    def complete_json(self, system, user, max_tokens=8000):
        self.calls += 1
        reply = self.replies.pop(0) if self.replies else summ.AIUnavailable("no more replies")
        if isinstance(reply, Exception):
            raise reply
        return reply


def one_event():
    arts = [art(EU1, "Volcano erupts in Iceland", "Lava reached the town."),
            art(US1, "Iceland volcano eruption", "Residents were evacuated.")]
    return rank_events(cluster_articles(arts), NOW, "2026-12-02", top_n=1)


def english_reply(event_id):
    return {"overview": "A volcano dominates the day.", "events": [
        {"id": event_id, "title": "Volcano erupts in Iceland.", "summary": "Lava reached a town.",
         "why": "", "location": "Iceland", "category": "nonsense"},
        {"id": "unknown", "title": "x", "summary": "y"}]}


class SummarizeTest(unittest.TestCase):
    def test_without_key_is_extractive(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            events = one_event()
            result = summ.summarize(events)
        self.assertIsNone(result.overview)
        self.assertEqual(result.method, "extractive")
        self.assertEqual(result.translations, {})
        self.assertFalse(events[0].ai_summary)
        self.assertEqual(events[0].category, "katastrofa")

    def test_total_failure_falls_back(self):
        events = one_event()
        failing = FakeClient(*[summ.AIUnavailable("HTTP 500")] * 10)
        with mock.patch.object(summ, "make_client", return_value=failing):
            result = summ.summarize(events, languages=["cs", "de"])
        self.assertEqual(result.method, "extractive")
        self.assertEqual(result.translations, {})
        self.assertTrue(events[0].title)

    def test_english_then_translations(self):
        events = one_event()
        eid = events[0].id
        translation = {
            "cs": {"overview": "Den ovládá sopka.", "events": [
                {"id": eid, "title": "Na Islandu vybuchla sopka.", "summary": "Láva zasáhla město.",
                 "why": "", "location": "Island"}]},
            "de": "nesmysl",
        }
        client = FakeClient(english_reply(eid), translation)
        with mock.patch.object(summ, "make_client", return_value=client):
            result = summ.summarize(events, languages=["cs", "de"])
        e = events[0]
        self.assertTrue(e.ai_summary)
        self.assertEqual(e.title, "Volcano erupts in Iceland")
        self.assertIsNone(e.why_it_matters)
        self.assertIn(e.category, summ.CATEGORIES)
        self.assertEqual(result.overview, "A volcano dominates the day.")
        self.assertEqual(result.method, "llm:gemini-test-flash")
        self.assertEqual(set(result.translations), {"cs"})
        cs = result.translations["cs"]
        self.assertEqual(cs.overview, "Den ovládá sopka.")
        self.assertEqual(cs.events[eid]["title"], "Na Islandu vybuchla sopka")
        self.assertIsNone(cs.events[eid]["whyItMatters"])

    def test_quota_stops_further_translation_batches(self):
        events = one_event()
        client = FakeClient(english_reply(events[0].id), summ.AIUnavailable("HTTP 429: quota"))
        langs = ["cs", "sk", "pl", "hu", "ro", "de", "fr", "es"]
        with mock.patch.object(summ, "make_client", return_value=client):
            result = summ.summarize(events, languages=langs)
        self.assertEqual(client.calls, 2)
        self.assertEqual(result.translations, {})
        self.assertTrue(events[0].ai_summary)

    def test_translation_batches(self):
        events = one_event()
        client = FakeClient(english_reply(events[0].id), {}, {}, {})
        with mock.patch.object(summ, "make_client", return_value=client):
            summ.summarize(events, languages=list(summ.LANGUAGES))
        self.assertEqual(client.calls, 1 + -(-len(summ.LANGUAGES) // summ.TRANSLATE_BATCH))

    def test_model_autopick_prefers_newest_stable_flash(self):
        models = {"data": [{"id": "models/gemini-2.5-flash"}, {"id": "models/gemini-3-flash"},
                           {"id": "models/gemini-3-flash-lite"}, {"id": "models/gemini-3.5-flash-preview"},
                           {"id": "models/gemini-3-pro"}, {"id": "models/text-embedding-004"}]}
        with mock.patch.object(summ.ChatClient, "_request", return_value=models):
            self.assertEqual(summ.ChatClient("https://x", "k").model, "gemini-3-flash")

    def test_non_json_api_response_is_reported(self):
        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"OK"
        with mock.patch("urllib.request.urlopen", return_value=Resp()):
            with self.assertRaises(summ.AIUnavailable):
                summ.ChatClient("https://x", "k", model="m")._request("/chat/completions", {})


class PublishTest(unittest.TestCase):
    def test_base_translations_and_indexes(self):
        events = one_event()
        summ.apply_extractive(events[0])
        eid = events[0].id
        cs = summ.Translation("Úvod", {eid: {"title": "Sopka", "summary": "Láva", "whyItMatters": None,
                                             "location": None}})
        de = summ.Translation(None, {eid: {"title": "Vulkan", "summary": "Lava", "whyItMatters": None,
                                           "location": None}})
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            publish(out, build_report("2026-12-01", NOW, events, None, "x", {"sources": 2}, ["cs"]), {"cs": cs})
            publish(out, build_report("2026-12-02", NOW, events, None, "x", {"sources": 2}, ["cs", "de"]),
                    {"cs": cs, "de": de})
            # Opakovaný běh téhož dne bez němčiny musí němčinu uklidit.
            publish(out, build_report("2026-12-02", NOW, events, None, "x", {"sources": 2}, ["cs"]), {"cs": cs})

            index = json.loads((out / "index.json").read_text())
            index_cs = json.loads((out / "index.cs.json").read_text())
            latest = json.loads((out / "latest.json").read_text())
            latest_cs = json.loads((out / "latest.cs.json").read_text())
            self.assertFalse((out / "latest.de.json").exists())
            self.assertFalse((out / "reports" / "2026-12-02.de.json").exists())
            self.assertTrue((out / "reports" / "2026-12-02.cs.json").exists())

        self.assertEqual([r["date"] for r in index["reports"]], ["2026-12-02", "2026-12-01"])
        self.assertEqual(index_cs["reports"][0]["topTitle"], "Sopka")
        self.assertEqual(index["reports"][0]["topTitle"], events[0].title)
        self.assertEqual(latest["languages"], ["cs"])
        self.assertTrue(latest["generatedAt"].endswith("Z"))
        self.assertEqual(latest["events"][0]["sourceCount"], 2)
        self.assertEqual(latest_cs["date"], "2026-12-02")
        self.assertEqual(latest_cs["events"][eid]["title"], "Sopka")


if __name__ == "__main__":
    unittest.main()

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

    def __init__(self, reply=None, error=None):
        self.reply, self.error = reply, error

    def complete_json(self, system, user, max_tokens=6000):
        if self.error:
            raise self.error
        return self.reply


class SummarizeTest(unittest.TestCase):
    def _events(self):
        arts = [art(EU1, "Volcano erupts in Iceland", "Lava reached the town."),
                art(US1, "Iceland volcano eruption", "Residents were evacuated.")]
        return rank_events(cluster_articles(arts), NOW, "2026-12-02", top_n=1)

    def test_without_key_is_extractive(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            events = self._events()
            overview, method = summ.summarize(events)
        self.assertIsNone(overview)
        self.assertEqual(method, "extractive")
        self.assertFalse(events[0].ai_summary)
        self.assertEqual(events[0].category, "katastrofa")

    def test_ai_failure_falls_back(self):
        events = self._events()
        with mock.patch.object(summ, "make_client", return_value=FakeClient(error=summ.AIUnavailable("429"))):
            overview, method = summ.summarize(events)
        self.assertEqual(method, "extractive")
        self.assertTrue(events[0].title)
        self.assertFalse(events[0].ai_summary)

    def test_batch_output_is_validated(self):
        events = self._events()
        reply = {"overview": "Dnes dominuje sopka.", "events": [
            {"id": events[0].id, "title": "Na Islandu vybuchla sopka.", "summary": "Láva zasáhla město.",
             "why": "", "location": "Island", "category": "nesmysl"},
            {"id": "neexistuje", "title": "x", "summary": "y"}]}
        with mock.patch.object(summ, "make_client", return_value=FakeClient(reply)):
            overview, method = summ.summarize(events)
        e = events[0]
        self.assertTrue(e.ai_summary)
        self.assertEqual(e.title, "Na Islandu vybuchla sopka")
        self.assertIsNone(e.why_it_matters)
        self.assertEqual(e.location, "Island")
        self.assertIn(e.category, summ.CATEGORIES)
        self.assertEqual(overview, "Dnes dominuje sopka.")
        self.assertEqual(method, "llm:gemini-test-flash")

    def test_missing_events_stay_extractive(self):
        events = self._events()
        with mock.patch.object(summ, "make_client", return_value=FakeClient({"overview": "x", "events": []})):
            overview, method = summ.summarize(events)
        self.assertEqual(method, "extractive")
        self.assertIsNone(overview)
        self.assertFalse(events[0].ai_summary)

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
    def test_writes_latest_archive_and_index(self):
        events = SummarizeTest()._events()
        summ.apply_extractive(events[0])
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for date in ("2026-12-01", "2026-12-02"):
                publish(out, build_report(date, NOW, events, None, "extractive", {"sources": 2}))
            index = json.loads((out / "index.json").read_text())
            latest = json.loads((out / "latest.json").read_text())
        self.assertEqual([r["date"] for r in index["reports"]], ["2026-12-02", "2026-12-01"])
        self.assertEqual(latest["date"], "2026-12-02")
        self.assertTrue(latest["generatedAt"].endswith("Z"))
        self.assertEqual(latest["events"][0]["sourceCount"], 2)


if __name__ == "__main__":
    unittest.main()

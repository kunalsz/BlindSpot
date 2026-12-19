import json
from unittest.mock import Mock
import unittest
from collections import Counter
from pathlib import Path

from scripts.dashboard import Archive, Handler


@unittest.skipUnless(Path("data/processed/reconstruction/predictions.jsonl.gz").exists()
                     and Path("reports/examples.json").exists(),"build dashboard inputs")
class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Archive()

    def test_seasons_and_episode_drilldown(self):
        api = self.archive.api
        episodes = api.route("GET","/episodes",{"queryStringParameters":{"scope":"network"}})
        self.assertEqual(len(episodes),355)
        self.assertEqual(len(api.route("GET","/episodes",{})),19)
        network = api.catalog["network"]
        self.assertEqual(len(network["names"]),107)
        counts = Counter((r["city"],r["season"]) for r in episodes)
        for row in network["comparisons"]:
            self.assertEqual(counts[row["city"],row["season"]],row["episodes"])
        for item in episodes:
            run = api.episode(item["id"])
            self.assertEqual(run["site"],item["site"])
            self.assertEqual(len(run["channels"]),item["n_quarters"])
            for h in run["full_hours"]:
                self.assertAlmostEqual(h["excluded_mean"]-h["observed_mean"],h["exclusion_delta"])
                for edge in h["unusual_edges"]:
                    self.assertIn(edge["peer"],network["names"])
        self.assertEqual(self.archive.api.catalog["episodes"][0]["site"],"site_5024")

    def test_lab(self):
        lab = self.archive.api.catalog["network"]["lab"]
        self.assertFalse(lab["gate"]["passed"])
        self.assertEqual(len(lab["trials"]),7)
        for scenario, trial in lab["trials"].items():
            self.assertEqual(len(trial["examples"]),12)
            for e in trial["examples"]:
                self.assertEqual(e["scenario"],scenario)
                self.assertIn(e["site"],self.archive.catalog["names"])
                self.assertTrue(e["time"].startswith("2025-12-"))

    def test_local_query(self):
        handler = Mock()
        handler.server.archive = self.archive
        handler.path = "/episodes?scope=network"
        handler.command = "GET"
        Handler.do_GET(handler)
        handler.send_response.assert_called_once_with(200)
        self.assertEqual(len(json.loads(handler.wfile.write.call_args.args[0])),355)

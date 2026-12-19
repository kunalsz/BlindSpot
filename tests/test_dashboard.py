import json
import unittest
from pathlib import Path

from scripts.dashboard import Archive


@unittest.skipUnless(Path("reports/examples.json").exists() and
                     Path("data/processed/reliability/episodes.json").exists() and
                     Path("data/processed/panel.csv.gz").exists(), "build local evidence first")
class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Archive()
        cls.examples = json.loads(Path("reports/examples.json").read_text())

    def test_archive(self):
        catalog = self.archive.catalog
        self.assertEqual(len(catalog["episodes"]), 19)
        self.assertEqual(len(catalog["hours"]), 1464)
        self.assertEqual(len(catalog["names"]), 39)
        self.assertEqual(catalog["episodes"][0]["site"], "site_5024")
        for ep in catalog["episodes"]:
            self.assertEqual(ep["channels"][0]["time"], ep["first_label"])
            self.assertEqual(ep["channels"][-1]["time"], ep["last_label"])
            self.assertEqual({row["pm"] for row in ep["channels"]}, {ep["pm"]})
            for h in ep["full_hours"]:
                for peer in h["unusual_edges"]:
                    self.assertGreaterEqual(peer["support"], 700)
        json.dumps(catalog, allow_nan=False)

    def test_phase3_match_and_reset(self):
        times = self.archive.catalog["lead"]
        original = self.archive.compare(*times, "archive")
        for mode, case in [("archive", self.examples["1"]["lead"]["audit"]),
                           ("masked", self.examples["simulation"]["masked"]),
                           ("control", self.examples["simulation"]["original"])]:
            result = self.archive.compare(*times, mode)
            for key in ("means", "counts", "observed", "matched", "turnover", "status"):
                self.assertEqual(result[key], case[key])
        self.assertEqual(original, self.archive.compare(*times, "archive"))

    def test_invalid_input(self):
        a, b = self.archive.catalog["lead"]
        for args in ((b,a,"archive"),(a,a,"archive"),("unknown",b,"archive"),(a,b,"invalid")):
            with self.assertRaises(ValueError):
                self.archive.compare(*args)

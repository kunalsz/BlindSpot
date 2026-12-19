import json
import random
import unittest
from pathlib import Path

from blindspot.audit import audit
from scripts.reliability import DEST, bootstrap


class AuditTests(unittest.TestCase):
    def test_fixture(self):
        fixture = json.loads(Path("tests/fixtures/turnover.json").read_text())
        r = audit(fixture["before"], fixture["after"])
        self.assertTrue(r["reversal"])
        self.assertEqual(r["status"], "limited overlap")
        for key in ("observed", "matched", "exit", "entry", "overlap"):
            self.assertAlmostEqual(r[key], fixture["expected_rounded"][key], places=2)

    def test_missing(self):
        self.assertIsNone(audit({}, {"A": 1})["observed"])
        self.assertIsNone(audit({"B": 2}, {"A": 1})["matched"])
        self.assertEqual(audit(dict.fromkeys("ABCDE", 0), dict.fromkeys("ABCDE", 5))
                         ["status"], "direction uncertain")

    def test_conservation(self):
        rng = random.Random(42)
        for _ in range(1000):
            a, b = [{i: rng.random()*500 for i in range(12) if i==0 or rng.random()<0.7}
                    for _ in range(2)]
            r, rev = audit(a,b), audit(b,a)
            self.assertEqual(r, audit(dict(reversed(list(a.items()))), b))
            for key, inverse in (("observed","observed"), ("matched","matched"),
                                 ("exit","entry"), ("entry","exit")):
                self.assertAlmostEqual(r[key], -rev[inverse], delta=1e-8)
            self.assertAlmostEqual(sum(x["delta"] for x in r["rows"]), r["observed"], delta=1e-8)
            self.assertAlmostEqual(r["exit"]+r["entry"], r["turnover"], delta=1e-8)

    def test_blocks(self):
        self.assertEqual(bootstrap([(1,4,2,4)]*10,3,20)["interval_pp"], [25,25])
        self.assertIsNone(bootstrap([(0,0,2,4)]*5,3,10))


@unittest.skipUnless((DEST/"summary.json").exists(), "run scripts.reliability first")
class EvidenceTests(unittest.TestCase):
    def test_pinned_data(self):
        report = json.loads((DEST/"summary.json").read_text())
        self.assertEqual(report["raw_rows"], 1904767)
        winter = {r["city"]: r for r in report["comparisons"] if r["season"]=="winter"}
        self.assertEqual(sum(r["stations"] for r in winter.values()), 107)
        self.assertEqual(winter["Delhi"]["episodes"], 19)
        self.assertEqual(winter["Delhi"]["strict"]["distortion_ge10"], 81)
        self.assertEqual(sum(len(r["both_end_ist_and_rising"]) for r in winter.values()), 7)
        graph = next(r for r in report["graph"] if r["city"]=="Delhi" and r["season"]=="winter")
        self.assertEqual((graph["evaluated_edges"],graph["pair_hours"],graph["exceedances"]),
                         (227,310062,5075))

    def test_alipur(self):
        runs = json.loads((DEST/"episodes.json").read_text())
        r = next(x for x in runs if x["site"]=="site_5024" and x["n_quarters"]==164)
        self.assertEqual([r[k] for k in ("pm","pm10_values","no2_values","temperature_values",
                                         "humidity_values")], [161,38,142,78,46])
        self.assertEqual(len(r["full_hours"]), 40)
        self.assertEqual(r["hours_with_divergence"], 33)
        for h in r["full_hours"]:
            self.assertAlmostEqual(h["exclusion_delta"], (h["excluded_mean"]-161)/(h["peer_count"]+1))

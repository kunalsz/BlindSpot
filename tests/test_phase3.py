import json
import unittest
from datetime import datetime
from pathlib import Path

import duckdb

from evaluation.scan import HOUR, dropout, scan
from scripts.fetch import SHA


class ValidationTests(unittest.TestCase):
    def test_gaps_and_no_denominator(self):
        start = datetime(2025,11,1)
        sites = dict.fromkeys("abcdef",20)
        hours = {start:sites, start+HOUR:{}, start+2*HOUR:sites}
        r,_ = scan(hours,1)
        self.assertEqual((r["unsupported"],r["pairs_with_empty"]),(2,2))
        self.assertIsNone(r["reversal_rate"])
        r,_ = scan(hours,2)
        self.assertEqual(r["supported"],1)
        self.assertIsNone(r["among_turnover"])

    def test_dropout_preserves_inputs(self):
        t = datetime(2025,11,1)
        sites = {i:i for i in range(10)}
        sim = dropout({t:sites,t+HOUR:sites})
        self.assertEqual(sim["hidden"],[9,8])
        self.assertEqual(sim["original"]["observed"],0)
        self.assertEqual(sim["masked"]["observed"],-1)
        self.assertEqual(len(sites),10)

    def test_interruptions_and_season_edges(self):
        with duckdb.connect() as db:
            db.execute("""CREATE TABLE readings AS SELECT 'Delhi' city,'A' site,'A' label,
                CASE WHEN i<6 THEN 'summer' ELSE 'winter' END season,
                TIMESTAMP '2025-11-01' + i*INTERVAL '15 minutes' t,
                CASE WHEN i=13 THEN NULL ELSE 42 END pm,
                NULL pm10,NULL no2,NULL temperature,NULL humidity
                FROM range(34) r(i) WHERE i<>21""")
            db.execute(Path("sql/episodes.sql").read_text())
            self.assertEqual(db.execute("SELECT n_quarters,pm10_values FROM episodes").fetchall(),
                             [(12,0)])


@unittest.skipUnless(Path("reports/scan.json").exists(),"run evaluation.scan first")
class ScanTests(unittest.TestCase):
    def test_reports(self):
        report=json.loads(Path("reports/scan.json").read_text())
        self.assertEqual(report["sha256"],SHA)
        self.assertEqual(len(report["scans"]),48)
        for r in report["scans"]:
            self.assertEqual(r["supported"]+r["unsupported"],1464-r["lag_hours"])
            self.assertLessEqual(r["reversals"],r["with_turnover"])
        for row in report["detector"]:
            expected=row["trials"] if row["labels"]>=12 else 0
            self.assertEqual((row["flagged"],row["exact_boundaries"]),(expected,expected))
        m=report["missingness"]
        self.assertAlmostEqual(m["equal_strata_pp"],1.56,places=2)
        self.assertEqual(m["strata_count"],936)
        self.assertEqual(len(m["omit_target_fixed_split"]),39)
        rates=sorted(100*r["fraction_missing"] for r in m["strata"]
                     if r["city"]=="Delhi" and r["season"]=="winter")
        self.assertEqual([round(r,2) for r in rates],[4.47,5.97])

import gzip
import hashlib
import json
import unittest
from datetime import timedelta
from pathlib import Path

import duckdb

from scripts.prepare import (DEST, H, IST, OUT, Q, START, classify, hour,
                             normalize, repeats)


class PanelTests(unittest.TestCase):
    def test_quarantine(self):
        for v in [-1, float("inf"), float("nan")]:
            self.assertEqual(classify([v]), ("invalid", None))
        self.assertEqual(classify([0, 0]), ("valid", 0))
        self.assertEqual(classify([3500]), ("valid", 3500))
        self.assertEqual(classify([None, 5]), ("conflict", None))
        self.assertEqual(classify([None]), ("null", None))

    def test_duplicate_and_identity(self):
        readings, names, stats = normalize([
            ("A", "first", START, 10), ("A", "first", START, 10),
            ("A", "new", START + Q, 11), ("A", "new", START + Q, 12)])
        self.assertEqual(stats["duplicate_extras"], 1)
        self.assertEqual(len(names["A"]), 2)
        self.assertEqual(readings["A"][START + Q], ("conflict", None))
        with self.assertRaises(ValueError):
            normalize([("A", "site", START + timedelta(seconds=1), 1)])

    def test_boundaries_and_partial(self):
        self.assertEqual(START.astimezone(IST).isoformat(), "2025-11-01T00:00:00+05:30")
        series = {START + i*Q: ("valid", i) for i in (0, 1, 2, 4)}
        row = hour("A", START, series, (START, START + H), set())
        self.assertEqual(row[2:10], (None, 1, 3, 0, 1, 0, 0, "partial"))
        empty = hour("A", START, {}, (START + H, START + 2*H), set())
        self.assertEqual(empty[2:4], (None, None))
        self.assertEqual(empty[9:11], ("absent", 0))

    def test_repeated_values_require_continuity(self):
        series = {START + i*Q: ("valid", 9) for i in range(12)}
        self.assertEqual(repeats(series), set(series))
        del series[START + 6*Q]
        self.assertFalse(repeats(series))


@unittest.skipUnless(OUT.exists() and (DEST / "panel.csv.gz").exists(), "run prepare first")
class SourceCheck(unittest.TestCase):
    def test_pinned_panel(self):
        manifest = json.loads(Path("data/manifest.json").read_text())
        raw = gzip.decompress((DEST / "panel.csv.gz").read_bytes())
        self.assertEqual(hashlib.sha256(raw).hexdigest(), manifest["panel_csv_sha256"])
        with duckdb.connect() as db:
            db.execute("SET TimeZone='UTC'")
            # Independent IST bucketing and typed comparisons against every raw hour.
            db.execute("""
                CREATE TEMP TABLE comparison AS
                WITH local_rows AS (
                  SELECT "Station ID" station, "PM2.5 (µg/m³)" x,
                         "Timestamp" AT TIME ZONE 'Asia/Kolkata' local_ts
                  FROM 'data/raw/2025.parquet'
                  WHERE "City" = 'Delhi' AND "State" = 'Delhi'
                ), src AS (
                  SELECT station, date_trunc('hour', local_ts) AT TIME ZONE 'Asia/Kolkata' hour_utc,
                         count(*) n, count(x) k, avg(x) v
                  FROM local_rows
                  WHERE local_ts >= '2025-11-01' AND local_ts < '2026-01-01'
                  GROUP BY 1,2
                )
                SELECT * FROM read_csv_auto('data/processed/panel.csv.gz') p
                FULL JOIN src USING(station,hour_utc)
            """)
            counts = db.execute("""
                SELECT count(*), count(distinct (station,hour_utc)), count(pm25),
                       count(pm25_min3), count(*) FILTER (WHERE
                         valid IS DISTINCT FROM coalesce(k,0) OR
                         absent IS DISTINCT FROM 4-coalesce(n,0) OR
                         (pm25 IS NOT NULL) <> (coalesce(k,0)=4) OR
                         (pm25_min3 IS NOT NULL) <> (coalesce(k,0)>=3) OR
                         abs(pm25-v)>0.000001 OR abs(pm25_min3-v)>0.000001)
                FROM comparison
            """).fetchone()
        self.assertEqual(counts, (58560, 58560, 51361, 55633, 0))

import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from blindspot.replay import snapshots


def row(i, pm=10):
    return (str(datetime(2025, 11, 1) + timedelta(minutes=i*15)), pm, i, None, i, i, 22, 5)


class DetectorTests(unittest.TestCase):
    def test_prefix_and_lifecycle(self):
        rows = [row(i) for i in range(26)]
        frames = list(snapshots("site", rows))
        for n in range(1, len(rows)):
            self.assertEqual(list(snapshots("site", rows[:n])), frames[:n])
        self.assertFalse(any(f["incident"] for f in frames[:11]))
        self.assertEqual(frames[11]["event"], "opened")
        self.assertEqual(frames[11]["pm10_distinct"], 12)
        self.assertEqual(frames[11]["no2_distinct"], 0)
        self.assertEqual(frames[23]["event"], "continued")
        self.assertEqual(frames[11]["incident"], frames[23]["incident"])

    def test_breaks(self):
        for value in (None, -1, float("nan"), 11):
            rows = [row(i) for i in range(12)] + [row(12, value), row(13)]
            frames = list(snapshots("site", rows))
            self.assertEqual(frames[12]["event"], "changed" if value == 11 else "interrupted")
            self.assertEqual(frames[13]["count"], 1)
            self.assertIsNone(frames[13]["incident"])
        self.assertEqual(list(snapshots("site", [row(0), row(2)]))[-1]["count"], 1)
        for i in (0, 1):
            with self.assertRaises(ValueError):
                list(snapshots("site", [row(1), row(i)]))


@unittest.skipUnless(Path("data/raw/2025.parquet").exists(), "fetch pinned archive")
class ArchiveTests(unittest.TestCase):
    def test_recorded_windows(self):
        from scripts.streams import streams
        data = streams(json.loads(Path("data/manifest.json").read_text())["source_sha256"])
        for key, opened, length in (("alipur", "2025-11-19 03:15:00", 164),
                                    ("rohini", "2025-12-14 18:15:00", 76)):
            frames = list(snapshots(**data[key]))
            self.assertEqual([f["time"] for f in frames if f["event"] == "opened"], [opened])
            peak = max(frames, key=lambda f: f["count"])
            self.assertEqual(peak["count"], length)
            self.assertEqual(frames[frames.index(peak)+1]["event"], "interrupted")
            if key == "alipur":
                self.assertEqual(peak["pm"], 161)
                self.assertEqual([peak[c+"_distinct"] for c in
                                  ("pm10","no2","temperature","humidity")], [38,142,78,46])
        self.assertFalse(any(f["event"] for f in snapshots(**data["control"])))

import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

from scripts.live import FOCUS, SLOT, analyze, arrivals, scan
from scripts.openaq import FeedError, OpenAQ, stamp

NOW = datetime(2026, 12, 19, 18, tzinfo=timezone.utc)
PM = dict(id=2, units="µg/m³")


def sample(i, value=10, duration=SLOT):
    end = NOW - i*SLOT
    return dict(parameter=PM, value=value, flagInfo={"hasFlags": False},
                period=dict(datetimeFrom=dict(utc=stamp(end-duration)),
                            datetimeTo=dict(utc=stamp(end))))


class LiveTests(unittest.TestCase):
    def test_sorted_unique_window(self):
        rows = [sample(i) for i in range(12)] + [sample(0), sample(-1), sample(96)]
        result = analyze(1, rows, NOW)
        self.assertEqual(result["usable"], 12)
        self.assertEqual(result["review_times"], [NOW.isoformat()])
        self.assertEqual(result["age_minutes"], 0)

    def test_conflicts_and_flags_break_sequence(self):
        rows = [sample(i) for i in range(1, 15)] + [sample(4, 12)]
        rows[7]["flagInfo"]["hasFlags"] = True
        result = analyze(1, rows, NOW)
        self.assertEqual(result["review_times"], [])
        self.assertEqual(result["internal_missing_slots"], 2)
        self.assertEqual(result["trailing_slots"], 1)
        self.assertEqual(result["rejected"], {"flagged": 1, "conflicting_ends": 1})

    def test_other_cadence_and_unusable(self):
        r = analyze(1, [sample(i*4, duration=4*SLOT) for i in range(12)], NOW)
        self.assertFalse(r["quarter_hour"])
        self.assertNotIn("review_times", r)
        bad = [sample(i, v) for i, v in enumerate([None, -1, float("nan")])]
        bad.append(dict(sample(4), parameter=dict(id=2, units="ppm")))
        r = analyze(1, bad, NOW)
        self.assertEqual(r["status"], "no_usable_data")
        self.assertIsNone(r["age_minutes"])

    def test_newly_visible_only_in_previous_query_window(self):
        old = dict(analyze(1, [sample(2)], NOW), cutoff=stamp(NOW), requested=stamp(NOW+SLOT))
        new = dict(analyze(1, [sample(i) for i in (-1, 1, 2)], NOW+2*SLOT),
                   received=stamp(NOW+2*SLOT))
        self.assertEqual(arrivals(old, new), [
            dict(end=stamp(NOW-SLOT), lower_seconds=1800, upper_seconds=2700)])
        self.assertEqual(arrivals(None, new), [])

    def test_discovery(self):
        api = OpenAQ("test")
        loc = dict(id=6932, name="Alipur, Delhi - DPCC", provider=dict(id=168),
                   datetimeLast=dict(utc=stamp(NOW)), coordinates={}, isMobile=False,
                   sensors=[dict(id=123, parameter=PM)])
        api.fetch = Mock(return_value=[loc, dict(loc, id=2, name="Noida"),
                                       dict(loc, id=3, datetimeLast=dict(utc=stamp(NOW-31*24*4*SLOT))),
                                       dict(loc, id=4, isMobile=True)])
        self.assertEqual([x["location_id"] for x in api.discover(NOW)], [6932])

    def test_partial_failure(self):
        api = Mock()
        api.discover.return_value = [dict(location_id=i, sensor_ids=[i]) for i in FOCUS]
        api.measurements.side_effect = [FeedError("HTTP 500"), [sample(3)]]
        result = scan(api, NOW)
        self.assertEqual(result["median_age_minutes"], 45)
        self.assertEqual(result["sensors"][0]["status"], "fetch_error")
        self.assertEqual(result["missing_focus"], [])

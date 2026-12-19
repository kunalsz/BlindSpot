import json
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from blindspot.handler import serve
from blindspot.monitor import build

NOW = datetime(2026, 12, 19, 19, 36, tzinfo=timezone.utc)
CUTOFF = "2026-12-19T19:00:15Z"
END = "2026-12-19T17:30:00Z"


def reading(sid, site, pm):
    return dict(sensor_id=sid, location_id=site, name="Delhi", status="ok",
                latest_end=END, quarter_hour=True, usable=1, internal_missing_slots=0,
                observations=[dict(end=END, pm25=pm)])


class MonitorTests(unittest.TestCase):
    def test_clock_gaps_and_location_weighting(self):
        sensors = [reading(1,1,300), reading(2,1,280)]
        sensors.extend(reading(i,i,i*10) for i in range(3,8))
        sensors.append(reading(8,3,10))
        data = build(dict(cutoff=CUTOFF, sensors=sensors), {1:CUTOFF}, [], NOW)
        self.assertEqual(data["poll_age"],35)
        self.assertEqual(data["median_age"],126)
        self.assertEqual(len(data["times"]),96)
        idx = data["times"].index(END)
        s = data["sensors"][0]
        self.assertEqual(s["typical"][idx],50)
        self.assertIsNone(s["pm"][idx-1])
        self.assertTrue(s["assessed"])
        self.assertFalse(data["sensors"][1]["assessed"])

    def test_incomplete_and_old_signals(self):
        missing = dict(sensor_id=2, location_id=2, name="Other", status="fetch_error")
        old = dict(status="active",last_seen="2026-12-12T01:00:00Z")
        data = build(dict(cutoff=CUTOFF, sensors=[reading(1,1,25),missing]), {},
                     [old,dict(old,status="recovered")],NOW)
        self.assertEqual(data["incidents"],[old])
        self.assertIsNone(data["sensors"][1]["age"])
        self.assertTrue(all(v is None for v in data["sensors"][0]["typical"]))

    def test_live_does_not_need_archive_and_hides_errors(self):
        event = dict(rawPath="/live",requestContext={"http":{"method":"GET"}})
        with patch.dict(os.environ,{"CASES_TABLE":"test","AWS_SAM_LOCAL":""}):
            with patch("blindspot.handler.read_live",return_value={"sensors":[]}):
                self.assertEqual(serve(event,None)["statusCode"],200)
            with patch("blindspot.handler.read_live",side_effect=ValueError("private")):
                r=serve(event,None)
                self.assertEqual(r["statusCode"],503)
                self.assertEqual(json.loads(r["body"]),{"error":"unavailable"})
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(json.loads(serve(event,None)["body"]),{"error":"offline"})

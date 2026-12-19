import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

from scripts.companions import CHANNELS, STEP, collect, normalize, summarize
from scripts.openaq import AccessError, FeedError, stamp

NOW = datetime(2026, 12, 19, 18, 7, tzinfo=timezone.utc)
END = NOW.replace(minute=0)


def reading(i, value, key=1):
    end = END-i*STEP
    return dict(parameter=dict(id=key, units=CHANNELS[key][1]), value=value,
                period=dict(datetimeFrom=dict(utc=stamp(end-STEP)), datetimeTo=dict(utc=stamp(end))))


def source():
    api = Mock()
    meta = [dict(id=k, parameter=dict(id=k, units=u)) for k, (_, u) in CHANNELS.items()]
    api.companions = {i:meta for i in range(10)}
    api.measurements.side_effect = lambda k, now: [reading(i, i, k) for i in range(12)]
    return api


class CompanionTests(unittest.TestCase):
    def test_rejections_and_conflicts(self):
        rows = [reading(0, 0), reading(0, 0), reading(1, 1), reading(1, 2), reading(2, -1),
                dict(reading(3, 1), flagInfo=dict(hasFlags=True)), reading(4, float("nan")),
                reading(-1, 1), reading(96, 1), reading(5, 3, 5),
                dict(reading(6, 4), parameter=dict(id=1, units="ppm"))]
        rows.append(reading(7, 1))
        rows[-1]["period"]["datetimeFrom"]["utc"] = stamp(END-11*STEP)
        self.assertEqual(normalize(rows, 1, NOW), {stamp(END):0})
        self.assertFalse(normalize([reading(0, 101, 98)], 98, NOW))
        self.assertEqual(normalize([reading(0, -5, 100)], 100, NOW), {stamp(END):-5})

    def test_repeat_window_excludes_nearby_changes(self):
        report = dict(sensors=[dict(location_id=1, review_times=["flag"])])
        channels = collect(source(), report, NOW, float("inf"))["1"]
        case = dict(kind="repeat", status="interrupted", start=stamp(END-8*STEP),
                    last_end=stamp(END-5*STEP))
        r = summarize(case, channels, stamp(NOW), "poll")
        self.assertEqual(len(r["times"]),4)
        self.assertEqual(len(r["channels"]),4)
        for c in r["channels"]:
            self.assertEqual(c["series"],[8,7,6,5])
            self.assertEqual(c["distinct"],4)

    def test_delay_excludes_last_pm_and_missing_is_null(self):
        channels = collect(source(), dict(sensors=[dict(location_id=1, age_minutes=200)]),
                           NOW, float("inf"))["1"]
        del channels[0]["values"][stamp(END-STEP)]
        case = dict(kind="delay", status="active", last_end=stamp(END-2*STEP))
        data = summarize(case,channels,stamp(NOW),"poll")
        self.assertEqual(data["channels"][0]["series"],[None,0])
        self.assertEqual(data["channels"][0]["count"],1)
        self.assertIsNone(summarize(dict(case,status="recovered"),channels,stamp(NOW),"poll"))

    def test_optional_failures_and_request_cap(self):
        api = source()
        self.assertEqual(collect(api,dict(sensors=[dict(location_id=1,age_minutes=50)]),NOW,0),{})
        report = dict(sensors=[dict(location_id=i,status="no_usable_data") for i in range(10)])
        data = collect(api,report,NOW,float("inf"))
        self.assertEqual(len(data),6)
        self.assertEqual(api.measurements.call_count,24)
        self.assertNotEqual(set(data),set(collect(api,report,NOW+STEP,0)))
        api.measurements.side_effect = [FeedError(),AccessError()]
        data = collect(api,report,NOW,float("inf"))
        self.assertEqual([c["status"] for c in next(iter(data.values()))],
                         ["fetch error","access limited","deferred","deferred"])
        self.assertEqual(api.measurements.call_count,26)

    def test_unlisted_and_ambiguous(self):
        api=source()
        api.companions[1]=api.companions[1][:1]+[dict(id=999,parameter=dict(id=1,units="µg/m³"))]
        items=collect(api,dict(sensors=[dict(location_id=1,age_minutes=181)]),NOW,0)["1"]
        self.assertEqual([c["status"] for c in items],["ambiguous","unlisted","unlisted","unlisted"])
        api.measurements.assert_not_called()

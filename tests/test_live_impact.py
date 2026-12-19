from datetime import datetime, timedelta, timezone
from unittest import TestCase

from blindspot.monitor import live_impact, build

END = datetime(2026, 12, 19, 18, 30, tzinfo=timezone.utc)
TIMES = [(END-timedelta(minutes=i*15)).strftime("%Y-%m-%dT%H:%M:%SZ") for i in reversed(range(8))]


def compare(before, after, size=6):
    data = {t: before if i < 4 else after for i, t in enumerate(TIMES)}
    return live_impact(TIMES, data, set(range(size)))["pairs"][0]


class LiveImpactTests(TestCase):
    def test_reversal_and_signed_identity(self):
        a = dict.fromkeys(range(5),100) | {5:400}
        b = dict.fromkeys(range(5),120) | {6:60}
        pair = compare(a,b,7)
        self.assertEqual(pair["counts"], [6,6,5])
        self.assertEqual(pair["status"], "direction changes")
        self.assertTrue(pair["supported"])
        self.assertEqual(pair["matched"],20)
        self.assertEqual(pair["exit"],-50)
        self.assertEqual(pair["entry"],-10)
        self.assertEqual(pair["turnover"],-60)
        self.assertAlmostEqual(sum(r["delta"] for r in pair["rows"]),pair["observed"])

    def test_deadband_and_support(self):
        a = dict.fromkeys(range(5),100)
        b = dict.fromkeys(range(5),105)
        self.assertEqual(compare(a,b)["status"], "direction uncertain")
        self.assertEqual(compare(a,b)["turnover"],0)
        for pair in [compare(a,b,11),compare(a,{}),compare({},{}),
                     compare(a,dict.fromkeys(range(1,6),150)),
                     compare(dict.fromkeys(range(8),100),dict.fromkeys(range(3,11),130),11)]:
            self.assertFalse(pair["supported"])
            self.assertIsNone(pair["reversal"])

    def test_strict_hour_and_no_future_values(self):
        groups = {t:dict.fromkeys(range(6),50) for t in TIMES}
        del groups[TIMES[-1]][5]
        groups[TIMES[4]][0]=90
        times = TIMES + ["2026-12-19T18:45:00Z"]
        groups[times[-1]] = {5:999}
        pair, = live_impact(times, groups, range(6))["pairs"]
        self.assertEqual((pair["start"],pair["end"]), (TIMES[3],TIMES[7]))
        self.assertEqual(pair["counts"],[6,5,5])
        self.assertEqual(pair["matched"],2)
        self.assertEqual(live_impact(TIMES[1:],groups,range(6))["pairs"],[])

    def test_location_weighting_and_late_data(self):
        def sensor(sid,site,v):
            return dict(sensor_id=sid,location_id=site,status="ok",quarter_hour=True,
                        observations=[dict(end=t,pm25=v) for t in TIMES],name=str(sid))
        sensors = [sensor(i,i,10) for i in range(6)] + [sensor(7,0,30)]
        report=dict(sensors=sensors,cutoff=TIMES[-1])
        data=build(report,{},[],END)["impact"]
        self.assertEqual(data["locations"],6)
        self.assertEqual(data["pairs"][0]["counts"],[6,6,6])
        self.assertAlmostEqual(data["pairs"][0]["means"][0],70/6)
        sensors[1]["observations"].pop()
        changed=build(report,{},[],END)["impact"]["pairs"][0]
        self.assertEqual(changed["counts"],[6,5,5])
        self.assertEqual(data["pairs"][0]["counts"],[6,6,6])

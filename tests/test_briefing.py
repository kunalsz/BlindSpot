import unittest
from math import log1p

from blindspot.audit import audit
from blindspot.briefing import crosswalk, investigate, relevant_pair


class BriefingTests(unittest.TestCase):
    def setUp(self):
        self.stations = [dict(location_id=i, name=f"S{i}, Delhi - DPCC",
                              coordinates=dict(latitude=28.6,longitude=77+i/100)) for i in range(1,7)]
        self.history = dict(labels={"a":"S1, New Delhi - DPCC", "b":"S2, Delhi - DPCC"},
                            edges=[dict(s1="b", s2="a", rho=.88, support=900,
                                        center=log1p(100)-log1p(160),cutoff=.1)], sha256="hash")
        self.before = {i:100 for i in range(1,7)}
        self.before[1] = 160
        self.start = "2026-12-19T16:30:00Z"
        self.end = "2026-12-19T17:30:00Z"
        self.cutoff = "2026-12-19T19:15:00Z"
        self.pair = dict(audit(self.before,self.before), start=self.start,end=self.end,supported=True)
        self.case = dict(sensor_id=11,location_id=1,status="interrupted",kind="repeat",
                         start="2026-12-19T14:45:00Z",last_end=self.end,
                         last_seen=self.cutoff, threshold_end=self.end,count=12,pm25=160)
        self.snapshot = dict(sensors=[dict(sensor=11, assessed=True,status="ok")],cutoff=self.cutoff,
                             incidents=[self.case],poll_age=3,impact=dict(pairs=[self.pair]))

    def run_brief(self):
        investigate(self.snapshot,self.stations,self.history)
        return self.case["brief"]

    def test_repeat_exclusion_and_reverse_edge(self):
        result = self.run_brief()
        comp = result["comparison"]
        self.assertAlmostEqual(comp["effect"],-10)
        self.assertEqual(comp["without"],100)
        self.assertEqual([n["location"] for n in comp["nearby"]],[2,3,4])
        self.assertFalse(comp["peers"][0]["unusual"])
        self.assertAlmostEqual(comp["peers"][0]["residual"],0)
        self.assertIn("gap",result["action"])

    def test_delay_uses_exit_and_earlier_peers(self):
        self.case.update(kind="delay", status="active", last_end=self.start, age_minutes=165,
                         peer_age_minutes=60)
        self.pair.update(audit(self.before,dict.fromkeys(range(2,7),120)))
        comp = self.run_brief()["comparison"]
        self.assertEqual(comp["peer_hour"],self.start)
        self.assertEqual(comp["peers"][0]["pm25"],100)
        self.assertEqual(comp["nearby"][0]["pm25"],120)
        self.assertEqual(comp["effect"],-10)
        self.case.update(status="recovered")
        self.assertIsNone(self.run_brief()["comparison"])

    def test_stale_and_failed_checks(self):
        self.snapshot["poll_age"]=30
        self.assertIsNone(self.run_brief()["comparison"])
        self.snapshot["poll_age"]=1
        self.snapshot["sensors"][0]["assessed"]=False
        self.assertEqual(self.run_brief()["assessment"],"earlier")
        self.snapshot["sensors"][0].update(assessed=True,status="fetch_error")
        self.assertIsNone(self.run_brief()["comparison"])

    def test_ambiguous_names_and_different_operators(self):
        sites={1:self.stations[0],2:self.stations[0]}
        self.assertEqual(crosswalk(sites,self.history["labels"]),{})
        self.stations[0]["name"]="S1, Delhi - CPCB"
        self.assertFalse(self.run_brief()["comparison"]["peers"])

    def test_unsupported_or_partial_hours(self):
        self.pair["supported"]=False
        self.assertIsNone(self.run_brief()["comparison"])
        self.pair["supported"]=True
        self.case["start"]="2026-12-19T17:00:00Z"
        self.assertIsNone(relevant_pair(self.case,[self.pair]))

    def test_stale_companions_excluded(self):
        self.case["companions"]=dict(cutoff=self.start,channels=[dict(label="NO₂",distinct=2,count=4)])
        self.assertNotIn("NO₂",str(self.run_brief()["findings"]))
        self.case["companions"]["cutoff"]=self.cutoff
        self.assertIn("NO₂",str(self.run_brief()["findings"]))

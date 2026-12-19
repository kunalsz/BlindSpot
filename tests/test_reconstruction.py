import json
import unittest
from unittest.mock import patch

from evaluation.baselines import METHODS, calibrate, fit, interval, predict, ranks
from evaluation.masks import BLOCKS, SCENARIOS, masks
from evaluation.reconstruct import REPORT, aggregate, direction, gate, metrics, replay


class Experiments(unittest.TestCase):
    def test_fit_pair_support_and_offset(self):
        rows = [dict(a=i,b=i+4,c=101-i,d=1) for i in range(100)]
        rows[-1]["rare"] = 1
        graph = fit(rows)
        self.assertNotIn("rare",graph)
        self.assertEqual(graph["a"],[("b",1.0,-4.0)])
        self.assertEqual(graph["b"],[("a",1.0,4.0)])
        self.assertEqual(ranks([8,0,8]),[2.5,1,2.5])

    def test_masks(self):
        rows = [{i:i for i in range(10)} for _ in range(96)]
        del rows[0][1]
        graph = {i:[((i+1)%10,1,0),((i+2)%10,1,0)] for i in range(10)}
        for case in SCENARIOS:
            result = masks(rows,graph,case,11)
            self.assertEqual(result,masks(rows,graph,case,11))
            self.assertTrue(any(result))
            self.assertTrue(all(m<=r.keys() for m,r in zip(result,rows)))
            if case in BLOCKS or case=="shared6":
                length = 6 if case=="shared6" else int(case[5:])
                for t,mask in enumerate(result):
                    if mask and (not t or not result[t-1]):
                        self.assertEqual(result[t:t+length],[mask]*length)
                        self.assertEqual(len(mask),3 if case=="shared6" else 1)
            if case=="peak20":
                self.assertTrue(all(m=={8,9} for m in result if m))

    def test_no_history_leakage(self):
        graph = {"a":[("b",1,1),("c",0.25,-1)]}
        rows = [dict(a=9999,b=5,c=7) for _ in range(7)]
        def predictions():
            with patch("evaluation.reconstruct.masks",return_value=[{"a"}]*7):
                points,_ = replay(rows,range(7),[{"a":3}],graph,[],"block12",11)
            return [tuple(p[m] for m in METHODS) for p in points]
        expected = [(3,6,6)]*6+[(None,6,6)]
        self.assertEqual(predictions(),expected)
        rows[0]["a"]=0
        self.assertEqual(predictions(),expected)
        self.assertIsNone(predict({"b":1},{},0,"a",graph)[0]["weighted"])

    def test_interval_pooling_and_floor(self):
        events = [dict(time=i,site="A",truth=i,bin=str(i%2),last=0,weighted=0,median=0)
                  for i in range(100)]
        self.assertFalse(calibrate(events[:50]*3))
        radii = calibrate(events)
        self.assertEqual(interval(radii,"last",events[0]),(0,89,"pooled"))
        self.assertIsNone(interval({},"last",events[0]))

    def test_panel_denominators(self):
        self.assertEqual([direction(x) for x in [-6,-5,0,5,6]],[-1,0,0,0,1])
        a = dict.fromkeys(range(6),0)
        b = {**a,0:60}
        visible = dict.fromkeys(range(1,6),0)
        before = (a,a,{m:a for m in METHODS})
        after = (b,visible,{"weighted":b,"last":visible,"median":visible})
        event, = aggregate(before,after,[list(a)],{})
        self.assertEqual(event["truth"],10)
        self.assertEqual(event["matched"],0)
        self.assertEqual(metrics([event],"weighted",True)["direction_error"],0)
        self.assertEqual(metrics([event],"last",True)["abstained"],1)
        self.assertFalse(list(aggregate(before,after,[list(range(7))],{})))

    def test_gate_requires_strict_improvement(self):
        row = dict(scenario="block6",last=0,weighted=0,median=4,truth=0)
        self.assertFalse(gate([row],METHODS,"mae")["passed"])
        self.assertFalse(gate([],METHODS,"mae")["passed"])


@unittest.skipUnless(REPORT.exists(),"run evaluation.reconstruct first")
class ReportTests(unittest.TestCase):
    def test_reconciliation(self):
        report = json.loads(REPORT.read_text())
        self.assertEqual(set(report["test"]),set(SCENARIOS))
        total = 0
        for s,results in report["test"].items():
            for kind in ("points","changes"):
                summary = results[kind]
                self.assertEqual(len({r["total"] for r in summary["common"].values()}),1)
                for method,m in summary["all"].items():
                    self.assertEqual(m["total"],m["answered"]+m["abstained"])
                    self.assertEqual(m["total"],sum(seed[s][kind]["all"][method]["total"]
                                                   for seed in report["by_seed"].values()))
                    if kind=="points":
                        self.assertEqual(m["answered"],m["intervals"])
            total += results["points"]["all"]["weighted"]["total"]
        self.assertEqual(total,report["test_targets"])

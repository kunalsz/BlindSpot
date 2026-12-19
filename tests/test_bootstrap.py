import json
import unittest
from pathlib import Path
from statistics import mean

from blindspot.handler import health


class BootstrapTests(unittest.TestCase):
    def test_health(self):
        response = health({}, None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(json.loads(response["body"])["status"], "ok")

    def test_fixture_arithmetic(self):
        fixture = Path(__file__).parent / "fixtures/turnover.json"
        case = json.loads(fixture.read_text())
        a, b = [{k: v for k, v in case[t].items() if v is not None}
                for t in ("before", "after")]
        common = a.keys() & b.keys()
        early, late = (mean(panel[i] for i in common) for panel in (a, b))
        result = {
            "observed": mean(b.values()) - mean(a.values()),
            "matched": late - early,
            "exit": early - mean(a.values()),
            "entry": mean(b.values()) - late,
            "overlap": len(common) / len(a.keys() | b.keys()),
        }
        self.assertAlmostEqual(result["observed"], sum(result[k] for k in
                               ("matched", "exit", "entry")))
        rounded = {k: round(v, 2) for k, v in result.items()}
        rounded["limited_overlap"] = len(common) < 5 or result["overlap"] < 0.5
        self.assertEqual(rounded, case["expected_rounded"])

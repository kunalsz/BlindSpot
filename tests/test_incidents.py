from datetime import datetime, timedelta, timezone
from unittest import TestCase

from blindspot.incidents import advance, context
from scripts.openaq import stamp

END = datetime(2026, 12, 18, 14, tzinfo=timezone.utc)
STEP = timedelta(minutes=15)


def sample(values, offset=-13, poll=0, age=75, site=1):
    return dict(location_id=site, sensor_id=10*site, name=f"site {site}", status="ok",
                cutoff=stamp(END+(poll+5)*STEP), quarter_hour=True, age_minutes=age,
                latest_end=stamp(END+(poll+5)*STEP-timedelta(minutes=age)),
                observations=[dict(end=stamp(END+(offset+i)*STEP), pm25=v)
                              for i, v in enumerate(values) if v is not None])


def check(sensor, prior=None, peer_age=75, n=5):
    others = [sample([30]*12, site=i+2, age=peer_age) for i in range(n)]
    return advance(prior or {}, sensor, context([sensor]+others), "source")


class IncidentTests(TestCase):
    def test_open_extend_change_and_replay(self):
        _, changes = check(sample([10]*11))
        self.assertFalse(changes)
        state, (case,) = check(sample([10]*12))
        self.assertEqual(case["count"], 12)
        self.assertEqual(case["peak"]["difference"], -20)
        self.assertEqual(case["peak"]["peer_sites"], 5)
        self.assertIsNone(check(sample([10]*12), state))
        state, (later,) = check(sample([10]*13, poll=1), state)
        self.assertEqual(later["first_seen"], case["first_seen"])
        self.assertEqual(later["count"], 13)
        self.assertEqual(later["polls"], 2)
        _, (ended,) = check(sample([10]*13+[11], poll=2), state)
        self.assertEqual(ended["status"], "changed")

    def test_gap_and_late_repair(self):
        state, (case,) = check(sample([10]*12+[None, 10]))
        self.assertEqual(case["status"], "interrupted")
        _, (fixed,) = check(sample([10]*14, poll=1), state)
        self.assertEqual(fixed["id"], case["id"])
        self.assertEqual(fixed["count"], 14)
        self.assertEqual(fixed["status"], "active")

    def test_multiple_runs_with_rolling_window(self):
        before, (run,) = check(sample([11]*90, offset=-90))
        _, (after,) = check(sample([11]*91, offset=-89, poll=1), before)
        self.assertEqual(after["id"], run["id"])
        self.assertEqual(after["count"], 92)
        _, cases = check(sample([11]*12+[10]*12))
        self.assertEqual(len(cases), 2)

    def test_missing_data_and_error_are_not_recovery(self):
        state, _ = check(sample([22]*12))
        failed = dict(sample([], poll=1), status="fetch_error")
        after, changes = check(failed, state)
        self.assertFalse(changes)
        self.assertEqual(after["cases"], state["cases"])
        empty = dict(sample([], poll=2), status="no_usable_data", age_minutes=None,
                     quarter_hour=False, latest_end=None)
        after, changes = check(empty, after)
        self.assertEqual(after["cases"], state["cases"])
        self.assertFalse(changes)

    def test_delay_requires_corroboration_and_recovery(self):
        state, changes = check(sample([], age=195))
        self.assertFalse(changes)
        state, (case,) = check(sample([], age=210, poll=1), state)
        self.assertEqual(case["kind"], "delay")
        self.assertEqual(case["status"], "active")
        state, (case,) = check(sample([], age=225, poll=2), state, peer_age=210)
        self.assertEqual(case["status"], "active")
        state, (case,) = check(sample([], age=75, poll=3), state)
        self.assertEqual(case["status"], "recovered")
        self.assertFalse(state["cases"])

    def test_widespread_delay_low_support_and_failed_polls(self):
        for age, n in [(190, 5), (60, 4)]:
            state, _ = check(sample([], age=210), peer_age=age, n=n)
            self.assertEqual(state["streak"], 0)
        state, _ = check(sample([], age=210))
        state, _ = check(dict(sample([], poll=1), status="schema_error"), state)
        _, changes = check(sample([], poll=2, age=240), state)
        self.assertFalse(changes)

    def test_correction_and_non_quarter_data(self):
        state, _ = check(sample([11]*12))
        _, (case,) = check(sample([11]*6+[12]+[11]*5, poll=1), state)
        self.assertEqual(case["status"], "revised")
        _, cases = check(dict(sample([11]*12), quarter_hour=False))
        self.assertFalse(cases)

    def test_successful_empty_polls_and_return_of_data(self):
        def empty(poll):
            return dict(sample([], poll=poll), status="no_usable_data",
                        quarter_hour=False, age_minutes=None, latest_end=None)

        state, _ = check(empty(0))
        state, (case,) = check(empty(1), state)
        self.assertEqual(case["status"], "active")
        state, changes = check(sample([], poll=2), state, n=0)
        self.assertFalse(changes)
        _, (case,) = check(sample([], poll=3), state)
        self.assertEqual(case["status"], "recovered")

    def test_location_votes_and_max_deviation(self):
        sensor = sample([10]*12)
        other = sample([40]*12, site=2)
        state, (case,) = advance({}, sensor, context([sensor]+[other]*6), "archive")
        self.assertEqual(case["peer_sites"], 1)
        self.assertIsNone(case["peak"])
        state, (case,) = check(sample([10]*12, poll=1), state)
        self.assertEqual(case["peak"]["difference"], -20)
        self.assertEqual(case["peak"]["archive"], "source")
        _, (later,) = advance(state, sample([10]*12, poll=2),
                               context([sample([15]*12, site=i+2) for i in range(5)]), "other")
        self.assertEqual(later["peak"], case["peak"])

    def test_streak_expires_across_missed_polls(self):
        state, _ = check(sample([], age=195))
        state, changes = check(sample([], age=240, poll=3), state)
        self.assertEqual(state["streak"], 1)
        self.assertFalse(changes)

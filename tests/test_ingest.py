import gzip
import json
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock, patch

from scripts.ingest import ingest, persist
from scripts.openaq import AccessError, OpenAQ
from urllib.error import HTTPError


class Conflict(Exception):
    pass


NOW = datetime(2026, 12, 19, 18, 52, tzinfo=timezone.utc)


def sensor():
    return dict(sensor_id=1, cutoff="2026-12-19T18:52:00Z", status="ok",
                observations=[dict(end="2026-12-19T17:30:00Z", pm25=22.7)],
                coordinates={"latitude": 28.7}, newly_visible=[])


class IngestTests(unittest.TestCase):
    def setUp(self):
        self.table = Mock()
        self.table.meta.client.exceptions.ConditionalCheckFailedException = Conflict
        self.api = Mock(raw={"1": [{"value": 22.7}]})
        self.s3 = Mock()
        self.report = dict(discovered=1, sensors=[sensor()], missing_focus=[],
                           cutoff=sensor()["cutoff"], median_age_minutes=82)

    def run_poll(self):
        with patch("scripts.ingest.scan", return_value=self.report):
            return ingest(self.api, self.table, self.s3, "archive", NOW)

    def test_snapshot_and_numeric_state(self):
        summary = self.run_poll()
        self.assertEqual(summary["archive"], "delhi/2026/12/19/1845.json.gz")
        upload = self.s3.put_object.call_args.kwargs
        self.assertEqual(upload["IfNoneMatch"], "*")
        self.assertEqual(json.loads(gzip.decompress(upload["Body"]))["raw"], self.api.raw)
        state = self.table.update_item.call_args.kwargs["ExpressionAttributeValues"]
        self.assertEqual(state[":reading"]["pm25"], Decimal("22.7"))
        self.assertNotIn("observations", state[":check"])

    def test_duplicate_skips_provider(self):
        self.table.update_item.side_effect = Conflict
        with patch("scripts.ingest.scan") as scan:
            result = ingest(self.api, self.table, self.s3, "archive", NOW)
            self.assertEqual(result["status"], "duplicate")
            scan.assert_not_called()
        self.s3.put_object.assert_not_called()

    def test_storage_failure_does_not_advance_station(self):
        self.s3.put_object.side_effect = RuntimeError()
        with self.assertRaises(RuntimeError):
            self.run_poll()
        self.assertEqual(self.table.update_item.call_count, 1)

    def test_partial_preserves_good_reading(self):
        self.report["sensors"].append(dict(sensor_id=2, status="fetch_error", cutoff="now"))
        with self.assertRaisesRegex(RuntimeError, "Incomplete"):
            self.run_poll()
        self.s3.put_object.assert_called_once()
        self.assertEqual(self.table.update_item.call_count, 3)
        self.assertNotIn("last_reading", self.table.update_item.call_args.kwargs["UpdateExpression"])

    def test_regression_updates_health_only(self):
        self.table.update_item.side_effect = [Conflict, None]
        persist(self.table, sensor(), "archive")
        update = self.table.update_item.call_args.kwargs
        self.assertNotIn("last_end", update["UpdateExpression"])
        self.assertIn("checked < :cutoff", update["ConditionExpression"])

    def test_rate_limit_aborts_without_key_in_error(self):
        api = OpenAQ("private-test")
        api.http = Mock()
        api.http.open.side_effect = HTTPError("url", 429, "limit", {}, None)
        with self.assertRaises(AccessError) as error:
            api.discover(NOW)
        self.assertNotIn("private-test", str(error.exception))
        self.assertEqual(api.http.open.call_count, 1)

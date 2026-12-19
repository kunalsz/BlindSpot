"""One scheduled poll of Delhi PM2.5. Archive before advancing any station."""
import gzip
import json
import os
import time
from datetime import datetime, timezone
from decimal import Decimal

from scripts.live import scan
from scripts.companions import collect
from scripts.cases import publish_cases
from scripts.openaq import OpenAQ, stamp


class RecordingFeed(OpenAQ):
    def __init__(self, key):
        super().__init__(key)
        self.raw = {}

    def measurements(self, sensor, now):
        rows = super().measurements(sensor, now)
        json.dumps(rows, allow_nan=False)
        self.raw[str(sensor)] = rows
        return rows


def station_update(sensor, archive):
    """Keep last good data across failures, late responses and older backfills."""
    check = {k: v for k, v in sensor.items() if k not in ("observations", "newly_visible")}
    check["archive"] = archive
    update = "SET checked = :cutoff, latest_check = :check"
    values = {":cutoff": sensor["cutoff"], ":check": check}
    if sensor["status"] == "ok":
        last = sensor["observations"][-1]
        values.update({":end": last["end"], ":reading": last})
        update += ", last_end = :end, last_reading = :reading"
    return dict(Key={"pk": f"sensor#{sensor['sensor_id']}"},
                UpdateExpression=update,
                ConditionExpression="attribute_not_exists(checked) OR checked < :cutoff",
                ExpressionAttributeValues=json.loads(json.dumps(values, allow_nan=False),
                                                     parse_float=Decimal))


def persist(table, sensor, archive):
    params = station_update(sensor, archive)
    # Never let a delayed earlier invocation overwrite a more recent poll.
    conflict = table.meta.client.exceptions.ConditionalCheckFailedException
    if ":end" in params["ExpressionAttributeValues"]:
        params["ConditionExpression"] = ("(" + params["ConditionExpression"] +
                                         ") AND (attribute_not_exists(last_end) OR last_end <= :end)")
        try:
            table.update_item(**params)
            return
        except conflict:
            # A newer poll can contain older measurements. Update health only.
            params["UpdateExpression"] = "SET checked = :cutoff, latest_check = :check"
            params["ConditionExpression"] = "attribute_not_exists(checked) OR checked < :cutoff"
            del params["ExpressionAttributeValues"][":end"]
            del params["ExpressionAttributeValues"][":reading"]
    try:
        table.update_item(**params)
    except conflict:
        pass


def ingest(api, table, s3, bucket, now, incidents=None):
    slot = now.replace(minute=now.minute//15*15, second=0, microsecond=0)
    try:
        table.update_item(Key={"pk": "poll"}, UpdateExpression="SET last_slot = :slot",
                          ConditionExpression="attribute_not_exists(last_slot) OR last_slot < :slot",
                          ExpressionAttributeValues={":slot": stamp(slot)})
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return {"status": "duplicate", "slot": stamp(slot)}
    deadline = time.monotonic() + 240
    report = scan(api, now)
    try:
        report["companions"] = collect(api, report, now, deadline)
    except Exception as exc:
        # A malformed optional response must not block the primary PM2.5 archive.
        report["companions"] = {}
        print(json.dumps({"companion_error": type(exc).__name__}))
    key = f"delhi/{slot:%Y/%m/%d/%H%M}.json.gz"
    payload = json.dumps({"report": report, "raw": api.raw}, allow_nan=False,
                         separators=(",", ":")).encode()
    s3.put_object(Bucket=bucket, Key=key, Body=gzip.compress(payload, compresslevel=5),
                  ContentType="application/json", ContentEncoding="gzip", IfNoneMatch="*")
    sensors = report["sensors"]
    for sensor in sensors:
        persist(table, sensor, key)
    summary = dict(cutoff=report["cutoff"], archive=key, stations=report["discovered"],
                   usable=sum(s["status"] == "ok" for s in sensors),
                   errors=sum(s["status"].endswith("_error") for s in sensors),
                   missing_focus=report["missing_focus"],
                   median_age_minutes=report["median_age_minutes"])
    summary["companion_sites"] = len(report["companions"])
    summary["companion_failures"] = sum(
        item["status"] in ("access limited", "deferred", "fetch error")
        for group in report["companions"].values() for item in group)
    if incidents:
        summary["incidents"] = publish_cases(*incidents, report, key)
    print(json.dumps(summary))
    if summary["errors"] or not summary["usable"] or summary["missing_focus"]:
        raise RuntimeError("Incomplete Delhi poll. See archived status and log summary.")
    return summary


def main(event, context):
    import boto3
    key = boto3.client("secretsmanager").get_secret_value(
        SecretId=os.environ["OPENAQ_SECRET"])["SecretString"]
    table = boto3.resource("dynamodb").Table(os.environ["STATIONS_TABLE"])
    return ingest(RecordingFeed(key), table, boto3.client("s3"),
                  os.environ["HISTORY_BUCKET"], datetime.now(timezone.utc).replace(microsecond=0),
                  (boto3.client("dynamodb"), os.environ["INCIDENTS_TABLE"]))

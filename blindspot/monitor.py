"""Read a consistent poll's measurements and the private incident register."""
import gzip
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from statistics import fmean, median

from .audit import audit
from .briefing import baseline, investigate


def utc(label):
    return datetime.fromisoformat(label.replace("Z", "+00:00"))


def age(now, label):
    return int((now - utc(label)).total_seconds() // 60)


def live_impact(times, grouped, locations):
    """Compare adjacent completed IST hours, using measurement period ends."""
    hours = []
    for i in range(3, len(times)):
        label = times[i]
        if (utc(label)+timedelta(hours=5, minutes=30)).minute:
            continue
        quarters = [grouped.get(t, {}) for t in times[i-3:i+1]]
        complete = set.intersection(*(set(q) for q in quarters))
        panel = {site: fmean(q[site] for q in quarters) for site in complete}
        hours.append((label, panel))
    pairs = []
    minimum = max(5, (len(locations)+1)//2)
    for (start, before), (end, after) in zip(hours, hours[1:]):
        result = audit(before, after)
        if min(len(before), len(after)) < minimum:
            result.update(status="limited coverage", reversal=None)
        elif result["status"] in ("no common sites", "limited overlap"):
            result["reversal"] = None
        result["supported"] = result["reversal"] is not None
        result.update(start=start, end=end)
        pairs.append(result)
    return dict(locations=len(locations), minimum=minimum, pairs=pairs[::-1])


def build(report, states, incidents, now):
    cutoff = report["cutoff"]
    rows = report["sensors"]
    end = utc(cutoff)
    end = end.replace(minute=end.minute//15*15, second=0, microsecond=0)
    times = [(end-timedelta(minutes=15*i)).strftime("%Y-%m-%dT%H:%M:%SZ")
             for i in reversed(range(96))]
    # One vote per location for a given period. A second sensor is not a peer.
    values = defaultdict(lambda: defaultdict(list))
    series = {}
    for s in rows:
        samples = {}
        if s.get("quarter_hour"):
            for r in s["observations"]:
                samples[r["end"]] = r["pm25"]
                values[r["end"]][s["location_id"]].append(r["pm25"])
        series[s["sensor_id"]] = samples
    grouped = {t: {k: median(v) for k, v in sites.items()} for t, sites in values.items()}
    sensors = []
    for s in rows:
        sid = s["sensor_id"]
        pm = [series[sid].get(t) for t in times]
        typical = []
        for t in times:
            others = [v for k,v in grouped.get(t, {}).items() if k != s["location_id"]]
            typical.append(round(median(others), 2) if len(others) >= 5 else None)
        last = s.get("latest_end")
        sensors.append(dict(sensor=sid, location=s["location_id"], name=s["name"],
                            status=s["status"], latest=last, age=age(now,last) if last else None,
                            value=s["observations"][-1]["pm25"] if last else None,
                            usable=s.get("usable"), gaps=s.get("internal_missing_slots"),
                            aligned=s.get("quarter_hour", False), pm=pm, typical=typical,
                            assessed=states.get(sid)==cutoff))
    recent = [c for c in incidents if c["status"] == "active" or
              utc(c["last_seen"]) >= utc(cutoff)-timedelta(days=1)]
    recent.sort(key=lambda c: (c["status"] == "active", c["last_seen"]), reverse=True)
    ages = [s["age"] for s in sensors if s["age"] is not None]
    return dict(cutoff=cutoff, read_at=now.isoformat(), poll_age=age(now,cutoff),
                median_age=median(ages) if ages else None, times=times,
                impact=live_impact(times, grouped, {s["location_id"] for s in rows}),
                sensors=sensors, incidents=recent, missing_focus=report.get("missing_focus", []))


def read_live():
    import boto3
    from boto3.dynamodb.types import TypeDeserializer

    decode = TypeDeserializer()
    client = boto3.client("dynamodb")
    pages = client.get_paginator("scan").paginate(TableName=os.environ["CASES_TABLE"],
                                                 ConsistentRead=True)
    states, incidents = {}, []
    archive = cutoff = None
    for page in pages:
        for item in page["Items"]:
            row = decode.deserialize({"M": item})
            if row["sk"] == "state":
                sid = int(row["pk"].split("#")[1])
                states[sid] = row["checked"]
                if cutoff is None or row["checked"] > cutoff:
                    cutoff = row["checked"]
                    archive = json.loads(row["body"])["archive"]
            else:
                incidents.append(row)
    if not archive or not re.fullmatch(r"delhi/\d{4}/\d{2}/\d{2}/\d{4}\.json\.gz", archive):
        raise ValueError("No poll available")
    obj = boto3.client("s3").get_object(Bucket=os.environ["FEED_BUCKET"], Key=archive)
    report = json.loads(gzip.decompress(obj["Body"].read()))["report"]
    if report["cutoff"] != cutoff:
        raise ValueError("Poll mismatch")
    result = build(report, states, incidents, datetime.now(timezone.utc))
    # DynamoDB uses Decimal for all numbers, including integer IDs.
    snapshot = json.loads(json.dumps(result, default=lambda v: int(v) if isinstance(v, Decimal)
                                 and v == int(v) else float(v), allow_nan=False))
    if snapshot["incidents"]:
        investigate(snapshot, report["sensors"], baseline())
    return snapshot

"""On-demand Delhi feed validation. No cloud writes or alert delivery."""
import argparse
import getpass
import json
import math
import os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile

from blindspot.replay import snapshots
from scripts.openaq import AccessError, FeedError, OpenAQ, is_pm, stamp, utc

FOCUS = {6932, 10831}
SLOT = timedelta(minutes=15)


def analyze(sensor, rows, now):
    """Use completed period ends in (now - 24h, now], independent of arrival order."""
    buckets = defaultdict(set)
    rejected = Counter()
    periods = Counter()
    for row in rows:
        period = row["period"]
        end = utc(period["datetimeTo"])
        if not now - timedelta(days=1) < end <= now:
            continue
        if not is_pm(row["parameter"]):
            rejected["units_or_parameter"] += 1
            continue
        duration = end - utc(period["datetimeFrom"])
        periods[str(duration)] += 1
        value = row["value"]
        if row.get("flagInfo", {}).get("hasFlags"):
            rejected["flagged"] += 1
        elif type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            rejected["invalid"] += 1
        elif duration <= timedelta(0):
            rejected["period"] += 1
        else:
            buckets[end].add((duration, value))
    readings = {}
    for end, candidates in sorted(buckets.items()):
        if len(candidates) != 1:
            rejected["conflicting_ends"] += 1
            continue
        duration, value = candidates.pop()
        readings[end] = (duration, value)
    last = max(readings, default=None)
    gaps = Counter((b-a).total_seconds()/60 for a, b in zip(readings, list(readings)[1:]))
    quarter = bool(readings) and all(
        duration == SLOT and end.timestamp() % 900 == 0
        for end, (duration, _) in readings.items())
    result = dict(sensor_id=sensor, status="ok" if last else "no_usable_data",
                  periods=dict(periods), spacing_minutes=dict(gaps), rejected=dict(rejected),
                  usable=len(readings), latest_end=stamp(last) if last else None,
                  age_minutes=round((now-last).total_seconds()/60, 1) if last else None,
                  quarter_hour=quarter, observations=[
                      dict(end=stamp(t), seconds=int(d.total_seconds()), pm25=v)
                      for t, (d, v) in readings.items()])
    if quarter:
        series = ((t.isoformat(), v, None, None, None, None, None, 0)
                  for t, (_, v) in readings.items())
        frames = list(snapshots(f"openaq-{sensor}", series))
        result.update(internal_missing_slots=int((last-min(readings))/SLOT)+1-len(readings),
                      trailing_slots=int((now-last)/SLOT),
                      longest_run=max(f["count"] for f in frames),
                      review_times=[f["time"] for f in frames if f["event"] == "opened"])
    return result


def arrivals(previous, current):
    """Bound newly visible period ages between two successful, overlapping polls."""
    if not previous or previous["status"] != "ok" or current["status"] != "ok":
        return []
    cutoff = utc({"utc": previous["cutoff"]})
    before = utc({"utc": previous["requested"]})
    after = utc({"utc": current["received"]})
    known = {r["end"] for r in previous["observations"]}
    bounds = []
    for row in current["observations"]:
        end = utc({"utc": row["end"]})
        if row["end"] not in known and cutoff - timedelta(days=1) < end <= cutoff <= before < after:
            bounds.append(dict(end=row["end"], lower_seconds=int((before-end).total_seconds()),
                               upper_seconds=int((after-end).total_seconds())))
    return bounds


def scan(api, now, focus=False, prior=None):
    prior = {s["sensor_id"]: s for s in (prior or {}).get("sensors", [])}
    locations = api.discover(now)
    if not locations:
        raise FeedError("No matching Delhi locations")
    found = {l["location_id"] for l in locations}
    stations = []
    for location in locations:
        if focus and location["location_id"] not in FOCUS:
            continue
        for sid in location["sensor_ids"]:
            requested = stamp(datetime.now(timezone.utc))
            try:
                result = analyze(sid, api.measurements(sid, now), now)
            except (FeedError, KeyError, ValueError, TypeError, AttributeError) as exc:
                result = dict(sensor_id=sid, status="fetch_error" if isinstance(exc, FeedError)
                              else "schema_error")
            result.update(cutoff=stamp(now), requested=requested, received=stamp(datetime.now(timezone.utc)))
            result["newly_visible"] = arrivals(prior.get(sid), result)
            stations.append({**location, **result})
    ages = [s["age_minutes"] for s in stations if s["status"] == "ok"]
    return dict(source="CPCB via OpenAQ v3", cutoff=stamp(now), units="µg/m³",
                discovered=len(found), missing_focus=sorted(FOCUS-found),
                median_age_minutes=median(ages) if ages else None, sensors=stations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--focus", action="store_true", help="Only query Alipur and Rohini")
    args = parser.parse_args()
    key = os.environ.get("OPENAQ_API_KEY") or getpass.getpass("OpenAQ API key: ")
    if not key.strip():
        raise SystemExit("OpenAQ key required")
    dest = Path("data/processed/live") / ("focus.json" if args.focus else "delhi.json")
    previous = json.loads(dest.read_text()) if dest.exists() else None
    try:
        report = scan(OpenAQ(key.strip()), datetime.now(timezone.utc).replace(microsecond=0), args.focus, previous)
    except (AccessError, FeedError) as exc:
        raise SystemExit(str(exc)) from None
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=dest.parent, delete=False) as f:
        json.dump(report, f, indent=2, allow_nan=False)
    os.replace(f.name, dest)
    print(report["cutoff"], report["discovered"], "locations discovered")
    print("Sensor status", dict(Counter(s["status"] for s in report["sensors"])))
    print("Median measurement age (min)", report["median_age_minutes"])
    for s in report["sensors"]:
        if s["location_id"] in FOCUS:
            print(s["name"], s["status"], "periods", s.get("periods"),
                  "age (min)", s.get("age_minutes"), "longest run", s.get("longest_run"))
    print("Newly visible periods", sum(len(s["newly_visible"]) for s in report["sensors"]))
    for s in report["sensors"]:
        if s.get("review_times"):
            print("Review", s["name"], s["review_times"], "longest run", s["longest_run"])
    print("Saved", dest)
    if report["missing_focus"] or any(s["status"].endswith("_error") for s in report["sensors"]):
        raise SystemExit("Incomplete scan. Check missing_focus and sensor status in report.")
    if report["median_age_minutes"] is None:
        raise SystemExit("No usable measurements")


if __name__ == "__main__":
    main()

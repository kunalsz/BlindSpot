"""Poll-time reliability cases. All labels are UTC measurement period ends."""
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median

from .replay import THRESHOLD

STEP = timedelta(minutes=15)
MIN_PEERS = 5
MIN_AGE = 180
EXCESS = 90


def dt(label):
    return datetime.fromisoformat(label.replace("Z", "+00:00"))


def context(sensors):
    """Give each location one vote even if OpenAQ lists multiple sensors."""
    ages = defaultdict(list)
    readings = defaultdict(lambda: defaultdict(list))
    for s in sensors:
        if s["status"] != "ok":
            continue
        site = s["location_id"]
        ages[site].append(s["age_minutes"])
        if s["quarter_hour"]:
            for row in s["observations"]:
                readings[row["end"]][site].append(row["pm25"])
    return ages, readings


def peers(values, site):
    others = [median(v) for k, v in values.items() if k != site]
    return len(others), median(others) if len(others) >= MIN_PEERS else None


def runs(rows):
    start = 0
    for i, row in enumerate(rows):
        nxt = rows[i+1] if i+1 < len(rows) else None
        if nxt and nxt["pm25"] == row["pm25"] and dt(nxt["end"])-dt(row["end"]) == STEP:
            continue
        yield rows[start:i+1], nxt
        start = i+1


def repeats(sensor, readings, previous):
    cases = {}
    rows = sensor["observations"]
    for run, nxt in runs(rows):
        first, last = run[0]["end"], run[-1]["end"]
        value = run[0]["pm25"]
        # Match the overlap when a long run moves past the 24-hour window edge.
        old = next((c for c in previous.values() if c["kind"] == "repeat"
                    and c["pm25"] == value and c["last_end"] >= first and c["start"] <= last
                    and c["id"] not in cases), None)
        if len(run) < THRESHOLD and not old:
            continue
        if old and first == rows[0]["end"] and old["start"] < first and (
                dt(sensor["cutoff"])-dt(first) >= timedelta(days=1)-STEP):
            first = old["start"]
        if 1+(dt(last)-dt(first))//STEP < THRESHOLD:
            continue
        key = old["id"] if old else "repeat#" + first
        n, typical = peers(readings.get(last, {}), sensor["location_id"])
        # Preserve the largest observed same-period deviation and its source.
        peak = old.get("peak") if old else None
        for row in run:
            count, med = peers(readings.get(row["end"], {}), sensor["location_id"])
            if med is not None and (not peak or abs(value-med) > abs(peak["difference"])):
                peak = dict(end=row["end"], peer_sites=count, peer_pm25=med, difference=value-med,
                            cutoff=sensor["cutoff"])
        status = "active"
        if nxt:
            status = "changed" if dt(nxt["end"])-dt(last) == STEP else "interrupted"
        cases[key] = dict(id=key, kind="repeat", status=status, start=first, last_end=last,
                          pm25=value, count=1+(dt(last)-dt(first))//STEP,
                          threshold_end=(dt(first)+(THRESHOLD-1)*STEP).strftime("%Y-%m-%dT%H:%M:%SZ"),
                          peer_sites=n, peer_pm25=typical, peak=peak, next_end=nxt["end"] if nxt else None)
    return cases


def advance(previous, sensor, network, archive):
    """Return a bounded working set and durable incident writes for one sensor."""
    now = sensor["cutoff"]
    if previous and previous["checked"] >= now:
        return None
    ages, readings = network
    old = previous.get("cases", {})
    site = sensor["location_id"]
    n, typical = peers(ages, site)
    state = dict(checked=now, cases={}, status=sensor["status"], archive=archive,
                 peer_age_minutes=typical, peer_sites=n, streak=0)
    changes = []
    if sensor["status"].endswith("_error"):
        state["cases"] = old
        return state, changes

    current = repeats(sensor, readings, old) if sensor.get("quarter_hour") else {}
    age = sensor.get("age_minutes")
    delayed = typical is not None and (age is None or (age >= MIN_AGE and age >= typical+EXCESS))
    lag = next((c for c in old.values() if c["kind"] == "delay" and c["status"] == "active"), None)
    if delayed:
        consecutive = previous.get("streak") and STEP/2 <= dt(now)-dt(previous["checked"]) <= 2*STEP
        state["streak"] = previous["streak"]+1 if consecutive else 1
        state["since"] = previous["since"] if consecutive else now
    if lag or state["streak"] >= 2:
        if typical is None or (lag and age is not None and lag["last_end"] and sensor["latest_end"] < lag["last_end"]):
            current[lag["id"]] = lag
        else:
            start = lag["start"] if lag else state["since"]
            key = "delay#" + start
            # A city-wide slowdown alone cannot demonstrate recovery.
            advanced = age is not None and (not lag or not lag["last_end"]
                                             or sensor["latest_end"] > lag["last_end"])
            status = "recovered" if not delayed and advanced and age < MIN_AGE else "active"
            current[key] = dict(id=key, kind="delay", status=status, start=start,
                                last_end=sensor.get("latest_end"), age_minutes=age,
                                peer_age_minutes=typical, peer_sites=n)
    for key, case in old.items():
        if key in current or case["kind"] != "repeat" or case["status"] != "active":
            continue
        # A partial response, lost cadence or missing tail is not a recovery.
        if not sensor.get("quarter_hour") or sensor["latest_end"] < case["last_end"]:
            current[key] = case
        else:
            status = "interrupted" if dt(now)-dt(case["start"]) >= timedelta(days=1) else "revised"
            current[key] = dict(case, status=status)
    for key, case in current.items():
        prior = old.get(key, {})
        if case is prior:
            state["cases"][key] = case
            continue
        case.update(sensor_id=sensor["sensor_id"], location_id=site, station=sensor["name"],
                    first_seen=prior.get("first_seen", now), first_archive=prior.get("first_archive", archive),
                    last_seen=now, archive=archive, polls=prior.get("polls", 0)+1,
                    status_since=prior.get("status_since") if prior.get("status")==case["status"] else now)
        if case.get("peak") and "archive" not in case["peak"]:
            case["peak"]["archive"] = archive
        if case["kind"] == "repeat" or case["status"] == "active":
            state["cases"][key] = case
        changes.append(case)
    return state, changes

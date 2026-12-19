"""Optional same-location evidence for PM2.5 reviews. No imputation."""
import math
import time
from collections import defaultdict
from datetime import timedelta

from blindspot.incidents import MIN_AGE
from scripts.openaq import AccessError, FeedError, stamp, utc

CHANNELS = {1: ("PM10", "µg/m³"), 5: ("NO₂", "µg/m³"),
            100: ("Temperature", "c"), 98: ("Humidity", "%")}
STEP = timedelta(minutes=15)
MAX_SITES = 6


def matches(parameter, key):
    return (parameter.get("id") == key
            and str(parameter.get("units")).replace("μ", "µ") == CHANNELS[key][1])


def normalize(rows, key, now):
    by_end = defaultdict(set)
    for row in rows:
        try:
            period = row["period"]
            end = utc(period["datetimeTo"])
            value = row["value"]
            if (not matches(row["parameter"], key)
                    or not now-timedelta(days=1) < end <= now
                    or end.timestamp() % 900 or end-utc(period["datetimeFrom"]) != STEP
                    or row.get("flagInfo", {}).get("hasFlags")
                    or type(value) not in (int, float) or not math.isfinite(value)
                    or (key != 100 and value < 0) or (key == 98 and value > 100)):
                continue
            by_end[stamp(end)].add(value)
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            continue
    return {t: next(iter(v)) for t, v in by_end.items() if len(v) == 1}


def collect(api, report, now, deadline):
    """Rotate bounded work across candidates after the primary scan succeeds."""
    candidates = sorted({s["location_id"] for s in report["sensors"]
                         if s.get("review_times") or s.get("status") == "no_usable_data"
                         or (s.get("age_minutes") or 0) >= MIN_AGE})
    if not candidates:
        return {}
    offset = int(now.timestamp()//900)*MAX_SITES % len(candidates)
    chosen = (candidates[offset:] + candidates[:offset])[:MAX_SITES]
    evidence = {}
    stopped = False
    for site in chosen:
        channels = evidence[str(site)] = []
        for key, (label, units) in CHANNELS.items():
            item = dict(label=label, units="°C" if key==100 else units, values={})
            channels.append(item)
            ids = {s["id"] for s in api.companions.get(site, []) if matches(s["parameter"], key)}
            if len(ids) != 1:
                item["status"] = "unlisted" if not ids else "ambiguous"
                continue
            item["sensor"] = ids.pop()
            if stopped or time.monotonic() >= deadline:
                item["status"] = "deferred"
                continue
            try:
                rows = api.measurements(item["sensor"], now)
                item["values"] = normalize(rows, key, now)
                item["status"] = "ok" if item["values"] else "no usable data"
            except AccessError:
                stopped = True
                item["status"] = "access limited"
            except (FeedError, ValueError, TypeError, KeyError, AttributeError):
                item["status"] = "fetch error"
    return evidence


def summarize(case, channels, cutoff, archive):
    """Use exact period ends during a repeat or strictly after a delayed reading."""
    if not channels or case["status"] in ("recovered", "revised"):
        return None
    now = utc({"utc": cutoff})
    low = now.replace(minute=now.minute//15*15, second=0, microsecond=0) - 95*STEP
    high = low + 95*STEP
    if case["kind"] == "repeat":
        low = max(low, utc({"utc": case["start"]}))
        high = min(high, utc({"utc": case["last_end"]}))
    elif case.get("last_end"):
        last = utc({"utc": case["last_end"]})
        low = max(low, last.replace(minute=last.minute//15*15, second=0, microsecond=0)+STEP)
    if low > high:
        return None
    times = [stamp(low+i*STEP) for i in range(1+(high-low)//STEP)]
    summaries = []
    for item in channels:
        series = [item["values"].get(t) for t in times]
        valid = [v for v in series if v is not None]
        summary = {k:v for k,v in item.items() if k!="values"}
        if not valid and summary["status"] == "ok":
            summary["status"] = "no overlap"
        summary.update(count=len(valid), distinct=len(set(valid)), series=series,
                       minimum=min(valid, default=None), maximum=max(valid, default=None))
        summaries.append(summary)
    return dict(cutoff=cutoff, archive=archive, times=times, channels=summaries)

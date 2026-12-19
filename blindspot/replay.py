"""Causal snapshots for a historical quarter-hour replay."""
from datetime import datetime, timedelta
from math import isfinite

THRESHOLD = 12
CHANNELS = ("pm10", "no2", "temperature", "humidity")


def snapshots(site, rows):
    previous = last_pm = incident = start = None
    count = 0
    distinct = [set() for _ in CHANNELS]
    for label, pm, *values, median, peers in rows:
        now = datetime.fromisoformat(label)
        if previous and now <= previous:
            raise ValueError("Replay requires strictly increasing labels")
        gap = previous and now - previous != timedelta(minutes=15)
        if pm is not None and (not isfinite(pm) or pm < 0):
            pm = None
        event = None
        event_id = incident
        if gap or pm is None or pm != last_pm:
            if incident:
                event = "interrupted" if gap or pm is None else "changed"
            incident = None
            count = 0
            start = label if pm is not None else None
            for seen in distinct:
                seen.clear()
        if pm is not None:
            count += 1
            for seen, value in zip(distinct, values, strict=True):
                if value is not None and isfinite(value):
                    seen.add(value)
            if count == THRESHOLD:
                event = "opened"
                event_id = incident = f"{site}-{datetime.fromisoformat(start):%Y%m%d-%H%M}"
            elif count % 24 == 0:
                event = "continued"
        previous, last_pm = now, pm
        yield dict(time=label, pm=pm, other_median=median, other_sites=peers,
                   run_start=start, count=count, incident=event_id, event=event,
                   **{k+"_distinct": len(s) for k, s in zip(CHANNELS, distinct)})

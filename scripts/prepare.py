"""Prepare a deterministic, complete Delhi station-hour panel from the pinned archive."""
import io
import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from scripts.fetch import OUT, SHA, URL, verify

IST = ZoneInfo("Asia/Kolkata")
UTC = timezone.utc
START = datetime(2025, 11, 1, tzinfo=IST).astimezone(UTC)
STOP = datetime(2026, 1, 1, tzinfo=IST).astimezone(UTC)
Q = timedelta(minutes=15)
H = 4 * Q
DEST = Path("data/processed")
FIELDS = ("hour_utc", "station", "pm25", "pm25_min3", "valid", "null", "absent",
          "invalid", "conflict", "state", "within_span", "repeat_review")


def stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def classify(values):
    # Null plus a reading is a conflict, as are unequal duplicate readings.
    distinct = {str(v) if v is not None and not math.isfinite(v) else v for v in values}
    if len(distinct) != 1:
        return "conflict", None
    value = values[0]
    if value is None:
        return "null", None
    if not math.isfinite(value) or value < 0:
        return "invalid", None
    return "valid", value


def normalize(rows):
    slots = defaultdict(list)
    names = defaultdict(set)
    for site, name, ts, pm in rows:
        if not site or not name or ts.tzinfo is None or ts.timestamp() % 900:
            raise ValueError(f"Missing identity or off-grid timestamp: {site}, {ts}")
        if not START <= ts < STOP:
            raise ValueError("Out of range")
        names[site].add(name)
        slots[site, ts].append(pm)
    if not slots:
        raise ValueError("No Delhi rows in window")
    readings = defaultdict(dict)
    stats = Counter(dict.fromkeys(("valid", "null", "invalid", "conflict", "conflict_rows", "duplicate_extras"), 0))
    for (site, ts), values in slots.items():
        kind, value = classify(values)
        stats[kind] += 1
        stats["conflict_rows" if kind == "conflict" else "duplicate_extras"] += (
            len(values) if kind == "conflict" else len(values) - 1)
        readings[site][ts] = kind, value
    return readings, names, stats


def repeats(series):
    flagged = set()
    ordered = sorted(series)
    for value, group in groupby(enumerate(ordered),
                                lambda item: (series[item[1]][1], item[1] - item[0] * Q)):
        times = [t for _, t in group]
        if value[0] is not None and len(times) >= 12:
            flagged.update(times)
    return flagged


def hour(site, t, series, span, flagged):
    times = [t + i * Q for i in range(4)]
    slots = [series.get(ts, ("absent", None)) for ts in times]
    counts = Counter(k for k, _ in slots)
    values = [v for k, v in slots if k == "valid"]
    n = len(values)
    mean = round(math.fsum(values) / n, 6) if n >= 3 else None
    if n == 4:
        state = "observed"
    elif n:
        state = "partial"
    elif counts["absent"] == 4:
        state = "absent"
    elif counts["invalid"] or counts["conflict"]:
        state = "invalid"
    else:
        state = "missing"
    return (stamp(t), site, mean if n == 4 else None, mean, n, counts["null"],
            counts["absent"], counts["invalid"], counts["conflict"], state,
            int(span[0] <= t and times[-1] <= span[1]), int(any(x in flagged for x in times)))


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def build(rows, dest):
    readings, names, stats = normalize(rows)
    sites = sorted(readings)
    spans = {s: (min(readings[s]), max(readings[s])) for s in sites}
    flags = {s: repeats(readings[s]) for s in sites}
    by_name = defaultdict(set)
    for s in sites:
        for name in names[s]:
            by_name[name].add(s)
    dest.mkdir(parents=True, exist_ok=True)
    write_csv(dest / "stations.csv", ["station", "name", "first_utc", "last_utc",
              "multiple_names", "shared_name", "repeat_quarters"],
              [(s, name, *map(stamp, spans[s]), int(len(names[s]) > 1),
                int(len(by_name[name]) > 1), len(flags[s]))
               for s in sites for name in sorted(names[s])])
    panel, coverage, runs = [], [], []
    open_runs = {}
    totals = Counter()
    hours = (STOP - START) // H
    for i in range(hours):
        t = START + i * H
        counts = Counter()
        for s in sites:
            row = hour(s, t, readings[s], spans[s], flags[s])
            panel.append(row)
            state, inside, review = row[-3:]
            counts[state] += 1
            counts["min3"] += int(row[3] is not None)
            counts["within_span"] += inside
            counts["observed_in_span"] += inside * (state == "observed")
            counts["repeat_review"] += review
            if state == "observed":
                if s in open_runs:
                    start = open_runs.pop(s)
                    runs.append((s, stamp(start), stamp(t), (t - start) // H))
            else:
                open_runs.setdefault(s, t)
        totals.update(counts)
        coverage.append((stamp(t), counts))
    for s, start in open_runs.items():
        runs.append((s, stamp(start), stamp(STOP), (STOP - start) // H))
    columns = ["observed", "partial", "missing", "absent", "invalid", "min3",
               "within_span", "observed_in_span", "repeat_review"]
    write_csv(dest / "coverage.csv", ["hour_utc", *columns],
              [(t, *(counts[c] for c in columns)) for t, counts in coverage])
    write_csv(dest / "runs.csv", ["station", "start_utc", "end_exclusive_utc", "hours"],
              sorted(runs))
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(panel)
    raw = buf.getvalue().encode()
    (dest / "panel.csv.gz").write_bytes(gzip.compress(raw, mtime=0))
    expected = hours * len(sites)
    stats["absent"] = expected * 4 - sum(map(len, readings.values()))
    if (len({r[:2] for r in panel}) != expected or
            sum(r[-1] for r in runs) + totals["observed"] != expected or
            sum(sum(r[4:9]) for r in panel) != 4 * expected or
            len(rows) != stats["valid"] + stats["null"] + stats["invalid"]
            + stats["duplicate_extras"] + stats["conflict_rows"]):
        raise ValueError("Panel reconciliation failed")
    return dict(stations=len(sites), hours=hours, station_hours=expected,
                source_rows=len(rows), quarter_counts=dict(stats),
                hourly_counts={c: totals[c] for c in columns}, missing_runs=len(runs),
                multi_name_ids=sum(len(v) > 1 for v in names.values()),
                shared_names=sum(len(v) > 1 for v in by_name.values()),
                panel_csv_sha256=hashlib.sha256(raw).hexdigest())


def main():
    verify(OUT)
    with duckdb.connect() as db:
        db.execute("SET TimeZone='UTC'")
        db.read_parquet(str(OUT)).create_view("source")
        rows = db.execute(Path("sql/panel.sql").read_text(), [START, STOP]).fetchall()
    report = build(rows, DEST)
    report.update(source=URL, source_sha256=SHA, retrieved_date_ist=datetime.fromtimestamp(OUT.stat().st_mtime, IST).date().isoformat(),
                  timezone="Asia/Kolkata", start_utc=stamp(START), end_exclusive_utc=stamp(STOP),
                  units="µg/m³", pollutant="PM2.5", interval="left-closed local hour by label",
                  filter="Delhi city and state", policy="strict-4-v1", duckdb=duckdb.__version__)
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    Path("data/manifest.json").write_text(text)
    print(text)


if __name__ == "__main__":
    main()

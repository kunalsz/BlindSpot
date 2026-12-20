"""Deterministic, poll-specific incident briefings. Never fill a missing observation."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import json
from math import asin, cos, log1p, radians, sin, sqrt
from pathlib import Path
from statistics import median

IST = timezone(timedelta(hours=5, minutes=30))


def parse(label):
    return datetime.fromisoformat(label.replace("Z", "+00:00"))


def local(label):
    return parse(label).astimezone(IST).strftime("%d %b %H:%M IST")


@lru_cache(maxsize=1)
def baseline():
    return json.loads((Path(__file__).resolve().parent.parent / "delhi-peers.json").read_text())


def normalized(label):
    # Keep operator and station qualifiers. Discard only spacing and the city alias.
    parts = [part.strip().casefold() for part in label.split(",")]
    return ",".join(parts).replace(",new delhi - ", ",delhi - ")


def crosswalk(sites, labels):
    live, historic = defaultdict(list), defaultdict(list)
    for key, record in sites.items():
        live[normalized(record["name"])].append(key)
    for key, name in labels.items():
        historic[normalized(name)].append(key)
    return {ids[0]: historic[name][0] for name, ids in live.items()
            if len(ids) == len(historic[name]) == 1}


def distance(a, b):
    if not a or not b:
        return None
    try:
        lat, lon, y, x = (radians(p[k]) for p in (a, b) for k in ("latitude", "longitude"))
    except (KeyError, TypeError, ValueError):
        return None
    h = sin((lat-y)/2)**2 + cos(lat)*cos(y)*sin((lon-x)/2)**2
    return 12742*asin(sqrt(min(1, h)))


def relevant_pair(case, pairs):
    """Use only the first lost hour, or the last full hour inside a repeat."""
    if not case.get("last_end"):
        return None
    last = parse(case["last_end"])
    for pair in sorted(pairs, key=lambda p:p["end"], reverse=True):
        if not pair["supported"]:
            continue
        end = parse(pair["end"])
        if case["kind"] == "repeat":
            if parse(case["start"]) + timedelta(minutes=45) <= end <= last:
                return pair
        elif parse(pair["start"]) <= last < end:
            return pair
    return None


def compare(case, pair, sites, ids, edges):
    site = case["location_id"]
    rows = {r["site"]: r for r in pair["rows"]}
    target = rows.get(site)
    delay = case["kind"] == "delay"
    if not target or (delay and target["kind"] != "exit"):
        return None
    if not delay and target["after"] != case["pm25"]:
        return None
    side = "before" if delay else "after"
    pm = target[side]
    neighbors, peers = [], []
    for other, r in rows.items():
        if other == site or other not in sites:
            continue
        point = dict(location=other, name=sites[other]["name"], pm25=r[side])
        km = distance(sites[site].get("coordinates"), sites[other].get("coordinates"))
        if km is not None and r["after"] is not None:
            neighbors.append(dict(point, km=km, pm25=r["after"]))
        edge = edges.get((ids.get(site), ids.get(other)))
        if edge and r[side] is not None:
            residual = abs(log1p(pm)-log1p(r[side])-edge["center"])
            peers.append(dict(point, **edge, residual=residual, unusual=residual>edge["cutoff"]))
    peers.sort(key=lambda p:-p["rho"])
    neighbors = sorted(neighbors, key=lambda p:p["km"])[:3]
    result = dict(start=pair["start"], end=pair["end"], historical_site=ids.get(site),
                  peers=peers, nearby=neighbors, target_pm25=pm,
                  peer_hour=pair["start"] if delay else pair["end"],
                  counts=pair["counts"], observed=pair["observed"], matched=pair["matched"])
    if delay:
        result.update(effect=target["delta"], method="exit contribution", turnover=pair["turnover"])
    else:
        mean = pair["means"][1]
        without = (mean*pair["counts"][1]-pm)/(pair["counts"][1]-1)
        result.update(effect=without-mean, method="exclusion sensitivity", mean=mean, without=without)
    return result


def brief(case, snapshot, sites, ids, edges, source_hash):
    delay = case["kind"] == "delay"
    status = case["status"]
    sensor = next((s for s in snapshot["sensors"] if s["sensor"]==case["sensor_id"]), None)
    current = (sensor and sensor["assessed"] and sensor["status"] in ("ok","no_usable_data")
               and case["last_seen"] == snapshot["cutoff"] and snapshot["poll_age"] < 30)
    notes = []
    if delay:
        age = case.get("age_minutes")
        notes.append((f"PM2.5 was {age:g} minutes old" if age is not None else "No usable PM2.5 reading")
                     + f" at assessment. Other locations had a median age of {case['peer_age_minutes']:g} minutes.")
        action = "Check the PM2.5 publication timestamps and compare the next poll for late arrivals."
    else:
        notes.append(f"PM2.5 repeated at {case['pm25']:g} µg/m³ for {case['count']} quarter-hours. "
                     f"The review threshold was reached at {local(case['threshold_end'])}.")
        action = "Compare the original PM2.5 records with the station log and check for repeated publication."
    action = {
        "recovered": "Confirm the backfilled intervals before closing the review.",
        "interrupted": "Check the first gap after the repeat and verify continuity in the source log.",
        "changed": "Confirm the change persisted and inspect the earlier repeated records.",
        "revised": "Compare the original and corrected polls before acting on this signal.",
    }.get(status, action)
    e = case.get("companions")
    if e and e["cutoff"] == case["last_seen"] and status not in ("recovered","revised"):
        labels = [c["label"] for c in e["channels"] if c["count"] and (delay or c["distinct"]>1)]
        if labels:
            names = [label.lower() if label in ("Temperature", "Humidity") else label for label in labels]
            text = names[0] if len(names) == 1 else ", ".join(names[:-1])+" and "+names[-1]
            notes.append(text[0].upper()+text[1:]+(" reported after the last PM2.5 reading." if delay and case.get("last_end")
                         else " reported during the gap." if delay else " varied during the repeat."))
        else:
            notes.append("The companion readings do not establish independent variation.")
    else:
        notes.append("No matching companion assessment is available for this update.")
    comparison = None
    if not current:
        action = "Check the latest poll and station availability before relying on this earlier assessment."
    elif status not in ("recovered","revised") and case["location_id"] in sites:
        pair = relevant_pair(case, snapshot["impact"]["pairs"])
        if pair:
            comparison = compare(case, pair, sites, ids, edges)
    if comparison:
        t = local(comparison["end"])
        shift = comparison["effect"]
        if delay:
            notes.append(f"At {t}, the location’s departure contributed {shift:+.2f} µg/m³ "
                         "to the change in the reporting sample.")
        else:
            notes.append(f"Excluding this location would change the {t} sample mean by {shift:+.2f} µg/m³.")
        nearby, peers = comparison["nearby"], comparison["peers"]
        if nearby:
            value = median(p["pm25"] for p in nearby)
            notes.append(f"Nearby median at {t} was {value:.2f} µg/m³ across {len(nearby)} reporting locations.")
        if peers:
            n = sum(p["unusual"] for p in peers)
            notes.append(f"At {local(comparison['peer_hour'])}, {n} of {len(peers)} historical peer differences "
                         "exceeded their February–March 2025 thresholds.")
        else:
            notes.append("No unambiguous historical peer comparison was available.")
    else:
        notes.append("No supported incident-specific impact estimate is available for this update.")
    return dict(assessment="current" if current else "earlier", findings=notes, action=action,
                comparison=comparison, baseline_sha256=source_hash, cutoff=snapshot["cutoff"],
                limitation="This is a data-quality review. It cannot establish equipment failure or actual exposure.")


def investigate(snapshot, rows, history):
    sites = {s["location_id"]: s for s in rows}
    ids = crosswalk(sites, history["labels"])
    edges = {}
    for edge in history["edges"]:
        a, b = edge["s1"], edge["s2"]
        edges[a,b] = edge
        edges[b,a] = dict(edge, center=-edge["center"])
    for case in snapshot["incidents"]:
        case["brief"] = brief(case, snapshot, sites, ids, edges, history["sha256"])

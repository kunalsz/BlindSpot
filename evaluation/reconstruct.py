"""Run the frozen Phase 6 protocol. No prediction enters the observed panel."""
import csv
import gzip
import hashlib
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta
from math import sqrt
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo

from evaluation.baselines import METHODS, bucket, calibrate, fit, interval, predict
from evaluation.masks import BLOCKS, SCENARIOS, SEEDS, masks

LOCAL = Path("data/processed/reconstruction")
REPORT = Path("reports/reconstruction.json")
CHANGE = ("available", "matched", *METHODS)
REASONS = {"last":"no visible observation in six hours","median":"no visible site",
           "weighted":"fewer than two visible fitted neighbours"}
SPLITS = {"validation":(720,888), "calibration":(888,1056), "test":(1056,1464)}


def panel():
    raw = gzip.decompress(Path("data/processed/panel.csv.gz").read_bytes())
    manifest = json.loads(Path("data/manifest.json").read_text())
    if hashlib.sha256(raw).hexdigest()!=manifest["panel_csv_sha256"]:
        raise ValueError("Panel hash mismatch")
    data = defaultdict(dict)
    zone = ZoneInfo("Asia/Kolkata")
    for row in csv.DictReader(io.StringIO(raw.decode())):
        t = datetime.fromisoformat(row["hour_utc"].replace("Z","+00:00")).astimezone(zone)
        values = data[t]
        if row["pm25"]:
            values[row["station"]] = float(row["pm25"])
    times = [datetime(2025,11,1,tzinfo=zone)+timedelta(hours=i) for i in range(1464)]
    if set(data)!=set(times):
        raise ValueError("Expected dense November–December calendar")
    return manifest, [t.isoformat() for t in times], [data[t] for t in times]


def direction(value):
    return int(value>5)-int(value< -5)


def change(a,b,sites):
    return fmean(b[s]-a[s] for s in sites)


def aggregate(first,second,groups,info):
    a,v0,p0 = first
    b,v1,p1 = second
    for idx,sites in enumerate(groups):
        if not all(s in a and s in b for s in sites):
            continue
        left = [s for s in sites if s in v0]
        right = [s for s in sites if s in v1]
        if len(left)==len(right)==len(sites):
            continue
        both = sorted(set(left)&set(right))
        matched = len(both)>=5 and len(both)>=len(set(left+right))/2
        event = dict(info,group=idx,truth=change(a,b,sites),
                     available=fmean(v1[s] for s in right)-fmean(v0[s] for s in left)
                     if left and right else None,
                     matched=change(v0,v1,both) if matched else None)
        for m in METHODS:
            event[m] = (change(p0[m],p1[m],sites)
                        if all(s in p0[m] and s in p1[m] for s in sites) else None)
        yield event


def replay(rows,times,warm,graph,groups,scenario,seed):
    hidden = masks(rows,graph,scenario,seed)
    last = {s:(t,v) for t,row in enumerate(warm,-len(warm)) for s,v in row.items()}
    points,changes = [],[]
    previous = None
    for t,(actual,mask) in enumerate(zip(rows,hidden)):
        visible = {s:x for s,x in actual.items() if s not in mask}
        filled = {m:dict(visible) for m in METHODS}
        info = dict(time=times[t],scenario=scenario,seed=seed)
        for site in sorted(mask):
            estimates,age,n = predict(visible,last,t,site,graph)
            points.append(dict(info,site=site,truth=actual[site],age=age,peers=n,
                               bin=bucket(age,n),**estimates))
            for m,value in estimates.items():
                if value is not None:
                    filled[m][site] = value
        current = actual,visible,filled
        if previous is not None:
            changes.extend(aggregate(previous,current,groups,info))
        previous = current
        last.update({s:(t,v) for s,v in visible.items()})
    return points,changes


def experiment(rows,times,graph,groups,split):
    start,end = SPLITS[split]
    points,changes = [],[]
    for scenario in SCENARIOS:
        for seed in SEEDS:
            p,c = replay(rows[start:end],times[start:end],rows[start-6:start],
                         graph,groups,scenario,seed)
            points.extend(p)
            changes.extend(c)
    return points,changes


def metrics(events,method,aggregate=False):
    answered = [e for e in events if e[method] is not None]
    n = len(answered)
    result = dict(total=len(events),answered=n,abstained=len(events)-n,
                  fraction=n/len(events) if events else None)
    if not n:
        return result
    errors = [e[method]-e["truth"] for e in answered]
    result.update(mae=fmean(map(abs,errors)),rmse=sqrt(fmean(x*x for x in errors)),
                  bias=fmean(errors))
    if aggregate:
        diffs = [abs(direction(e[method])-direction(e["truth"])) for e in answered]
        result.update(direction_error=sum(d>0 for d in diffs)/n,opposite=diffs.count(2)/n)
    else:
        bands = [(e["bands"][method],e["truth"]) for e in answered
                 if e.get("bands",{}).get(method)]
        if bands:
            result.update(intervals=len(bands),coverage=fmean(l<=y<=u for (l,u,_),y in bands),
                          width=fmean(u-l for (l,u,_),y in bands),
                          pooled=sum(k=="pooled" for (_,_,k),_ in bands))
    return result


def scores(events,methods):
    common = [e for e in events if all(e[m] is not None for m in methods)]
    return {scope:{m:metrics(group,m,methods==CHANGE) for m in methods}
            for scope,group in [("all",events),("common",common)]}


def summarize(points,changes):
    return {s:dict(points=scores([p for p in points if p["scenario"]==s],METHODS),
                   changes=scores([c for c in changes if c["scenario"]==s],CHANGE))
            for s in SCENARIOS}


def gate(events,methods,key):
    blocks = [e for e in events if e["scenario"] in BLOCKS]
    rates = {m:sum(e[m] is not None for e in blocks)/len(blocks) if blocks else 0
             for m in methods}
    eligible = [m for m in methods if m!="weighted" and rates[m]>=0.95]
    paired = [e for e in blocks if all(e[m] is not None for m in [*eligible,"weighted"])]
    values = {m:metrics(paired,m,methods==CHANGE)[key] for m in [*eligible,"weighted"]} if paired else {}
    passed = bool(values and eligible and rates["weighted"]>=0.95 and
                  values["weighted"]<min(values[m] for m in eligible))
    return dict(answer_rates=rates,eligible=eligible,shared=len(paired),scores=values,passed=passed)


def store(name,items):
    path = LOCAL/(name+".jsonl.gz")
    with path.open("wb") as f, gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as stream:
        for item in items:
            stream.write((json.dumps(item,allow_nan=False,separators=(",",":"))+"\n").encode())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest,times,rows = panel()
    graph = fit(rows[:720])
    groups = [list(graph)[i::5] for i in range(5)]
    rows = [{s:r[s] for s in graph if s in r} for r in rows]
    LOCAL.mkdir(parents=True,exist_ok=True)
    hashes = {}
    def run(split):
        pts,chg = experiment(rows,times,graph,groups,split)
        hashes[split+"_masks"] = store(split+"_masks",
            ([e[k] for k in ("scenario","seed","time","site")] for e in pts))
        return pts,chg

    val,agg = run("validation")
    checks = dict(block_mae=gate(val,METHODS,"mae"),
                  direction_error=gate(agg,CHANGE,"direction_error"))
    checks["passed"] = all(c["passed"] for c in checks.values())
    calibration,_ = run("calibration")
    radii = calibrate(calibration)
    print("Frozen validation:",checks,flush=True)
    test,changes = run("test")
    for e in test:
        e["bands"] = {m:interval(radii,m,e) for m in METHODS}
        e["abstention"] = {m:REASONS[m] for m in METHODS if e[m] is None}
    hashes["predictions"] = store("predictions",test)
    hashes["changes"] = store("changes",changes)
    hashes["neighbours"] = store("neighbours",graph.items())
    seeds = {str(seed):summarize([e for e in test if e["seed"]==seed],
                                 [e for e in changes if e["seed"]==seed]) for seed in SEEDS}
    report = dict(source=manifest["source_sha256"],panel=manifest["panel_csv_sha256"],
                  units="PM2.5 µg/m³",splits={k:[times[a],times[b-1]] for k,(a,b) in SPLITS.items()},
                  groups=groups,gate=checks,calibration=radii,validation=summarize(val,agg),
                  test=summarize(test,changes),by_seed=seeds,hashes=hashes,
                  test_targets=len(test),distinct_test_targets=len({(e["time"],e["site"]) for e in test}),
                  reasons=REASONS)
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()

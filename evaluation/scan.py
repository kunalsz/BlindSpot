"""Historical scan. All naive timestamps are local Asia/Kolkata labels."""
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median, quantiles

import duckdb

from blindspot.audit import audit
from evaluation.replay import render
from evaluation.validation import conditional, graph_checks, inject
from scripts.fetch import OUT, SHA, verify

ROOT = Path("reports")
HOUR = timedelta(hours=1)


def rate(n, d):
    return n / d if d else None


def scan(hours, lag):
    """Use a dense calendar, including hours in which nobody reported."""
    supported = []
    empty_pairs = 0
    for t in sorted(hours):
        u = t + HOUR*lag
        if u not in hours:
            continue
        a, b = hours[t], hours[u]
        if not a or not b:
            empty_pairs += 1
        result = audit(a,b,detail=False)
        if result["matched"] is None or result["status"] == "limited overlap":
            continue
        result.update(start=t, end=u, changed=a.keys()!=b.keys())
        supported.append(result)
    changed = sum(r["changed"] for r in supported)
    flips = sum(r["reversal"] for r in supported)
    abs_t = [abs(r["turnover"]) for r in supported]
    possible = max(0,len(hours)-lag)
    return dict(possible=possible, empty_hours=sum(not x for x in hours.values()),
                pairs_with_empty=empty_pairs, unsupported=possible-len(supported),
                supported=len(supported), with_turnover=changed, reversals=flips,
                reversal_rate=rate(flips,len(supported)), among_turnover=rate(flips,changed),
                median_abs=median(abs_t) if abs_t else None,
                p95_abs=quantiles(abs_t,n=100,method="inclusive")[94]
                if len(abs_t)>1 else next(iter(abs_t),None)), supported


def verify_pair(db, t, u, r):
    # Independent recomputation from source quarters, bypassing hourly and audit().
    values = db.execute("""
        WITH q AS (
          SELECT site,date_trunc('hour',t) h,avg(pm) v
          FROM raw SEMI JOIN cohort USING(site)
          WHERE city='Delhi' AND date_trunc('hour',t) IN (?,?)
          GROUP BY site,date_trunc('hour',t) HAVING count(DISTINCT t)=4 AND count(pm)=4
        ), a AS (SELECT * FROM q WHERE h=?), b AS (SELECT * FROM q WHERE h=?)
        SELECT (SELECT avg(v) FROM a),(SELECT avg(v) FROM b),avg(a.v),avg(b.v)
        FROM a INNER JOIN b USING(site)
    """,[t,u,t,u]).fetchone()
    if not all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(values,r["means"])):
        raise ValueError(f"Independent SQL mismatch at {t}")
    return values


def cases(db, hours, supported):
    ranked = sorted(supported,key=lambda r:-abs(r["turnover"]))
    lead = next((r for r in supported if r["reversal"]),ranked[0])
    control = next((r for r in supported if not r["changed"]),None)

    def describe(row):
        if row is None:
            return None
        t,u = row["start"],row["end"]
        a,b = hours[t],hours[u]
        r = audit(a,b)
        changes = [b[s]-a[s] for s in sorted(a.keys() & b.keys())]
        omitted = [(sum(changes)-x)/(len(changes)-1) for x in changes]
        return dict(start=t,end=u,sql_means=verify_pair(db,t,u,r),audit=r,
                    omit_one_matched_range=[min(omitted),max(omitted)],
                    sign_sensitive=min(omitted)<0<max(omitted))

    return dict(selection="earliest reversal" if lead["reversal"] else "largest turnover",
                lead=describe(lead), earliest_unchanged_roster=describe(control),
                largest_turnover=[describe(r) for r in ranked[:3]])


def dropout(hours):
    # Delhi has no strict hour with all 39 sites. Use the largest complete subpanel.
    t = max(sorted(hours)[:-1],key=lambda h:len(hours[h].keys() & hours[h+HOUR].keys()))
    u = t+HOUR
    roster = sorted(hours[t].keys() & hours[u].keys())
    a,b = [{s:hours[h][s] for s in roster} for h in (t,u)]
    hidden = sorted(a,key=lambda s:(-a[s],s))[:max(1,len(a)//5)]
    return dict(synthetic_dropout=True,start=t,end=u,hidden=hidden,
                original=audit(a,b), masked=audit(a,{s:x for s,x in b.items() if s not in hidden}))


def run(db):
    db.execute(Path("sql/reliability.sql").read_text())
    report = dict(sha256=SHA, timezone="Asia/Kolkata", units="µg/m³", scans=[],
                  missingness=conditional(db), graph=graph_checks(db), detector=inject(db))
    examples = dict(sha256=SHA,timezone="Asia/Kolkata",units="µg/m³",city="Delhi",
                    season="winter",policy="strict")
    for city, in db.execute("SELECT DISTINCT city FROM cohort ORDER BY city").fetchall():
        for season,month in [("summer",4),("winter",11)]:
            rows = db.execute("""SELECT site,h,strict_pm,relaxed_pm FROM hourly
                WHERE city=? AND season=? ORDER BY h,site""",[city,season]).fetchall()
            for policy,index in [("strict",2),("min3",3)]:
                hours = {datetime(2025,month,1)+i*HOUR:{} for i in range(1464)}
                for row in rows:
                    if row[index] is not None:
                        hours[row[1]][row[0]]=row[index]
                for lag in [1,24]:
                    metrics, pairs = scan(hours,lag)
                    report["scans"].append(dict(city=city,season=season,policy=policy,
                                                lag_hours=lag,**metrics))
                    if (city,month,index)==("Delhi",11,2):
                        examples[str(lag)] = cases(db,hours,pairs)
                        if lag==1:
                            examples["simulation"]=dropout(hours)
    ROOT.mkdir(exist_ok=True)
    (ROOT/"replay.html").write_text(render(examples["simulation"]))
    for name, data in [("scan",report),("examples",examples)]:
        (ROOT/f"{name}.json").write_text(json.dumps(data,default=str,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    verify(OUT)
    with duckdb.connect() as db:
        db.execute("SET threads=1")
        db.read_parquet(str(OUT)).create_view("source")
        run(db)

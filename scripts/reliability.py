"""Rebuild historical evidence locally. All exported timestamps are IST labels."""
import json
import random
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from statistics import fmean, median, quantiles

import duckdb

from blindspot.audit import audit
from scripts.fetch import OUT, SHA, verify

DEST = Path("data/processed/reliability")


def records(db, sql):
    cursor = db.execute(sql)
    fields = [c[0] for c in cursor.description]
    return [dict(zip(fields, row)) for row in cursor.fetchall()]


def export(name, data):
    (DEST / name).write_text(json.dumps(data, default=str, allow_nan=False, indent=2) + "\n")


def bootstrap(days, width, draws=3000):
    """Circular calendar blocks. Keep sites together and condition on the fitted split."""
    rng = random.Random(2025)
    n = len(days)
    estimates = []
    for _ in range(draws):
        selected = []
        while len(selected) < n:
            start = rng.randrange(n)
            selected.extend(days[(start+j) % n] for j in range(width))
        low, nl, high, nh = map(sum, zip(*selected[:n]))
        if nl and nh:
            estimates.append(100*(high/nh-low/nl))
    if len(estimates) < 2:
        return None
    q = quantiles(estimates, n=1000, method="inclusive")
    return dict(interval_pp=[q[24], q[974]], usable_draws=len(estimates))


def missingness(db):
    rates = records(db, """
      SELECT city,season,threshold,peer_pm>=threshold AS high,count(*) AS hours,
             avg(4-populated)/4 fraction_missing,avg((populated<4)::INT) incomplete,
             avg((populated=0)::INT) empty_hours
      FROM exposure WHERE peer_n>=3 GROUP BY ALL ORDER BY city,season,high
    """)
    days = db.execute("""
      SELECT sum(if(peer_pm<threshold,4-populated,0)),4*countif(peer_pm<threshold),
             sum(if(peer_pm>=threshold,4-populated,0)),4*countif(peer_pm>=threshold)
      FROM exposure WHERE city='Delhi' AND season='winter' AND peer_n>=3
      GROUP BY h::DATE ORDER BY h::DATE
    """).fetchall()
    return dict(strata=rates, delhi_winter_blocks={w: bootstrap(days,w) for w in (3,7)})


def compare(panels):
    results = {}
    flips = []
    for policy, index in (("strict", 0), ("min3", 1)):
        hours = sorted(panels)
        rows = []
        signs = set()
        for t,u in zip(hours, hours[1:]):
            if u-t != timedelta(hours=1):
                continue
            result = audit(panels[t][index], panels[u][index], detail=False)
            if result["matched"] is None or result["status"] == "limited overlap":
                continue
            if result["reversal"]:
                signs.add((str(u), result["observed"] > 0))
            rows.append(result)
        relative = [abs(r["turnover"])/r["means"][0] for r in rows if r["means"][0]>0]
        results[policy] = dict(comparable=len(rows), reversals=len(signs),
                               distortion_ge10=sum(abs(r["turnover"])>=10 for r in rows),
                               mean_relative_turnover=fmean(relative) if relative else None)
        flips.append(signs)
    results["both_end_ist_and_rising"] = sorted(flips[0] & flips[1])
    return results


def episodes(db, panels):
    flags = defaultdict(list)
    for city, t, a, b, rho, residual, cutoff in db.execute("""
        SELECT city,h,s1,s2,rho,residual,cutoff FROM unusual ORDER BY h,s1,s2
    """).fetchall():
        for site, peer in ((a,b),(b,a)):
            flags[city,t,site].append(dict(peer=peer,rho=rho,residual=residual,cutoff=cutoff))
    runs = records(db, "SELECT * FROM episodes ORDER BY n_quarters DESC,site,first_label")
    for run in runs:
        city, site = run["city"], run["site"]
        first, last = run["first_label"], run["last_label"]
        time = first.replace(minute=0)
        timeline = []
        while time <= last:
            if time >= first and time+timedelta(minutes=45) <= last:
                values = panels[city,run["season"]][time][0]
                peers = [v for s,v in values.items() if s != site]
                if peers:
                    full, excluded = fmean(values.values()), fmean(peers)
                    timeline.append(dict(hour=time, peer_count=len(peers), peer_median=median(peers),
                                         observed_mean=full, excluded_mean=excluded,
                                         exclusion_delta=excluded-full,
                                         unusual_edges=flags.get((city,time,site), [])))
            time += timedelta(hours=1)
        run["full_hours"] = timeline
        run["hours_with_divergence"] = sum(bool(r["unusual_edges"]) for r in timeline)
        run["varying_channels"] = [key for key in ("pm10","no2","temperature","humidity")
                                   if run[key+"_values"] > 1]
        run["review"] = "multiple signals" if (run["varying_channels"] and
                                                run["hours_with_divergence"]) else "repeat"
    return runs


def generate(db):
    db.execute(Path("sql/reliability.sql").read_text())
    db.execute(Path("sql/episodes.sql").read_text())
    panels = defaultdict(lambda: defaultdict(lambda: ({}, {})))
    for city, season, h, site, strict, relaxed in db.execute("""
        SELECT city,season,h,site,strict_pm,relaxed_pm FROM hourly
        WHERE season<>'baseline' ORDER BY city,season,h,site
    """).fetchall():
        pair = panels[city,season][h]
        for panel, value in zip(pair, (strict, relaxed)):
            if value is not None:
                panel[site] = value
    runs = episodes(db, panels)
    export("episodes.json", runs)
    db.execute(f"""
        COPY (SELECT r.city,r.site,e.first_label,r.t,r.pm,r.pm10,r.no2,r.temperature,r.humidity
              FROM readings r JOIN episodes e
              ON r.site=e.site AND r.t BETWEEN e.first_label AND e.last_label
              ORDER BY r.city,r.site,r.t)
        TO '{DEST}/channels.csv' (HEADER)
    """)
    for table in ("cohort", "edges", "unusual"):
        db.execute(f"COPY (SELECT * FROM {table} ORDER BY ALL) TO '{DEST}/{table}.csv' (HEADER)")
    report = dict(source_sha256=SHA, timezone="Asia/Kolkata", units="µg/m³",
                  raw_rows=db.execute("SELECT count(*) FROM raw").fetchone()[0],
                  cohort_rows=db.execute("SELECT count(*) FROM readings").fetchone()[0],
                  missingness=missingness(db), comparisons=[])
    for row in records(db, """
        SELECT city,season,count(DISTINCT site) stations,count(*) station_hours,
               countif(populated<4) incomplete,countif(populated=0) empty_hours,
               countif(peer_n<3) insufficient_peers
        FROM exposure GROUP BY ALL ORDER BY city,season
    """):
        key = row["city"], row["season"]
        local = [r for r in runs if (r["city"],r["season"]) == key]
        row.update(compare(panels[key]), episodes=len(local),
                   longest_quarters=max((r["n_quarters"] for r in local), default=0))
        report["comparisons"].append(row)
    report["graph"] = records(db, """
        SELECT city,season,count(DISTINCT (s1,s2)) evaluated_edges,count(*) pair_hours,
               countif(residual>cutoff) exceedances
        FROM scores GROUP BY ALL ORDER BY city,season
    """)
    export("summary.json", report)
    return report


if __name__ == "__main__":
    verify(OUT)
    DEST.mkdir(exist_ok=True, parents=True)
    with duckdb.connect() as db:
        db.execute("SET threads=1")
        db.read_parquet(str(OUT)).create_view("source")
        report = generate(db)
    print(report["raw_rows"], "source rows. Evidence saved to", DEST)

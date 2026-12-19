"""Falsification checks on the pinned historical release and blinded synthetic inputs."""
from collections import Counter
from datetime import timedelta
from pathlib import Path
from random import Random

import duckdb

from scripts.reliability import missingness, records


def conditional(db):
    # Within station × local hour-of-day fixed effects, via residualization.
    adjusted = db.execute("""
        WITH d AS (
          SELECT (peer_pm>=threshold)::INT x,25*(4-populated) y,
                 site,hour(h) hod
          FROM exposure WHERE city='Delhi' AND season='winter' AND peer_n>=3
        ), demeaned AS (
          SELECT x-avg(x) OVER strata dx,y-avg(y) OVER strata dy
          FROM d WINDOW strata AS (PARTITION BY site,hod)
        )
        SELECT sum(dx*dy)/nullif(sum(dx*dx),0) FROM demeaned
    """).fetchone()[0]
    equal, strata = db.execute("""
        WITH groups AS (
          SELECT site,hour(h) hod,
             avg(25*(4-populated)) FILTER (WHERE peer_pm>=threshold)
             - avg(25*(4-populated)) FILTER (WHERE peer_pm<threshold) gap
          FROM exposure WHERE city='Delhi' AND season='winter' AND peer_n>=3
          GROUP BY ALL
        ) SELECT avg(gap),count(gap) FROM groups
    """).fetchone()
    omit = records(db, """
        WITH sites AS (SELECT site omitted FROM cohort WHERE city='Delhi')
        SELECT omitted, avg(25*(4-populated)) FILTER (WHERE peer_pm>=threshold)
                    - avg(25*(4-populated)) FILTER (WHERE peer_pm<threshold) gap_pp
        FROM exposure CROSS JOIN sites WHERE city='Delhi' AND season='winter'
          AND peer_n>=3 AND site<>omitted GROUP BY omitted ORDER BY gap_pp
    """)
    sensitivity = []
    for count, field in [(1,'available_pm'),(3,'relaxed_pm'),(4,'strict_pm')]:
        sensitivity.extend(records(db, f"""
          WITH proxy AS (
            SELECT season,populated,median({field}) OVER w p,count({field}) OVER w n
            FROM exposure LEFT JOIN hourly USING(site,city,h,season)
            WHERE city='Delhi'
            WINDOW w AS (PARTITION BY h ROWS BETWEEN UNBOUNDED PRECEDING
                          AND UNBOUNDED FOLLOWING EXCLUDE CURRENT ROW)
          ), split AS (
            SELECT *,quantile_cont(p,0.8) OVER(PARTITION BY season) cutoff FROM proxy
          )
          SELECT {count} min_quarters,season,cutoff,p>=cutoff high_group,
                 count(*) site_hours,avg(25*(4-populated)) missing_pct
          FROM split WHERE n>=3 GROUP BY ALL ORDER BY season,high_group
        """))
    return dict(equal_strata_pp=equal, strata_count=strata, regression_pp=adjusted, omit_target_fixed_split=omit,
                peer_policy=sensitivity, **missingness(db))


def graph_checks(db):
    return records(db, """
        SELECT city,season,min_support,count(DISTINCT(s1,s2)) edges,
               count(*) pair_hours,countif(residual>scores.cutoff) exceedances
        FROM scores JOIN edges USING(city,s1,s2)
        CROSS JOIN (VALUES (700),(1000),(1200)) thresholds(min_support)
        WHERE support>=min_support GROUP BY ALL ORDER BY city,season,min_support
    """)


def inject(db):
    # Disjoint 32-label windows, with valid, varying PM2.5 and no existing repeat.
    candidates = db.execute("""
      WITH windows AS (
        SELECT site,time_bucket(INTERVAL '8 hours',t) start_t,
               list(pm ORDER BY t) vals, max(pm)-min(pm) spread
        FROM readings WHERE city='Delhi' AND season='winter'
        GROUP BY site,start_t HAVING count(pm)=32 AND count(DISTINCT pm)=32
      ) SELECT site,start_t,vals FROM windows ORDER BY spread,site,start_t
    """).fetchall()
    rng = Random(2025)
    controls = candidates[:100]
    pool = candidates[100:]
    rng.shuffle(pool)
    cases = []
    for length in [8,11,12,16,24]:
        for _ in range(50):
            site, start, values = pool.pop()
            offset = rng.randint(1,31-length)
            cases.append((site,start,values,offset,length))
    cases += [(s,t,v,0,0) for s,t,v in controls]
    rng.shuffle(cases)
    rows = []
    truth = {}
    step = timedelta(minutes=15)
    for i,(site,start,values,offset,length) in enumerate(cases):
        key = str(i)
        truth[key] = (length,start+step*offset)
        for j,v in enumerate(values):
            x = values[offset] if offset <= j < offset+length else v
            rows.append((key,start+j*step,x))
    # No truth columns or companion measurements available to the detector.
    with duckdb.connect() as test:
        test.execute("CREATE TABLE inputs(site VARCHAR,t TIMESTAMP,pm DOUBLE)")
        test.executemany("INSERT INTO inputs VALUES (?,?,?)",rows)
        test.execute("""CREATE VIEW readings AS SELECT *, 'Delhi' city,site label,
                       'winter' season,NULL pm10,NULL no2,NULL temperature,NULL humidity
                       FROM inputs""")
        test.execute(Path('sql/episodes.sql').read_text())
        detected = test.execute("""SELECT site,first_label,n_quarters,pm10_values,
                                no2_values,temperature_values,humidity_values FROM episodes""").fetchall()
        # Replay prefixes ending at labels 11 and 12 with the same offline SQL.
        for length in (11,12):
            test.execute("DROP TABLE episodes")
            test.execute("DROP VIEW readings")
            # Cut each trace at the specified label after injection onset.
            test.execute("CREATE OR REPLACE TABLE boundaries(site VARCHAR, stop TIMESTAMP)")
            test.executemany("INSERT INTO boundaries VALUES (?,?)",
                             [(k,t+step*(length-1)) for k,(n,t) in truth.items() if n>=12])
            test.execute("""CREATE VIEW readings AS SELECT i.*, 'Delhi' city,site label,
                 'winter' season,NULL pm10,NULL no2,NULL temperature,NULL humidity
                 FROM inputs i JOIN boundaries USING(site) WHERE t<=stop""")
            test.execute(Path('sql/episodes.sql').read_text())
            flagged = test.execute("SELECT count(*) FROM episodes").fetchone()[0]
            if flagged != (0 if length==11 else sum(n>=12 for n,_ in truth.values())):
                raise ValueError("Unexpected prefix detection time")
    hits, exact = Counter(), Counter()
    for key,t,n,*companions in detected:
        length,start = truth[key]
        hits[length] += 1
        exact[length] += int(t==start and n==length)
        if any(companions):
            raise ValueError("Unexpected companion evidence")
    return [dict(labels=k, trials=n, flagged=hits[k], exact_boundaries=exact[k],
                 earliest_eligible_minutes=165 if k>=12 else None)
            for k,n in sorted(Counter(v[0] for v in truth.values()).items())]

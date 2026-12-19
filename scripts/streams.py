"""Extract fixed historical windows independently of the retrospective run labels."""
import hashlib
from pathlib import Path

import duckdb

WINDOWS = {
    "alipur": ("site_5024", "2025-11-18 22:00", "2025-11-20 19:00"),
    "rohini": ("site_1430", "2025-12-14 13:30", "2025-12-15 12:30"),
    "control": ("site_5024", "2025-11-11 22:00", "2025-11-13 19:00"),
}


def streams(expected):
    path = Path("data/raw/2025.parquet")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError("Replay source differs from panel")
    result = {}
    with duckdb.connect() as db:
        db.execute("SET TimeZone='Asia/Kolkata'")
        for key, (site, start, end) in WINDOWS.items():
            rows = db.execute("""
                WITH raw AS (
                    SELECT "Timestamp"::TIMESTAMP t, "Station ID" station,
                        CASE WHEN isfinite("PM2.5 (µg/m³)") AND "PM2.5 (µg/m³)" >= 0
                             THEN "PM2.5 (µg/m³)" END pm,
                        "PM10 (µg/m³)" pm10, "NO2 (µg/m³)" no2,
                        "AT (°C)" temperature, "RH (%)" humidity
                    FROM read_parquet($path)
                    WHERE "City"='Delhi' AND t BETWEEN $start::TIMESTAMP AND $end::TIMESTAMP
                ), peers AS (
                    SELECT t, count(pm) n, CASE WHEN count(pm)>=3 THEN median(pm) END typical
                    FROM raw WHERE station<>$site GROUP BY t
                )
                SELECT t::VARCHAR, pm, pm10, no2, temperature, humidity, typical, coalesce(n,0)
                FROM generate_series($start::TIMESTAMP,$end::TIMESTAMP,INTERVAL '15 minutes') slots(t)
                LEFT JOIN (SELECT * FROM raw WHERE station=$site) USING(t)
                LEFT JOIN peers USING(t) ORDER BY slots.t
            """, dict(path=str(path), start=start, end=end, site=site)).fetchall()
            result[key] = dict(site=site, rows=rows)
    return result

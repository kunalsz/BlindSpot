"""Check archive integrity and Delhi winter feasibility without exporting records."""
import duckdb
from fetch import OUT, verify

verify(OUT)
db = duckdb.connect()
db.execute("SET TimeZone='UTC'")
db.read_parquet(str(OUT)).create_view("source")
db.execute("""
    CREATE VIEW winter AS
    SELECT "Station ID" AS station, "Timestamp" AS ts, "PM2.5 (µg/m³)" AS pm
    FROM source
    WHERE lower(trim("City")) = 'delhi' AND lower(trim("State")) = 'delhi'
      AND "Timestamp" >= TIMESTAMP '2025-10-31 18:30:00'
      AND "Timestamp" < TIMESTAMP '2025-12-31 18:30:00'
""")
counts = db.execute("""
    SELECT count(*), count(DISTINCT station), count(pm), min(ts), max(ts)
    FROM winter
""").fetchone()
print("rows, station IDs, non-null PM2.5, first UTC, last UTC:", counts)
row = db.execute("""
    SELECT station, ts, pm FROM winter
    WHERE isfinite(pm) AND pm >= 0 ORDER BY ts, station LIMIT 1
""").fetchone()
if row is None:
    raise SystemExit("Delhi sample missing. Inspect city labels, timestamps and units.")
print("Example station, UTC, PM2.5 (µg/m³):", row)

# Delhi PM2.5 panel • 1 November through 31 December 2025 IST

Source credit goes to CPCB and [Vonter’s archive](https://github.com/Vonter/india-cpcb-aqi). See the [manifest](manifest.json) for the pinned release and SHA-256, and the [publication checklist](../README.md#source-and-publication-checklist) for the database licence and content rights. Generated CSVs and source measurements remain local.

## Time and identity

The [data dictionary](https://github.com/Vonter/india-cpcb-aqi/blob/main/DATA.md) and [parser](https://github.com/Vonter/india-cpcb-aqi/blob/main/parse.py) use UTC. The Parquet timestamp is timezone-aware. Only Delhi city in Delhi state is included. Station ID is the key. Keep every associated name and flag multiple names per ID or shared names across IDs. Neither occurred in this window. ID reuse with unchanged names cannot be ruled out from these columns.

We group labels in left-closed IST hours. For site_103 the first four labels are 18:30, 18:45, 19:00 and 19:15 UTC on 31 October. These belong to 00:00–00:59 IST on 1 November and average 119.0075 µg/m³. The station's 35,040 annual labels run from 00:00 UTC on 1 January through 23:45 UTC on 31 December. Source documentation does not establish whether physical sampling ends or starts at the timestamp. This product describes label-time buckets. Confirm physical interval semantics before comparing with a separately published hourly product.

## Reading the local outputs

- **processed/panel.csv.gz** has one row per UTC hour start and station. pm25 requires four distinct valid labels. pm25_min3 is an alternative mean over at least three. Blank numeric results are unavailable. Never substitute zeros or combine policies within a comparison.
- **processed/coverage.csv** counts station states per hour. observed has four valid quarters, partial has one to three, absent has no source rows, invalid has no usable values and some invalid or conflicting input, and missing has only nulls and possibly absent slots. valid, null, absent, invalid and conflict counts in the panel sum to four. State counts in coverage sum to 40. min3, span and review counts overlap them.
- **processed/stations.csv** includes source names, first and last source labels including null measurements, identity flags and counts of quarters in repeated runs. within_span requires all four labels to fit between those endpoints. This proxy does not certify station operating dates.
- **processed/runs.csv** lists contiguous hours without a strict estimate by station, including partial and outside-span hours. End times are exclusive. These are gaps in usable archive coverage, not diagnosed failures.
- **manifest.json** fingerprints the uncompressed UTF-8 panel including its header and LF line endings. Deterministic sorting uses UTC hour followed by station ID. Source counts are pre-deduplication. Each unique slot is counted once. conflict_rows includes every row at a disputed key.

## Quality and results

Exact repeated PM2.5 values within a key collapse. Conflicting values at one key are quarantined. Null, negative and nonfinite records cannot enter a mean. No additional numeric sentinel was identified in this source. Zero and high values remain eligible. Twelve or more identical consecutive valid quarters trigger review on every touched hour without deleting values. An off-grid timestamp or missing station identity stops the build.

| Measure | Count |
| --- | ---: |
| Possible station-quarters | 234,240 |
| Completely absent station-quarters | 3,214 |
| Null measurements in existing rows | 10,672 |
| Valid quarters | 220,354 |
| Strict complete hours | 51,361 |
| Partial hours | 5,510 |
| Missing hours with source rows | 950 |
| Entirely absent hours | 739 |
| Hours flagged for repetition review | 140 |

Of 58,560 possible station-hours, 87.71% meet the strict rule. Restricting to the 57,821 station-hours within observed spans gives 88.83%. All 739 entirely absent hours precede site_6060's first archive record on 1 December at 19:00 IST. The separate three-quarter policy accepts 55,633 hours (95.00%). No change in pollution direction can be inferred from coverage counts alone.

The integration test independently groups the pinned source by local calendar hour in DuckDB and compares all counts and both concentration columns. It assumes the verified absence of duplicate keys and invalid numeric values in this release. Revisit the test before changing the pin.

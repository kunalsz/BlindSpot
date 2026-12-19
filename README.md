# BlindSpot | Air quality data reliability engine

**What does a completeness check miss?** At Alipur in Delhi, 164 consecutive quarter-hour records show 161 µg/m³ of PM2.5. Four other channels kept changing. BlindSpot helps an analyst inspect that episode, compare historical peers and measure the effect of excluding the station. The original observations remain intact.

## Phase 3 • Historical validation

After fetching the pinned archive, run `.venv/bin/python -m evaluation.scan` and open `reports/replay.html` locally. See [validation results](reports/README.md) for controlled injections, missingness sensitivity, graph robustness and turnover scans. Run the Phase 2 command below to refresh the episode evidence and missingness summary after the peer rule change.

## Phase 2 • Reproduce the evidence

Run from the repository root after the [archive setup](#phase-0--19-december-2026). The six-city comparison reads the pinned source directly because the Phase 1 panel contains only Delhi winter PM2.5.

```sh
.venv/bin/python -m scripts.reliability
.venv/bin/python -m unittest discover -s tests -v
```

Open [the evidence guide](data/RELIABILITY.md) for outputs, assumptions and differences from the initial investigation. See [the revised plan](PLAN.md) for the next validation, interface and AWS tasks.

## Phase 0 • 19 December 2026

The repository contains a minimal AWS SAM health handler, a synthetic calculation check and tools for obtaining the source data. The interface and deployed API remain pending.

Run from the repository root with Python, uv, curl and Docker available.

```sh
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python duckdb==2.0.1
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/fetch.py
.venv/bin/python scripts/sample.py
```

The fetch script checks the pinned SHA-256, resumes complete chunks and requires about 1 GB of free space during assembly. If the upstream release is replaced, retrieve the pinned asset from a permitted copy or review the new asset and explicitly refresh the pin. A checksum mismatch must stop ingestion.

### Local AWS smoke test

```sh
uv venv .sam-env --python 3.12
uv pip install --python .sam-env/bin/python aws-sam-cli==1.175.0
AWS_DEFAULT_REGION=ap-south-1 AWS_EC2_METADATA_DISABLED=true SAM_CLI_TELEMETRY=0 .sam-env/bin/sam local invoke Health --no-event
```

Verified HTTP 200 from the Python 3.12 handler under SAM local emulation with Docker. No cloud deployment or account access was required. Record the local invocation or a deployed request in the event video.

### Demo control

The [synthetic example](tests/fixtures/turnover.json) has an available mean change of −133.33 µg/m³ and a continuing-site change of +33.33 µg/m³. Only three sites remain, so the limited-overlap warning takes precedence. This is a test case, never a historical finding.

### Source and publication checklist

- [x] Credit CPCB and [Vonter’s india-cpcb-aqi archive](https://github.com/Vonter/india-cpcb-aqi). Consult the [data dictionary](https://github.com/Vonter/india-cpcb-aqi/blob/main/DATA.md) and [database licence](https://opendatacommons.org/licenses/odbl/1-0/). The archive identifies CPCB copyright in some contents.
- [x] Keep downloaded measurements and processed data outside version control.
- [ ] Before publishing any data, verify source rights, retain notices, include attribution in exports and offer any covered adapted database under the required licence.
- [ ] Before submission, credit third-party tools and disclose Codex for planning and coding. Verify repository and video access signed out.

### Feasibility result • 19 December 2026

Selected GitHub asset 899361595, cpcb-air-quality-2025.parquet (468,131,764 bytes). This smaller annual file provides quarter-hour readings and fits the local disk budget. The SHA-256 pin in scripts/fetch.py matched the release metadata.

For Delhi city and state from 1 November through 31 December 2025 IST, the archive yielded 231,026 rows across 40 station IDs, including 220,354 non-null PM2.5 values. The remaining 10,672 rows had null PM2.5. These counts precede quality checks and exclude entirely absent rows. Phase 1 must verify interval conventions, duplicates and station activity before aggregating quarters into hours.

## Phase 1 • Delhi winter panel

After fetching the archive, run from the project root.

```sh
.venv/bin/python -m scripts.prepare
.venv/bin/python -m unittest discover -s tests -v
```

See [data conventions and results](data/README.md) and the [build manifest](data/manifest.json). The main panel uses four quarter-hour readings per hour. The three-quarter result is for sensitivity checks only. Preparation runs locally and requires no AWS credentials.

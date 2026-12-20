# BlindSpot | Air quality data reliability engine

**What does a completeness check miss?** At Alipur in Delhi, 164 consecutive quarter-hour records show 161 µg/m³ of PM2.5. Four other channels kept changing. BlindSpot helps an analyst inspect that episode, compare historical peers and measure the effect of excluding the station. The original observations remain intact.

## Explore the evidence

- **Network** compares 107 stations across six cities in April–May and November–December 2025. Choose Delhi and open Alipur’s 41-hour episode. Counts of turnover effects sum supported city-hour comparisons. The map uses city locations from [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 1:50m populated places and a cropped 1:110m land outline. It does not locate individual sensors.
- **Episodes** filters 355 archived runs by city, season, station and review signals. In **Investigation**, select a historical peer to inspect its correlation, training hours and largest deviation. Delhi winter means are recalculated from the bundled panel. The other windows use precomputed Phase 2 means.
- **Trend audit** remains scoped to the Delhi winter cohort. Compare all reporting stations with those present at both times, then simulate a dropout and restore.
- **Reconstruction lab** replays 12 evenly sampled held-out cases per scenario across seven loss scenarios. Hide the original, compare the three saved estimates and reveal the actual reading. Benchmark numbers use the full held-out evaluation. No predictions feed the audit.

## Phase 7I • Automated analyst briefings

In [Live](http://127.0.0.1:8046/#live), select an incident and read **Analyst briefing**. **Copy briefing** prepares a handoff with the incident ID and source poll. **Evidence JSON** includes the incident, aligned channels, comparison details, baseline source hash and hourly audit when available. **Inspect hour pair** pins that audit on the dashboard. The station contribution for an independently selected pair can differ from the incident-specific calculation.

The dashboard Lambda assembles the briefing deterministically from stored evidence on each live request. No additional model or external API call is required. The assessment uses the last confirmed incident update. It withholds the incident-specific comparison when the incident was revised or recovered, the station check is missing or unsuccessful, the incident and poll cutoffs differ or the poll is at least 30 minutes old. Companion findings must match the incident cutoff.

- **Repeating readings.** Select the last supported full hour inside the repetition. Calculate how much the reporting sample mean would change if that location were excluded. The original observations remain intact.
- **Reporting delay.** Inspect the first hour with a missing period following the last measurement. Report the location’s departure contribution only if it was present in the preceding hour and absent in that hour. Its unobserved concentration remains unknown.
- **Spatial context.** Compare up to three other reporting locations with the smallest great-circle distances using OpenAQ coordinates. These are the closest available locations for the later hour in the comparison.
- **Historical context.** Match the station and operator labels after normalizing case, spacing and Delhi/New Delhi. Require a unique match in each dataset. For repeats use the repeated hour. For delays use the preceding complete hour. Compare the centered log ratio against each pair’s February–March 2025 99th percentile using the Phase 2 graph (at least 700 common hours and correlation of at least 0.8). The historical reference can drift over time. An exceedance warrants review and cannot establish a hardware fault.

## Phase 7H • Live companion-channel investigation

In [Live](http://127.0.0.1:8046/#live), select an incident and open **Inspect aligned readings**. Compare PM10 and NO₂ in µg/m³, temperature in °C and relative humidity in percent against PM2.5 at the same OpenAQ location. Each channel shows the number of usable readings, distinct values, range and a trace with its own scale. Missing points stay blank.

For a repeat, the comparison covers quarter-hour ends within the incident and the available 24-hour window. Variation requires at least two usable values and at least two distinct values. For a delay, BlindSpot checks whether other channels reported after the last PM2.5 period end through the latest completed quarter. Without a last reading, it examines the rolling day. Evidence retained from a previous poll is dated separately. A changing companion channel can narrow an investigation. It cannot identify the physical cause of a repeated value or delayed publication.

The existing poller first scans PM2.5. It selects locations with a detected repeat, a latest measurement at least three hours old or no usable measurements. Up to six locations rotate through a poll, with one request per unambiguous listed companion sensor, subject to retries and a time budget. Optional failures leave the PM2.5 audit intact. No extra requests are made by the browser. Raw responses and normalized readings stay in the private poll archive. Incident records retain the aligned evidence. Older records without a companion check display an availability message.

The companion check rejects flagged measurements, mismatched units, conflicting duplicates, nonfinite values, invalid durations, off-grid times and future measurements. Negative temperatures are valid. Humidity must be between 0 and 100 percent, and pollutant values must be nonnegative. Temperature and humidity sensor listings may be absent or have no usable measurements.

## Phase 7G • Live coverage impact

Open [Live](http://127.0.0.1:8046/#live) through the signed bridge. Compare the change across all reporting Delhi locations with the change across the same locations in both hours. The **coverage effect** is the first change minus the second, in µg/m³. Percentages use their own earlier means and are omitted for a zero baseline. The result describes the reporting sample. It cannot establish how pollution changed at unobserved locations.

**Latest supported hours** follows the most recent eligible adjacent pair. Select a specific pair to keep it during refreshes, or choose **Largest coverage effect** to inspect the largest absolute effect among eligible pairs. The selector labels hours by their IST end times. A 22:00 hour includes measurements ending at 21:15, 21:30, 21:45 and 22:00. A location must have all four. Each quarter uses the median across valid aligned sensors at that location. Flagged incidents remain in the measurement sample when the readings pass the ingestion checks. No missing readings are filled.

The dashboard reuses the historical audit’s exact decomposition, five-location minimum shared sample, 50% minimum intersection over union and ±5 µg/m³ direction threshold. Live comparisons additionally require at least half the locations in the poll in each hour. This coverage safeguard limits comparisons during publication delays. A reversal requires opposite signs with both magnitudes above five and all coverage checks met.

**Inspect contributions** separates departures and arrivals from changes at shared locations. Each departure contributes the earlier shared mean minus its earlier reading, divided by the earlier location count. Each arrival contributes its later reading minus the later shared mean, divided by the later count. Each shared location contributes its own change divided by the shared count. Select a location for its sensor chart or download the CSV and JSON evidence. Exports preserve unrounded values, UTC hour ends and the source poll cutoff. Late data may change earlier comparisons in the next snapshot.

## Phase 7F • Live monitoring

Start the [signed loopback bridge](#iam-protected-cloud-dashboard) and open [Live](http://127.0.0.1:8046/#live). The browser checks for updates once a minute while this tab is selected. **Refresh now** reads saved evidence. Only the independent 15-minute ingestion job calls OpenAQ. Network, Replay and the other tabs continue to use the 2025 archive.

- Select an active or recently observed incident to inspect its status, measurement times, evidence and archive references. The list includes active incidents and those seen within 24 hours of the latest poll. Search stations or filter by incident, missing reading or age. Rows correspond to PM2.5 sensors. A location may have multiple sensors.
- The poll time is the data cutoff. Reading age measures minutes from the latest usable period end to the dashboard request. Age at incident assessment stays fixed to its original check. The three-hour filter is a viewing aid. The incident rule also requires peer support and consecutive checks.
- Move the chart slider to inspect any of the last 96 quarter-hours. The comparison uses at least five other locations at the same period end. A blank slot can reflect delayed publication. Internal gaps count absent slots between the first and last usable readings only.
- The monitor flags polls at least 30 minutes old, incomplete assessments and failed refreshes. After a refresh failure, displayed ages remain frozen with the previous snapshot. Offline Python and SAM-local previews show an availability message.

The signed `GET /live` Lambda reads the incident table and the corresponding compressed Delhi poll from S3. The response excludes the raw provider payload. Each refresh scans the incident register, so read costs will increase with history. For a new deployment, supply the `Cases` and `Archive` outputs of `blindspot-feed` as the dashboard parameters `CasesTable` and `FeedBucket`. Recheck these values if replacing the feed stack.

## Phase 7E • Incident register

After each Delhi poll the ingestion Lambda evaluates the archived readings and updates a private DynamoDB table in the `blindspot-feed` stack. Read the register from a terminal with the existing Mumbai AWS profile.

```sh
.sam-env/bin/python -m scripts.incidents --active
.sam-env/bin/python -m scripts.incidents
.sam-env/bin/python -m scripts.incidents --json
```

The first command shows active signals. The second includes earlier signals. The third prints the underlying records, including the S3 evidence keys. Times in the records are UTC. The station name, sensor ID and case ID identify a specific signal. No external notifications are sent.

- **Repeat** opens on 12 equal, contiguous, aligned 15-minute PM2.5 measurements. The engine checks the entire overlapping window so late arrivals can complete a sequence. A poll can first discover a sequence that already ended. `threshold_end` records the twelfth period end and `first_seen` records the cutoff of the first poll that detected it. `changed` indicates a different next reading, `interrupted` a loss of continuity and `revised` a sequence no longer supported by the latest data. Missing responses alone cannot establish recovery.
- **Delay** requires two successful checks spaced 7.5–30 minutes apart with at least five other reporting locations. A measurement must be at least 180 minutes old and at least 90 minutes older than the other locations’ median. A successful query with no usable measurements also qualifies. These initial thresholds are heuristics. An API error breaks the pending streak and preserves existing incidents. Recovery requires an advancing reading less than 180 minutes old outside the delay condition.
- **Evidence** includes a count of confirming polls, first and latest source archives, and the latest status change time. The repeat record retains the largest observed signed difference from the same-period Delhi median, with at least five other locations. Each location contributes one median even if it has several sensors. This is city-level context. Local sources, reporting practices and variation between stations all warrant investigation before attributing a fault.

The register keeps one row per incident plus a rolling state row per sensor. A conditional DynamoDB transaction commits the state and its incident changes together. Equal or older poll cutoffs are skipped. To recover an unprocessed archive, use `--archive delhi/YYYY/MM/DD/HHMM.json.gz` with an existing S3 key. This writes to the register. Apply archives oldest first. Incident rows remain after the 90-day archive lifecycle, so older links can expire. A station absent from discovery receives no fresh assessment. Inspect the last check time before interpreting any active signal.

## Phase 7D • Scheduled Delhi ingestion

The separate `blindspot-feed` SAM stack in Mumbai polls every 15 minutes when enabled. It has no API or public dashboard route. The private dashboard reads saved polls and serves the historical archive. Polling, storage, logs, alarms and the secret can incur charges even when no one opens the site.

**Setup and controls.** Use the existing SAM environment, AWS profile `blindspot` and a working OpenAQ key. The helper creates or replaces the plain-string secret `blindspot/openaq` directly in Mumbai Secrets Manager through a hidden terminal prompt. Run it only on initial setup or key rotation. The next poll reloads the secret.

```sh
.sam-env/bin/python -m scripts.set_feed_key
bash feed.sh DISABLED
```

Before enabling a new installation, invoke the function named in the stack's Function output with an empty JSON object and verify its log summary, S3 object and station records. Use `bash feed.sh ENABLED` to start or update polling. Use `bash feed.sh DISABLED` to pause future runs. Both commands deploy the current feed code. A running invocation can finish after a pause. Pausing preserves data and does not remove ongoing storage or secret costs.

**Data contract.** The private encrypted bucket stores gzip JSON objects under `delhi/YYYY/MM/DD/HHMM.json.gz` by UTC quarter-hour. Each contains the original measurement rows per sensor and the normalized Phase 7C report. Polls intentionally overlap for late observations. Deduplicate across snapshots by sensor ID and measurement end, retaining revisions. The lifecycle expires objects after 90 days. CloudFormation retains the bucket when deleting the stack. The independently managed secret also remains. The on-demand DynamoDB table holds one `sensor#ID` row per observed PM2.5 sensor. Compare `checked` and `latest_check` with `last_end` and `last_reading` before using a value. A failed check or an older backfill preserves the last good reading. A sensor missing from discovery keeps its previous check time.

**Failures.** A conditional DynamoDB claim on the `poll` row admits one attempt per UTC quarter-hour. The client paces requests, retries transient errors and stops on authentication or rate-limit failures. The archive write precedes station updates. Partial sensor failures are recorded and raise an invocation error. A failed poll keeps its slot claim. The next scheduled poll queries the overlapping window again. CloudWatch retains logs for seven days. Check the FeedErrors alarm and, while enabled, MissingPoll for two consecutive empty 15-minute invocation periods. Alarms have no notification subscribers.

## Phase 7C • Check the Delhi PM2.5 feed

Run either command from the repository root with Python 3.11+. Enter your [OpenAQ key](https://docs.openaq.org/using-the-api/api-key) at the hidden prompt or supply it through the process environment as `OPENAQ_API_KEY`. Keep the key out of shell arguments and Git.

```sh
.venv/bin/python -m scripts.live --focus
.venv/bin/python -m scripts.live
```

The first command checks Alipur and Rohini. The second checks all matching stations. Each run writes a private local snapshot under `data/processed/live/` (`focus.json` or `delhi.json`). These files are ignored by Git and excluded from the dashboard package. This is a manual check. The independent scheduled poller is described in Phase 7D.

**Discovery.** Query OpenAQ v3 for stationary CPCB locations (provider 168) in the Delhi bounding box with Delhi in their name, some station activity in the past 30 days and a PM2.5 sensor in µg/m³. This is a discovery heuristic. It can miss renamed or long-silent stations. OpenAQ IDs are separate from historical CPCB IDs. A full scan makes one measurement request per sensor with pacing and bounded retries. Authentication or quota errors stop the run. A partial report identifies failed sensors separately from empty responses.

**Timing.** Fetch [original measurements](https://docs.openaq.org/resources/measurements) with an extra hour of overlap and keep completed period ends in the preceding 24 hours. This allows for [out-of-order observations](https://docs.openaq.org/resources/latest). Times in JSON are UTC. Measurement age compares the common query cutoff with the latest usable period end. Internal gaps count missing quarter-hours between usable readings. Trailing slots may still arrive. Repeating the same command compares overlapping snapshots. For newly visible usable periods, the two request windows give approximate availability bounds assuming consistent responses. The first scan has no latency baseline. Corrections, caching and upstream processing can all affect visibility.

**Review rule.** Exclude invalid, negative, flagged and conflicting values. Deduplicate matching observations and sort by period end. Apply the Phase 7B repeat rule only on aligned 15-minute series. Twelve identical consecutive values warrant review. Published quarter-hour values can repeat within an hour, so this check alone cannot diagnose a frozen instrument. A gap resets the sequence.

**Field check on 20 December 2026 at 00:09:53 IST.** The 24-hour scan found 3,982 usable readings at 46 locations, all with quarter-hour periods. Median age was 84.9 minutes. Alipur had 89 readings with no internal gaps. Rohini had 86 with four missing internal slots. Punjabi Bagh had one 12-reading sequence at 207 µg/m³ with period ends from 10:00 to 12:45 IST on 19 December. This snapshot is a feasibility check. Future runs will differ.

## Phase 7B • Historical incident replay

Open **Replay** and choose **Next event**. At 03:15 IST on 19 November 2025, Alipur has reported 161 µg/m³ twelve times in a row since 00:30. At that point 35 other Delhi sites report a median of 224.41 µg/m³. The alert uses only the exact repeats. The median and distinct companion channel counts give an analyst context for review.

Play resumes from the alert. Step forward through the gap and finish the window to open the full investigation. The first missing slot at 17:30 on 20 November interrupts the sequence after 164 readings. The review stays open because missing data cannot establish recovery. Compare Rohini on 14 December or try the Alipur control starting 11 November. These selected windows illustrate the rule and cannot estimate its false positive rate.

The development server and packager use DuckDB and the pinned `data/raw/2025.parquet` to extract three windows. The packaged Lambda handles `GET /episodes?replay=alipur` (also `rohini` and `control`) in one request per window. It computes snapshots in timestamp order and returns them together. The playback chart and exports include only observations through the displayed clock. Other-site medians require at least three valid same-time values and exclude the target. Each replay starts with empty state. Times refer to archive labels. Real delivery latency, persistent tickets and external notifications are outside this simulation.

## Phase 6 • Reconstruction experiments

[Read the evaluation](reports/reconstruction.md) and [frozen protocol](reports/reconstruction-protocol.md). After preparing the Phase 1 panel, run `.venv/bin/python -m evaluation.reconstruct`. The weighted estimator reduced error during sustained outages but failed the validation requirement for direction accuracy. Estimates appear only in the experiment view. The operational audit uses original observations only.

## Phase 5 • Run the AWS SAM demo

The [SAM template](template.yaml) serves the dashboard and HTTP API from one Python 3.12 Lambda. No CORS setup or frontend secrets are needed. The browser requests one episode at a time. Python computes exclusion means from the normalized Delhi panel, validates simulation masks and runs the turnover calculation. [The packager](scripts/package_api.py) includes the three static assets, the handler and its supporting modules, plus a compressed evidence snapshot and version hashes. Keep the generated evidence out of the public repository and restrict cloud access to authorized identities.

From a clean checkout, install the Phase 0 environments and start Docker. Then run these commands from the project root.

```sh
.venv/bin/python scripts/fetch.py
.venv/bin/python -m scripts.prepare
.venv/bin/python -m scripts.reliability
.venv/bin/python -m evaluation.scan
.venv/bin/python -m evaluation.reconstruct
.venv/bin/python -m unittest discover -s tests -v
bash sam-local.sh
```

Open [the SAM dashboard](http://127.0.0.1:8045). For later runs only the last command is needed. Restart it after edits. It rebuilds the package, validates the template, builds Lambda and runs API Gateway locally with warm Docker containers. Stop with Ctrl+C.

### Evidence for the video

1. Open Alipur and exclude the station. The endpoint recomputes every complete hour when the episode loads. The toggle changes the displayed series locally.
2. Open Trend audit and choose Simulate outage. This sends a fresh POST to Lambda. Match the request ID above the chart to the structured log and the exported JSON. Restore the sample and show the two means change. The first example is cached only in the current tab after a successful response. If its later request fails the UI identifies the recorded copy. A fresh page load still requires the server.
3. Keep “SAM local” visible. Local verification on 19 December used a 229,202-byte compressed snapshot. One cold health request took 4,162 ms, including container startup, and one warm selected-hour request took 12 ms end to end on the development machine. These are individual local timings.

### API contract

All times use IST labels from GET /catalog. GET /episodes lists the 19 Delhi winter episodes. GET /episodes?scope=network lists all 355. GET /episodes/0 accepts an optional hour from that episode. GET /audit requires start and end, with mode archive (default) or control (shared sites). POST /simulate accepts a JSON object with start, end, shared (boolean) and hidden (one to twenty distinct sites reporting at the later hour). At least one later observation must remain. The body limit is 4,096 bytes. The response includes original_id, result_id and hidden. The browser uses the fixed demonstration mask. Example for a custom request against the local SAM API:

```sh
curl -sS http://127.0.0.1:8045/simulate -H 'Content-Type: application/json' \
  -d '{"start":"2025-11-09 00:00:00","end":"2025-11-09 01:00:00","shared":true,"hidden":["site_103"]}'
```

### IAM-protected cloud dashboard

The Mumbai stack uses a regional HTTP API with AWS_IAM on all ten routes. It is internet-reachable and requires signed requests. An unsigned browser visit returns 403. This is IAM access control, not a VPC-only endpoint. No public data link is provided. The SAM-local environment is for development and does not demonstrate cloud authentication.

Use the SAM Python environment below and a temporary AWS CLI profile with CloudFormation DescribeStacks for this stack and execute-api Invoke for the API. Sign in again only if necessary. Run from the repo root.

```sh
aws login --profile blindspot --region ap-south-1
.sam-env/bin/python -m scripts.private_dashboard
```

Open http://127.0.0.1:8046/ in a new tab on this computer. The loopback bridge signs requests with SigV4. AWS credentials stay in the local AWS SDK. Local processes can use the bridge while it is running. Use it only on a trusted machine and stop it with Ctrl+C when finished. To end the CLI session, run `aws logout --profile blindspot`. Do not expose the bridge through a tunnel or bind it to a shared interface.

For the video, show the AWS Lambda request ID after Simulate outage and find the same ID in the stack's ApiLogs CloudWatch log group. The template sets a three-day log retention and throttles the default stage to five requests per second with burst ten. These limits do not cap billing. Monitor credits and configure a budget alert in the AWS account.

For an authorized update, rebuild with `.venv/bin/python -m scripts.package_api` and `PATH="$PWD/.sam-env/bin:$PATH" .sam-env/bin/sam build`. Use `.sam-env/bin/sam deploy --profile blindspot --region ap-south-1 --stack-name blindspot --resolve-s3 --capabilities CAPABILITY_IAM --parameter-overrides CasesTable=TABLE_NAME FeedBucket=BUCKET_NAME --confirm-changeset` with the feed outputs described above and review changes before execution. Keep all routes signed. After judging, if retiring the service, run `.sam-env/bin/sam delete --stack-name blindspot --region ap-south-1 --profile blindspot` and review residual artifacts and charges. Leave shared SAM storage intact.

## Phase 4 • Local investigation interface

After generating the Phase 1 panel, Phase 2 evidence, Phase 3 reports and Phase 6 trials, run the following from the repository root.

```sh
.venv/bin/python -m scripts.dashboard
```

Open [BlindSpot on localhost](http://127.0.0.1:8040). Use `--port 8041` if needed. The read-only server binds to loopback and uses DuckDB at startup. It serves the dashboard assets and evidence API. Restart after rebuilding the source files. No external browser libraries or public hosting are required.

- **Investigation** opens the Alipur episode. Choose a run within the selected city and season. Move the timeline slider with the arrow keys, compare the four companion channels and select a station to inspect its historical relationship. Exclusion overlays a second mean and highlights the largest absolute effect across fully covered hours.
- **Trend audit** opens the earliest supported strict reversal within the 39-site comparison cohort. Choose two IST hours or step with the arrows. Select a waterfall bar to filter contributions. Expand the grid for the later date. The fixed simulated dropout uses a separate complete 38-site sample. Restore brings back the hidden readings. Back to archive returns to the previous hour pair.
- **Exports** retain the scenario and source. JSON includes full episode or audit evidence. CSV includes aligned channel samples or all contributing sites regardless of the table filter. Treat downloads as local data subject to the [publication checklist](#source-and-publication-checklist).

## Phase 3 • Historical validation

After fetching the pinned archive, run `.venv/bin/python -m evaluation.scan` and open `reports/replay.html` locally. See [validation results](reports/README.md) for controlled injections, missingness sensitivity, graph robustness and turnover scans. Run the Phase 2 command below to refresh the episode evidence and missingness summary after the peer rule change.

## Phase 2 • Reproduce the evidence

Run from the repository root after the [archive setup](#phase-0--19-december-2026). The six-city comparison reads the pinned source directly because the Phase 1 panel contains only Delhi winter PM2.5.

```sh
.venv/bin/python -m scripts.reliability
.venv/bin/python -m unittest discover -s tests -v
```

Open [the evidence guide](data/RELIABILITY.md) for outputs, assumptions and differences from the initial investigation. See [the revised plan](PLAN.md) for the AWS integration tasks.

## Phase 0 • 19 December 2026

The repository contains a minimal AWS SAM health handler, a synthetic calculation check and tools for obtaining the source data. The local interface is available. The deployed API requires IAM authentication.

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
 # After preparing the Phase 5 inputs above, run bash sam-local.sh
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

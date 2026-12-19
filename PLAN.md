# BlindSpot | Air quality data reliability engine

Revised 19 December 2026 • Winter Hacks • [Investigation notes](direction.md) • [Reproduction and caveats](data/RELIABILITY.md)

**Decision.** A Delhi data journalist sees a station with a complete stream of PM2.5 values. Should that station be reviewed before describing the winter episode? Open Alipur, inspect a 41-hour repeated channel alongside changing measurements, compare historically related stations and measure how excluding the station changes the sample mean.

**Success** means every flag can be traced to source labels, peer relationships and arithmetic. Show both full and excluded means. Preserve all observations. Keep hourly trend turnover as a separate audit. Reconstruction stays experimental pending masked evaluation. Avoid claims about hardware faults, source intent, official AQI bias or population exposure.

## 1. Evidence and scope

### Why build it this winter?

[The Indian Express investigation](https://indianexpress.com/article/cities/delhi/diwali-air-pollution-monitoring-stations-missing-readings-10956324/) found gaps at 45 of 59 Delhi stations examined during Diwali 2026. The counts cover multiple pollutants. The report also describes differences between CPCB and DPCC records. A blank in one archive therefore establishes a data gap at that source. Sensor failure, publication delay, quality control, clipping and ingestion errors are separate possible explanations. We cannot infer which occurred from a blank.

Winter smog and festive pollution spikes make the direction of change particularly salient. If high-reading stations disappear, an available-station mean can fall even while every continuing station rises. Low-reading stations dropping out can produce the reverse. The article motivates testing this mechanism. It does not establish a specific reversal, its frequency, intentional suppression or bias in an official bulletin.

**Validate before pitching.** Scan the full selected winter for turnover frequency, overlap, magnitude and sign disagreements. Publish denominators and a stable comparison alongside any dramatic example. Ask a potential user to interpret one pair before and after seeing the audit. Record what they would publish and what remains confusing. If material cases are rare, report that and present the tool as a sensitivity check. Never pass an injected outage off as a recorded event.

### Existing solutions and the gap to test

| Approach | What already works | Implication for BlindSpot |
| --- | --- | --- |
| [CPCB AQI methodology](https://www.cpcb.nic.in/displaypdf.php?id=bmF0aW9uYWwtYWlyLXF1YWxpdHktaW5kZXgvSG93X0FRSV9DYWxjdWxhdGVkLnBkZg%3D%3D) | Pollutant-specific windows, data sufficiency and sub-indices define the official index. | Use raw PM2.5 in µg/m³ throughout. Never call a one-hour station mean AQI or subtract AQI categories. |
| [India Clean Air Observatory](https://www.indiacleanair.org/learn/understand-history-gaps) | Explains gaps, station histories and comparability limits. | A completeness dashboard alone adds little. Show the numeric effect of losing and gaining particular stations. |
| [CEEW and HEI trend methods](https://www.ceew.in/sites/default/files/ceew-hei-particulate-matter-trend-assessment-methods.pdf) | Long-term monitoring comparisons require careful coverage and site selection. | Borrow the fixed-panel idea for pairs of hours. Report how restrictive that choice is. |
| [Vonter archive](https://github.com/Vonter/india-cpcb-aqi) | Reusable station measurements, published AQI products and parsing scripts. | Reuse acquisition work. Keep the version, selected hours and row-level provenance auditable. |

**Product hypothesis.** A one-click breakdown into continuing, entering and leaving stations, paired with an exportable calculation, makes it easier to catch a misleading headline than inspecting missingness charts. Test this with a user. No claim of first invention or exhaustive market coverage.

### Research frontier and model choices

| Method | Technical idea | Decision |
| --- | --- | --- |
| Persistence, contemporaneous median, station-specific offsets | Cheap baselines with distinct failure modes under rapid changes and local hotspots | Always benchmark before adding complexity. |
| [GRIN, ICLR 2022](https://openreview.net/pdf?id=kOu3-S3wJ7) | Graph recurrent message passing exploits spatial and temporal dependencies, including bidirectional reconstruction. | A future offline comparator. Backward passes see future observations. |
| [ImputeFormer, 2024](https://arxiv.org/abs/2312.01728) | Low-rank structure biases transformer attention toward shared spatiotemporal patterns. | Test later when enough seasons exist for training. |
| [Graph-informed flow matching, 2026 preprint](https://arxiv.org/abs/2606.06682) | Uses a graph-informed starting distribution for generative reconstruction. | Research candidate for conditional samples and correlated gaps. Validate calibration and inference cost separately. |

These methods address imputation. The primary audit is exactly computable from observed values. An excellent imputer can still reverse the sign of a small aggregate change. Published benchmark ranks depend on dataset, mask, information horizon and objective. None establishes a Delhi winner. Keep retrospective and past-only leaderboards separate.

## 2. Calculation contract

Let A and B be sets of valid reporting stations in two selected hourly intervals, earlier and later. Let C be their intersection, L stations only in A and E stations only in B. Use equal station weights. Let m(t,S) be the arithmetic mean at time t across S. Define positive as rising concentration.

~~~text
observed change   D = m(1,B) - m(0,A)
same-site change  W = m(1,C) - m(0,C)
exit contribution X = m(0,C) - m(0,A)
entry contribution Y = m(1,B) - m(1,C)
turnover          T = X + Y
identity          D = W + X + Y
overlap           J = |C| / |A union B|
~~~

For each exiting site i, show (m(0,C) − x0i) / |A|. For each entering site j, show (x1j − m(1,C)) / |B|. For each continuing site k, show (x1k − x0k) / |C|. These sum to X, Y and W respectively. Sort contributors by absolute magnitude, break ties by station ID. This is an accounting identity for the selected panels. It cannot identify missing concentrations or prove a causal effect.

**Golden fixture, synthetic.** At 08:00 values are [320, 480, 750, 890, 410]. At 09:00 they are [350, 510, null, null, 450] in identical station order. The available mean goes from 570 to 436.67. Continuing means move from 403.33 to 436.67. D = −133.33, W = +33.33, X = −166.67, Y = 0, J = 0.60. This is a mathematical sign reversal with a small panel. The UI must also flag insufficient support under the defaults below.

**Decision rules** are configurable editorial heuristics, never regulatory cutoffs. Save their version in every result.

1. Empty A or B makes D unavailable. Empty C makes W, X, Y and the decomposition unavailable. Return null and a reason, never zero. Display counts in all cases.
2. Compute raw signs before rounding. Use a ±5 µg/m³ deadband for the displayed direction. Record a material disagreement only if D and W are beyond the deadband with opposite signs.
3. If fewer than five common stations or J below 0.50, lead with “Limited overlap” and withhold the trend recommendation. Keep any computable breakdown visible. Then prioritize “Direction changes,” “Direction uncertain” if either is within the deadband, and “Same direction” otherwise. Agreement cannot establish representativeness.
4. Run sensitivity at deadbands 0, 5 and 10 and overlap floors 0.50 and 0.75. Show how classifications change. Do not tune thresholds to maximize reversals.
5. For a multi-hour chart, label the changing pairwise panels. Never accumulate pairwise W as a fixed-panel trend. Offer a separate all-hours intersection if enough sites remain.

## 3. Architecture and deliverables

~~~text
Pinned Parquet → DuckDB local preparation → normalized winter panel + manifest
                                                ↓
Browser → GET /audit → API Gateway → Python Lambda → bundled read-only panel
   ↑                                     ↓
Static site on Amplify             exact station breakdown
Offline evaluation → versioned summary JSON → evidence tab
~~~

Keep the runtime dependency-free with Python standard library math, csv, gzip and json. Use DuckDB and pytest only in development. Use TypeScript and Vite for the single-page client, native SVG for the waterfall and HTML tables for the evidence. No database, GPU, user account, external map, paid LLM or background scheduler is necessary.

| Planned path | Responsibility |
| --- | --- |
| data/manifest.json, data/README.md | Source URL, asset digest, retrieval time, attribution, time conventions, filtering, row counts and exclusions |
| scripts/prepare.py, sql/panel.sql | Schema checks, normalized panel, reproducible compact gzip export |
| blindspot/audit.py, policy.py | Pure decomposition, station contributions and versioned display rules |
| blindspot/handler.py, local.py | Same request validation and core logic on Lambda and localhost |
| evaluation/scan.py, masks.py, baselines.py | Natural gaps, controlled replay, optional reconstruction |
| tests/fixtures, tests/test_*.py | Synthetic cases, invariants, integration and leakage checks |
| web/src, infra/template.yaml | Browser UI and AWS SAM deployment |
| reports/, README.md, CREDITS.md | Findings, commands, limitations, data rights and AI-tool disclosure |

**API.** GET /catalog returns dataset ID, sorted timestamps, available presets and policy version. GET /audit?start=…&end=… accepts two ISO-8601 UTC instants in the catalog. Return dataset ID, UTC times, display timezone, units, counts A/B/C/L/E/union, overlap, four means, D/W/X/Y/T, flags, policy settings and sorted site rows with nullable values, membership, contribution and quality codes. GET /health returns build hash and dataset ID. Use 400 for malformed requests, 422 for reversed or unknown intervals, 200 with explicit nulls for valid but insufficient data. Do not accept arbitrary URLs or SQL. Cache by dataset, policy and pair. Export exactly this response and a CSV of its site rows.

## 4. Solo implementation order

All times IST. Start from the remaining weekend on the evening of Friday 18 December. Aim to freeze features by Sunday noon and submit by 21:00 Sunday. Time boxes are estimates. Move the cutoff earlier if the official form shows an earlier closing time.

### Phase 0 — Eligibility and feasibility • Friday night • 45 minutes

- Confirm registration, event check-in and verification status. Initialize a fresh repository with genuine event-time history. Record the intended demo sentence, scope and test fixture.
- Verify AWS credentials locally without logging them. Test a minimal Lambda invocation early. Choose the local AWS route below if deployment access is unavailable.
- Inspect the [releases](https://github.com/Vonter/india-cpcb-aqi/releases), [schema](https://github.com/Vonter/india-cpcb-aqi/blob/main/DATA.md) and licence. Check file size, available disk and one Delhi sample before committing to a transfer. Pin the asset and hash. Start downloading while writing tests.

**Exit** — one readable sample, rights checklist and a tested AWS path. If data acquisition stalls, build the calculation on fixtures immediately and retry with a smaller winter slice from a permitted source. Keep any synthetic replay visibly labelled.

### Phase 1 — Trustworthy station panel • Saturday 09:00–11:00

1. Prefer the hourly concentration product. Target 1 November–31 December 2025 IST for a completed, reproducible winter sample. Optionally add a separately versioned Diwali 2026 slice if the archive covers it. Never imply the 2025 sample reproduces the 2026 article.
2. Inspect actual columns and distinct state/city labels. Allowlist Delhi NCT, excluding adjacent NCR cities. Select Station ID, station name, timestamp and PM2.5 in µg/m³. Preserve source metadata. Verify UTC and interval start/end semantics against a source example. Convert with Asia/Kolkata for display and date filtering. Avoid double conversion.
3. If using 15-minute records, establish the interval anchor first. Aggregate four distinct valid quarters per local hour, store counts and flag partial hours. Evaluate a three-quarter allowance separately. Never mix the two products within a pair.
4. Collapse exact duplicate keys. Quarantine conflicting duplicates, nonfinite values, negative concentrations and documented sentinels. Preserve zero and high readings unless provenance justifies exclusion. Flag long runs of repeated values for review. A constant series alone is insufficient grounds for deletion.
5. Materialize the hourly grid including entirely absent hours. Maintain observed, invalid and absent states separately. Track site renames, ID reuse and metadata conflicts. A site first seen mid-season may have opened recently. Describe absence relative to the comparison panel, not certified downtime.
6. Save compact rows keyed by UTC hour and station ID. Summarize per-hour counts, missing runs and exclusion reasons. Sort deterministically. Hash normalized output. Inspect ten rows against the input including a midnight boundary.

**Exit** — unique station-hour keys, explicit units, no inferred zeros, reproducible counts and a manifest. If a full winter is too large, ship seven contiguous days with documented boundaries.

### Phase 2 — Reliability evidence and exact turnover

- Run scripts.reliability on the pinned three-period, six-city archive. Filter a stable cohort using source presence. Keep the original Delhi panel available separately.
- Group repeated labels and count changing companion channels. Learn historical log-ratio relationships from February–March. Attach unusual peer edges and full-hour exclusion sensitivity to each episode. Present signals separately.
- Export episode, channel, graph, missingness and seasonal comparison evidence. Keep the observed and hypothetical panels separate. Validate the Alipur episode, Delhi graph and seven cross-policy reversals against the research notes. Record differences openly.

- Implement pure functions for set partition, means, contributions, classification and serialization. Use full precision internally and round only in the UI. Emit standard JSON without NaN.
- Test the golden fixture, entry-only, exit-only, unchanged panel, identical values, disjoint sets, completely missing hour, tied ranks, near-zero changes and insufficient overlap.
- Generate 1,000 seeded random station pairs. Assert conservation within 1e−8 µg/m³, contributor sums, permutation invariance and time reversal of D and W. Swapping hours must exchange and negate X and Y.
- Create deterministic text templates. Example wording for the fixture — “Among three continuing monitors, PM2.5 rose by 33.3 µg/m³. Two higher-reading sites were absent from the second hour. Coverage is too limited for a broader conclusion.”

**Exit** — tests pass and an exported table reproduces the summary independently. This is the minimum analytical product.

### Phase 3 — Historical audit and falsification • Saturday 14:00–15:30

First validate episode boundaries, shorter runs, low-variation controls and missing companion channels. Check sensitivity to peer support, seasonal shifts and the unresolved missingness-rate discrepancy. Run station/time-adjusted and leave-one-station-out comparisons. Blindly inject repeats into untouched segments to measure detection recall and delay. Do not label all natural flags as faults.

Scan every adjacent hourly pair, then separately every pair 24 hours apart. For each lag publish total possible pairs, empty hours, unsupported pairs, supported pairs, pairs with turnover, material reversals and median plus 95th percentile absolute T. Report reversal rates over supported pairs and over supported pairs with turnover. Use “unavailable” for zero denominators. Include counts behind percentages. Adjacent windows overlap, so avoid treating them as independent trials.

- Select the earliest supported reversal, or the supported pair with largest absolute turnover if none reverse. Label the selection rule. Include the earliest supported no-turnover example as a control where available.
- Inspect the top three cases manually against source rows. Confirm time alignment, stable IDs and no parsing errors. Compare selected pair aggregates with an independent SQL inner join.
- Run a controlled dropout on an initially complete pair. Hide the highest earlier readings at the second hour and compare against the unmasked panel. Add a reset button. Mark both the artificial intervention and the real source readings.
- Optional robustness check — recompute W after removing each continuing site in turn. Flag if the direction depends on one site. This is sensitivity analysis, not a confidence interval.

**Exit** — reports/scan.json, reports/examples.json and a readable summary with the exact source hash. No fabricated reversal or projected accuracy claim.

### Phase 4 — One-screen investigation • Saturday 15:30–18:00

Lead with the Alipur episode. Show the PM2.5 trace and time-aligned small multiples of changing companion channels. Open a peer edge to show its baseline support, residual and cutoff. Toggle exclusion with the observed series still visible. Keep the two-hour turnover comparison in a secondary view.

1. Load an example on first visit without sign-in. Persistent header shows Delhi, winter dates, archival or simulated mode, PM2.5 units and source link. Provide previous/next hour and two labelled time selectors.
2. Place “All reporting stations” and “Same stations” side by side with direction words, signed deltas, early and late means and sample sizes. Put limited-coverage warnings above both numbers.
3. Draw a zero-centered waterfall from W through X and Y to D. Make bars keyboard-selectable to filter the site table. Explain the arithmetic in one sentence per bar. Use labels and patterns alongside colour.
4. Show a station-by-hour availability grid for the surrounding day. Provide a sortable table with earlier and later values, membership, missing reason when known and signed contribution. Display absent values as dashes.
5. Enable “Simulate outage” on a complete example. Preserve original readings, recalculate from the visible mask and persist simulation status in exports. Show “Restore original” prominently. Keep the simulation separate from historical scan statistics.
6. Add “Copy evidence”, CSV and JSON downloads with timestamp, source, policy and limitations. Escape spreadsheet formula prefixes in text fields. Show explicit loading, failed request and empty states. Ignore stale responses after rapid selector changes.

**Exit** — a first-time viewer can name the matched trend, identify a missing station and export the calculation within 45 seconds. Test on a phone-sized viewport and by keyboard. If rushed, cut the heatmap and retain the table.

### Phase 5 — AWS execution • Saturday 18:00–20:00

- Add GET /episodes and GET /episodes/{id} over compact precomputed evidence. Compute observed and excluded means in Lambda for a selected hour. Check the response against offline arithmetic. Keep the cohort and timezone visible. Do not send the entire archive to the browser.
- Package the small normalized panel beside the [Python Lambda handler](https://docs.aws.amazon.com/lambda/latest/dg/python-handler.html). Load it once per warm process, keyed by hour. Keep the package small by limiting the demo period. If necessary, fetch a versioned object from private S3 with permission for that object only. No credentials in the client.
- Declare the function and HTTP API in SAM. Use an explicit region, minimal logging permissions, low request throttles and short log retention. Set a billing alert and inspect account credit terms. Log request ID, duration, build and dataset hashes. Avoid recording user information.
- Add POST /simulate for a bounded list of station IDs drawn only from the selected pair. Validate IDs, body size and timestamps. Never mutate the cached panel. Return the same audit schema plus mask and original result ID. Test repeated and concurrent requests for isolation.
- Run sam build, then [sam local start-api](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli-local-start-api.html) with Docker. Compare response bodies against Python fixtures. Deploy with sam deploy --guided when available. Host the compiled frontend on Amplify, set the API origin and restrict browser CORS to the site and local development origins.
- Smoke-test catalog, audit, simulation, reset and download from a signed-out browser. Confirm one request ID in logs. Show that invocation in the recording with account details cropped. Record latency from actual runs.
- **Fallback** — run the same endpoints through the open-source [AWS SAM CLI](https://github.com/aws/aws-sam-cli) locally and show the SAM template, local invocation and response in the video. The [event brief](https://www.wemakedevs.org/aws/winter) permits local AWS open-source builds. Label the execution mode accurately. Keep a cached example for connectivity failures, clearly marked as a recorded response.
- Document cleanup of the SAM stack, Amplify app, retained logs and any stored data after judging. Confirm costs and keep the submitted demo accessible.

**Exit** — an AWS-backed or AWS SAM-local request computes a fresh result on screen. A static screenshot of an AWS logo fails this gate.

### Phase 6 — Optional missing-value experiment • Sunday 09:00–11:00 hard stop

Only proceed after the primary workflow works. Skip this phase if ingestion, deployment or evidence checks remain unresolved. Preserve the exact audit unchanged, even when a model is available.

**Split.** For the planned 2025 slice, fit on Nov 1–30, tune on Dec 1–7, calibrate on Dec 8–14 and evaluate once on Dec 15–31, all IST. Keep outage blocks inside a split. If using the seven-day fallback, defer model claims. Freeze station roster and preprocessing from training. No future readings, centered windows, test-fitted correlations or naturally absent labels.

**Masks.** For each seed 11, 23 and 47, hide only known observations. Save the exact mask and evaluate every method on identical targets. Replay chronologically and remove masked values from all subsequent lag features until observations resume.

| Scenario | Construction | Why |
| --- | --- | --- |
| Scattered | Random 10% and 30% of observed cells | Basic recovery |
| Outage | Contiguous 3, 6 and 12 hour blocks at one station | Persistence decay |
| Shared disruption | Hide a training-correlated group for six hours | Loss of neighbour information |
| Peak-dependent | Hide the highest 20% of known values in selected hours | Stress test for selective loss. Only the evaluator sees the rank. |

**Methods.** Compare last valid observation within six hours, current median across visible peers and a weighted neighbour model. On training pairs with at least 100 shared hours, calculate Spearman correlation r and median offset b(i,j) = median(xi − xj). Keep up to five positively correlated peers per target. Estimate xi from the weighted mean of xj + b(i,j) using weights r² renormalized over currently visible peers. Require at least two peers. Otherwise abstain and record why. Never feed imputed values back as observed inputs.

**Uncertainty.** On calibration masks, take the empirical 90th percentile of absolute errors by outage length and available peer count. Require 100 examples per bin, back off to an explicitly labelled pooled estimate or abstain. Show the point estimate ± this radius with a zero floor. Report test coverage and width by scenario. Serial dependence and selective loss invalidate any blanket coverage guarantee. Calibrate aggregate errors directly if showing aggregate bands.

**Score.** Publish MAE, RMSE, signed bias, fraction answered, interval coverage and width. Compare on common answered targets and separately report abstentions. For initially complete fixed panels, measure aggregate absolute error and wrong-direction rate against the pre-mask observations, using the same deadband. Compare unfilled available means, common sites and reconstructed means. Report separately by scenario and outage length. A naturally missing record has no known ground truth.

**Promotion gate.** Only feature estimates if validation improves over the strongest simple baseline on both block MAE and aggregate direction error at comparable answer rates. Publish the frozen test results even when worse. If estimates are weak, keep the experiment in reports and demonstrate why the exact audit remains useful.

### Phase 7 — Release and submission • Sunday 11:00–21:00

| IST | Deliverable |
| --- | --- |
| 11:00–12:00 | Freeze features. Run tests, verify counts and data attribution, record the build hash. |
| 12:00–14:00 | Reproduce from a clean checkout. Check mobile layout, keyboard controls, link permissions, AWS logs, secrets and fallback. |
| 14:00–16:00 | Finish README, short write-up, screenshot, findings, known limitations and credits. |
| 16:00–18:00 | Record two takes with readable numbers. Caption and upload the better one. |
| 18:00–20:00 | Watch signed out, verify the repository and video, recheck official form and eligibility. |
| By 21:00 | Submit once through the event form. Save confirmation. Leave buffer before midnight. |

**Cut order if behind** — learned models, external feeds, map, animation, heatmap, extra dates, hosted frontend. Preserve reproducible data, the exact breakdown, a true control, a labelled outage replay, AWS execution, downloadable evidence and the video.

## 5. Verification and release contract

Planned Make targets for a clean checkout, in order.

~~~sh
make setup          # pinned Python and Node dependencies
make fixture-test   # no AWS account or external data needed
make prepare        # verify asset digest and build the panel
make scan           # regenerate every historical statistic
make test           # core, API, UI and source reconciliation checks
make local          # SAM API and Vite
make evaluate       # optional frozen reconstruction experiment
make build          # web assets and SAM package
make smoke          # chosen local or hosted endpoint
~~~

- [ ] Assert no duplicate station keys and reconcile valid, missing and excluded rows. Document any source revision since recording.
- [ ] Verify two-hour comparisons against independent arithmetic. Exact contribution totals survive permutations. Nulls remain null through UI and download.
- [ ] Confirm raw and simulated endpoints are isolated. A fresh historical request after simulation returns the original digest.
- [ ] Confirm site churn can produce either direction, and no turnover yields D = W. Demonstrate insufficient overlap and an empty hour.
- [ ] Check every filmed statistic against a versioned output. Report the number of tested pairs and the denominator for each percentage.
- [ ] Verify a new user can distinguish the monitored sample from all Delhi, and observed values from estimates.
- [ ] Record actual failures and timings. No prefilled benchmark results. Keep an independently runnable synthetic fixture.

## 6. Rules, data rights and judge-facing story

Checked against the [Winter Hacks overview](https://www.wemakedevs.org/aws/winter) and [event rulebook](https://www.wemakedevs.org/aws/winter/rules) on 18 December 2026. Recheck before submitting.

- Eligible participants are university students in India aged 18 or older. Register with WeMakeDevs, check in for Winter Hacks and verify university enrollment through AWS Builder Center. Verification is mandatory and can follow submission. One team per participant, one entry per team, one to four members.
- Event window begins 17 December 2026 at 08:00 IST and closes at midnight at the end of Sunday 20 December. Preserve genuine event-time history. Start fresh, credit permitted libraries and datasets, list AI tools used including Codex for research and planning, and stop project work at the deadline.
- Use AWS and visibly demonstrate its role. Begin on the Free Tier per the rules. Submit a public repository, short problem/build/AWS write-up and a public or unlisted YouTube video strictly under three minutes. Signed-out access is essential. A deployed link is helpful. There is no live judging call.
- [Archive licence and notices](https://github.com/Vonter/india-cpcb-aqi#license) identify ODbL 1.0 and CPCB rights in some contents. Review [ODbL terms](https://opendatacommons.org/licenses/odbl/1-0/) and source permissions before publishing. Credit CPCB and the archive in the app, exports, video and repository. Preserve notices, link the licence and offer any publicly used adapted database as required under ODbL. Separate database and code licensing. A download script alone may not satisfy adapted-database obligations. If contents rights remain unresolved, restrict the public build to cleared records or explicitly synthetic examples and narrow the claims accordingly.

### Video storyboard • target 2 minutes 45 seconds

| Time | Show | Judging criterion |
| --- | --- | --- |
| 0:00–0:20 | Show 164 identical Alipur readings. Ask why a completeness check passed. | Idea and impact |
| 0:20–0:50 | Inspect the four changing companion channels and the historical peer evidence. | Usability |
| 0:50–1:25 | Toggle Alipur exclusion. Explain why the changed mean is a sensitivity check. | Execution |
| 1:25–1:50 | Show the AWS invocation triggered by that action and matching request ID. | AWS integration |
| 1:50–2:20 | Show a control and the seasonal comparison under both completeness rules. | Credibility |
| 2:20–2:45 | Export evidence and read the revised sentence. End on the repository and demo link. | Clarity |

**Write-up template.** “We audited [N] pairs of winter hours across [S] Delhi monitors. [K] pairs had sufficient overlap. In [R] of those, switching to the same monitors changed the direction under our stated threshold. BlindSpot shows the station contributions behind each result. [AWS component] computes each audit. These are station-sample comparisons, subject to archive coverage and local variation.” Replace all placeholders with measured values or remove the sentence.

## 7. After the event

1. Reconcile CPCB and DPCC records where licensed. Match station identities, averaging intervals, units, timestamps, publication revisions and source lineage before treating disagreements as independent evidence.
2. Store retrieval-time snapshots to separate late publication from permanent gaps. Add source freshness and revision history before calling any workflow live.
3. Evaluate across cities and held-out winters. Compare GRIN, ImputeFormer and GiFlow on fixed masks with explicit future-data allowances, runtime and memory budgets. Report failure on extreme episodes as prominently as mean accuracy.
4. Test how often the audit changes a real editorial decision with journalists and researchers. Measure interpretation accuracy and time to a supported claim against an ordinary availability chart.

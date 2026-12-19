# Can BlindSpot reconstruct missing PM2.5 readings?

**Decision — keep estimates out of the dashboard.** The weighted model reduced station-level error during sustained outages. It failed the predeclared validation requirement for trend direction, and substantially underestimated selectively hidden peaks. The observed audit remains unchanged.

[Protocol](reconstruction-protocol.md) · [Full results by seed and scenario](reconstruction.json) · [Source and licensing](../data/README.md)

## What was held out

The input was Delhi’s strict four-quarter panel from CPCB via Vonter. Of 40 station IDs, 38 had at least 100 complete November hours. Site 5393 had three and site 6060 had none. The roster, offsets, peer weights and five disjoint groups of seven or eight sites were frozen from November alone. These groups assess sensitivity in smaller panels. They do not stand for all Delhi. Adjacent comparisons require complete observations across the group in both hours before masking.

The experiment uses December 1–7 for validation, December 8–14 for calibration and December 15–31 for the frozen test, IST. The 24,892 test predictions attempted cover 11,030 unique station-hours. Repeated trials, adjacent pairs and shared sites are dependent. The results describe these masks and periods. They are not independent replications or estimates of true sensor error.

Each method sees only current visible peers and past visible observations. Persistence uses the last actual value within six hours. The median uses every visible station. The weighted estimator uses up to five November neighbours with positive Spearman correlation and at least 100 shared training hours. It shifts by historical median differences, weights by squared correlation and requires two visible neighbours. No reconstructed value enters subsequent history.

## Validation decision

Across the three single-site block lengths, the weighted estimator answered 99.35% of validation targets. Persistence answered 81.78%, below the 95% comparison threshold. The weighted estimator beat the visible median on 1,216 shared targets, with MAE 23.64 versus 32.76 µg/m³.

Across 501 comparable changes, the same-station method misclassified 8.98%, compared with 11.38% for the weighted estimator. Both answered every eligible change. We classify changes as rising above +5, falling below −5 and inconclusive otherwise. A move into the deadband counts as a classification error if the original was directional. Strict opposite directions are reported separately in the JSON. **Both validation criteria were required.** No holdout result changes that decision.

## Frozen test

Errors below are MAE in µg/m³ on identical targets answered by all three methods. The final two columns refer to all weighted answers in each scenario. Coverage is the fraction of answered targets inside their nominal 90% intervals.

| Synthetic loss | Shared targets | Persistence | Median | Weighted | Weighted answered | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Random 10% | 4,128 | 25.22 | 52.75 | 38.28 | 4,138/4,152 | 88.52% |
| Random 30% | 11,671 | 30.64 | 52.38 | 39.03 | 11,732/12,453 | 90.02% |
| Single site 3h | 918 | 39.68 | 47.95 | 34.55 | 918/918 | 89.00% |
| Single site 6h | 1,026 | 63.31 | 54.90 | 38.80 | 1,044/1,044 | 83.52% |
| Single site 12h | 551 | 65.79 | 53.00 | 37.03 | 1,104/1,104 | 82.79% |
| Three related sites 6h | 3,072 | 59.60 | 47.35 | 35.60 | 3,105/3,132 | 89.37% |
| Highest fifth in selected hours | 1,827 | 40.37 | 103.51 | 70.90 | 1,838/2,089 | 75.68% |

**Sustained outages.** Across all 3,066 single-site block targets, the weighted model and median both answered 100%. Their respective MAEs were 36.57 and 51.29 µg/m³, a 28.7% reduction. Persistence answered only 81.38%, so its shared-target result omits many later outage hours. Across 1,157 affected complete-group comparisons, direction error was 10.11% for weighted reconstruction, 10.89% for same sites, 13.48% for median reconstruction and 15.90% for available means. This small improvement over same sites did not hold across validation and test.

**Selective loss.** When the highest fifth disappeared, weighted signed bias was −70.92 µg/m³ over 1,838 answered targets. Even the average interval width of 187.4 µg/m³ yielded only 75.68% coverage. Losing the highest peers deprives the estimator of evidence about the peak. Do not present such estimates as recovered measurements.

**Example interval.** In the six-hour block trial with seed 11, site_1429 at 07:00 IST on December 15 had four available fitted peers and a five-hour lag. The estimate was 351.47 ± 63.89 µg/m³, giving [287.58, 415.35] after rounding. The withheld observation was 389.50. This is one illustration, not a guarantee. Radii use calibration errors grouped by elapsed time and available fitted peers, with method-level fallback. No uncertainty band is inferred for aggregate changes.

## Reproduction and audit

Run `.venv/bin/python -m evaluation.reconstruct` from the repository root after Phase 1. This rewrites local experiment outputs. The code uses the standard library. It checks the normalized CSV hash against the manifest. Run `.venv/bin/python -m unittest discover -s tests -v` for leakage, mask, abstention and reconciliation checks.

- `reports/reconstruction.json` contains split boundaries, fitted roster groups, calibration radii, validation gate, per-method strata, per-seed test metrics and local file hashes. Under each scenario, `points` refers to station estimates and `changes` to adjacent-hour group changes. Both contain all-answer and common-target results. Bias is prediction minus recorded value. Rates are fractions.
- `data/processed/reconstruction/` contains ignored gzip JSON Lines files. Each mask record is [scenario, seed, ISO timestamp, station]. Neighbour rows map each site to [peer, squared correlation, offset] triples. Predictions include withheld values, estimates, intervals and abstention reasons. Changes identify the ending hour and zero-based group. Keep these station-level files local pending data rights review.
- Hashes and all test masks were verified against the source panel. Weighted estimates were independently recalculated from saved weights and visible values. Masking only known values cannot establish what was missing in real outages. A plausible published value may itself be suspect, including during repeated-channel episodes.

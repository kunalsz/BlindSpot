# Phase 3 | How reliable are the signals?

Rebuild with `.venv/bin/python -m evaluation.scan` after fetching the archive. Results use local IST labels. Credit goes to CPCB and [Vonter's dataset](https://github.com/Vonter/india-cpcb-aqi). The source SHA-256 is `b59ef7eea21e6a0660de714931dd2e203a106e811e39ecb9915c090f87457bae`. See [publication conditions](../README.md#source-and-publication-checklist) before distributing generated evidence.

## Can a full channel still deserve review?

The Alipur episode has 164 identical PM2.5 labels while other channels vary. No independent fault labels exist in this archive. The following controlled tests measure detection of exact repetitions only.

Run the production episode SQL on shuffled Delhi winter windows (seed 2025), hiding truth and all companion measurements. Start with disjoint eight-hour windows of 32 distinct valid readings. Preserve each first injected value and copy it forward. Reserve the 100 smallest-range eligible windows untouched. No short run (50 each of 8 and 11 labels) or reserved control triggered. All 150 qualifying injections (50 each of 12, 16 and 24 labels) were recovered with exact boundaries. Prefix replay confirmed detection on label 12, 165 minutes after the first label, representing three hours of measurements. This excludes ingestion delay.

These controls deliberately exclude existing plateaus. Zero alerts here cannot estimate field specificity. Small variations, quantization, real steady conditions and publication gaps need separate evaluation. Missing companion channels provide no corroboration.

## Why the missingness numbers differed

The original implementation allowed one valid quarter in a peer hour. Requiring three recovers the investigation’s six Delhi winter rates. Classify each target using the median of **other** sites with at least three valid quarters. Require three peers, and use the city-season 80th percentile as the high threshold (Delhi winter 282.567 µg/m³). Count every missing quarter at the target, including absent rows.

| Peer minimum | Lower 80% missing | Top 20% missing | Gap in percentage points |
| --- | ---: | ---: | ---: |
| 1 | 4.46% | 6.04% | 1.58 |
| 3 | 4.47% | 5.97% | 1.50 |
| 4 | 4.48% | 5.93% | 1.45 |

Equally weighting 936 station × clock-hour strata gives +1.56 points. Within-stratum regression weights by exposure variation and gives +1.70. Excluding each target's outcomes while keeping the exposure proxy fixed gives +1.19 to +1.63. Circular day-block bootstrap intervals (3,000 draws, fixed split, seed 2025) are +0.63 to +2.23 for three-day blocks and +0.56 to +2.30 for seven-day blocks. The association is specific to this Delhi window and cannot identify the absent concentrations or their cause.

## Does station divergence depend on the baseline?

For Delhi, raising required shared February–March hours from 700 to 1,200 reduces the graph from 227 to 193 evaluated edges. Winter exceedances fall from 5,075/310,062 to 3,451/264,455. Summer changes from 5,755/289,785 to 4,934/250,445. Edge selection matters. Seasonal changes and shared stations prevent interpreting these rates as independent fault probabilities.

## Does a different panel change the headline?

[scan.json](scan.json) contains 48 scans across six cities, two seasons, two completeness policies and two lags. Every hour is represented. Unsupported includes empty endpoints, fewer than five common stations or overlap below 0.50. Material reversals require both absolute changes above 5 µg/m³. Percentiles include pairs without turnover. Rates are descriptive because windows overlap.

| Delhi winter | Supported / possible | Changed panel | Reversals | Median absolute turnover | P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Four quarters, 1h | 1459 / 1463 | 1167 | 10 | 1.27 | 10.32 |
| Four quarters, 24h | 1437 / 1440 | 1375 | 2 | 1.96 | 9.00 |
| Three quarters, 1h | 1463 / 1463 | 913 | 0 | 0.49 | 5.79 |
| Three quarters, 24h | 1440 / 1440 | 1265 | 0 | 1.28 | 7.05 |

The ten strict hourly reversals represent 0.69% of supported comparisons and 0.86% of changed panels. All disappear under the relaxed rule. Lead with the repeated-channel evidence rather than generalizing from a single reversal.

**Source review.** Generated examples.json includes the earliest reversal, earliest unchanged roster, three largest absolute turnover cases per lag and leave-one-site sensitivity. Independent SQL re-averages raw quarters and inner-joins shared sites. The largest hourly cases are December 20 at 04:00 and 05:00 IST and November 12 at 05:00. DTU enters then exits with a 685 mean between partial hours. IHBAS enters at 68.475 after a partial hour. For the daily comparisons, R K Puram moved from 199.5 to 558 on December 30–31 at 06:00. IHBAS dropped from the eligible panel November 12–13 at 08:00 and 09:00 with one and four missing labels respectively.

**Local experiment.** Open reports/replay.html after generation. No strict winter hour had all 39 Delhi stations. Use the earliest adjacent pair with the largest complete shared roster (38 sites, November 9 at midnight). Simulating the removal of the seven highest earlier sites at the second hour changes +18.29 to −2.07 µg/m³. This falls inside the deadband and is not a material reversal. Reset restores all observations. The simulation is excluded from historical counts.

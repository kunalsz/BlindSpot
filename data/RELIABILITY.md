# Reading the evidence

All files below are generated locally in `data/processed/reliability/`. Times are IST label times, concentration units are µg/m³ and the archive and publication conditions in [the data guide](README.md) apply. This is retrospective screening. Neither a physical fault nor the true concentration during a gap can be established from this archive.

## Start with Alipur

Find site_5024 in episodes.json at 2025-11-19 00:30. The final repeated label is 2025-11-20 17:15. At 15 minutes per label this is 41 hours. Inspect channels.csv for the original values. PM2.5 stays at 161 while PM10, NO₂, temperature and humidity show 38, 142, 78 and 46 distinct non-null readings. Distinct counts describe published channels without certifying their validity.

Only 40 whole clock hours fit inside the run. In 33, one or more historically related stations diverged. Across those 40 full hours the other complete stations' median ranges from 154.50 to 352.46. The largest absolute change in the sample mean when omitting Alipur is 5.45. Omission changes the reporting panel. It supplies no estimate of a replacement value.

## Trace a result

- **cohort.csv** identifies 107 stations from 1,904,767 source rows across three periods in 2025. Require a source row in at least 90% of the 1,464 hours in each of April–May and November–December, regardless of measured value. This leaves 39 Delhi stations versus 40 in Phase 1. The retrospective selection uses both periods and would need to change for real-time evaluation.
- **episodes.json** groups at least 12 identical consecutive valid quarter-hour labels. Gaps break runs. Season boundaries truncate them. A review marked “multiple signals” requires a changing companion channel and at least one unusual historical edge during a fully covered hour. These signals may be dependent. This label is a triage rule, without a calibrated probability.
- **edges.csv** fits complete February–March hourly pairs within each city. Require at least 700 paired hours and Pearson r ≥ 0.80. Center log(1+x) − log(1+y) at its historical median. **unusual.csv** contains each later pair-hour whose absolute centered residual exceeds that edge’s historical 99th percentile. Local emissions and seasonal shifts are possible explanations. Multiple edges may describe one event.
- **summary.json** includes both seasonal cohorts, counts, missingness strata, graph diagnostics and turnover sensitivity. For each site-hour use the median of other stations’ hourly means with at least three valid quarters. Require at least three peers. At Delhi winter’s 80th percentile (282.567 µg/m³), missingness rises from 4.47% to 5.97%. See [Phase 3](../reports/README.md) for peer sensitivity, adjustment and bootstrap details.
- **Adjacent-hour comparisons** require five common stations and intersection/union ≥ 0.50. Compare available change with matched change under four- and three-quarter policies. Count opposite signs only when both absolute changes exceed 5. Relative turnover divides absolute turnover by the earlier available mean when positive. The shared reversal list records the ending IST hour and whether the available mean rose. Delhi has 81 strict winter cases with absolute turnover ≥10 among 1,459 supported pairs. Ten strict reversals disappear with the relaxed policy. Seven winter reversals retain their direction under both rules across Bengaluru (3) and Lucknow (4).

No imputed observations enter any calculation. Do not interpret these station-panel means as official AQI or generalize the Delhi association across cities.

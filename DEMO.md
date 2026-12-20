# BlindSpot demo guide

## Run the historical walkthrough

Follow the [local setup](README.md#run-locally) to build the historical dataset and start the dashboard. The [Reconstruction lab](README.md#development) is optional.

Open [Morning review on localhost](http://127.0.0.1:8040/#review).

For the deployed version, use the [signed bridge](OPERATIONS.md#iam-protected-cloud-dashboard) and open [Morning review on this computer](http://127.0.0.1:8046/#review). Live evidence is private. Localhost links only work for the person running the server.

## Follow one analyst’s decision

1. **Morning review.** Before a Delhi winter bulletin, check whether the reporting sample changed. Use the 3 November 2025 archive. The displayed hours are label-time groups.
2. **Compare the same stations.** Read both signs aloud. The reporting sample rose 5.47 µg/m³. The same 29 stations fell 6.32 µg/m³. Neither sample establishes Delhi-wide exposure.
3. **Explain the reversal.** Five departures add 11.90 µg/m³ and one arrival subtracts 0.11 µg/m³. The combined 11.79 shift explains the difference. Inspect station contributions for the full accounting.
4. **Test a dropout.** A separate 9 November control starts with 38 shared sites. Hide the seven highest later readings. The sample changes by −2.07 and the remaining shared sites by +16.64 µg/m³. The dip falls inside the ±5 threshold. Restore the seven readings to recover +18.29 for both.
5. **Replay.** Choose Alipur and press Play. At 03:15 IST on 19 November the twelfth identical quarter-hour reading opens a review. Show the other measurements. The preceding Alipur control window has no alert.
6. **Live.** On the signed dashboard, expand **How AWS runs this check**. Show the poll cutoff, Lambda request ID and actual assessed count. Select a recent incident and review the briefing, aligned readings and downloadable evidence. When no incident is available, show coverage instead. The archived replay remains reproducible.
7. **The decision.** Qualify the morning trend in the bulletin and check the station logs before excluding data. The original observations stay intact.

## Verification

Run `.venv/bin/python -m unittest discover -s tests`. Some checks skip without generated evidence. The standard-library tests can also run before downloading the archive. Run `node --check web/app.js` if Node is available. For the AWS demo, verify unsigned requests are rejected and keep the signed bridge bound to loopback. Never include session credentials, raw downloads or account details in a public submission.

See the [short write-up](SUBMISSION.md) and [data provenance](data/README.md).

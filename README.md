# BlindSpot

[Open the dashboard](https://siqaqgpgx5.execute-api.ap-south-1.amazonaws.com/#review) · [Live Delhi monitor](https://siqaqgpgx5.execute-api.ap-south-1.amazonaws.com/#live)

BlindSpot helps air-quality analysts check whether a change in average PM2.5 reflects changing readings or a change in which stations reported. It also flags repeated and delayed measurements for investigation before a bulletin goes out.

## Why station coverage matters

In Delhi on 3 November 2025, the average moved in opposite directions depending on which stations were included.

| Stations compared from 04:00 to 05:00 IST | Change in mean PM2.5 |
| --- | ---: |
| All stations reporting each hour (34 → 30) | +5.47 µg/m³ |
| The same 29 stations in both hours | −6.32 µg/m³ |

Five stations appeared only in the first hour and one appeared only in the second. That change in coverage accounts for the **11.79 µg/m³** difference. BlindSpot shows each station’s contribution and leaves missing readings blank. Both averages describe the reporting stations. Neither measures citywide exposure.

## What you can do

- **Audit a trend.** Compare two Delhi winter hours, inspect arrivals and departures, and simulate a station outage without changing the source data.
- **Investigate a station.** Explore 355 historical episodes across 107 stations in six cities. Replay repeated readings and compare them with historically similar stations and other measurements.
- **Monitor Delhi live.** The optional AWS deployment checks OpenAQ every 15 minutes. Review delayed or repeated readings, inspect the evidence and export an analyst briefing. A flag warrants investigation before attributing a fault to a sensor.

## Run locally

The historical dashboard runs without AWS credentials or an OpenAQ key. Use Python 3.11, [uv](https://docs.astral.sh/uv/) and curl. The first run downloads a 468 MB archive and needs about 1 GB of free space for assembly, plus room for processed data.

From the repository root on macOS or Linux, install DuckDB and build the local dataset.

```bash
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python duckdb==2.0.1
.venv/bin/python scripts/fetch.py
.venv/bin/python -m scripts.prepare
.venv/bin/python -m scripts.reliability
.venv/bin/python -m evaluation.scan
```

Start the dashboard with the following command. This is the only step needed on subsequent runs.

```bash
.venv/bin/python -m scripts.dashboard
```

Open [Morning review](http://127.0.0.1:8040/#review) to reproduce the Delhi example. Follow the [walkthrough](DEMO.md) to simulate an outage and replay a station alert. Press Ctrl+C to stop the server.

## Development

Run the test suite from the repository root. Some tests require the generated dataset.

```bash
.venv/bin/python -m unittest discover -s tests
```

To enable the optional **Reconstruction lab**, run `.venv/bin/python -m evaluation.reconstruct` after setup and restart the dashboard. The lab compares estimates with held-out observations. The trend audit uses observed values only.

## Documentation

- [AWS setup, live monitoring and API reference](OPERATIONS.md)
- [Data preparation and station coverage](data/README.md)
- [Detection rules and evidence](data/RELIABILITY.md)
- [Historical validation](reports/README.md) and [reconstruction results](reports/reconstruction.md)

## Data sources

Historical CPCB observations come from [Vonter’s India air-quality archive](https://github.com/Vonter/india-cpcb-aqi). Live readings come through [OpenAQ](https://openaq.org/). Map data comes from [Natural Earth](https://www.naturalearthdata.com/).

The archive uses the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and identifies separate CPCB rights in some contents. Keep raw and processed measurements out of Git. Check source permissions and attribution requirements before distributing data or exports.

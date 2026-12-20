# BlindSpot | Can Delhi trust this morning’s pollution trend?

A Delhi air-quality analyst is preparing a winter bulletin. The average PM2.5 concentration has risen. Did the same places get worse, or did the stations behind the average change?

BlindSpot checks both. In the Delhi archive for 3 November 2025, the reporting sample rose by 5.47 µg/m³ between the hours labelled 04:00 and 05:00 IST. Across the 29 stations present in both hours, the mean fell by 6.32 µg/m³. Five locations left the comparison and one joined. The change in coverage explains the 11.79 µg/m³ gap between the trends. An analyst can inspect each contribution before choosing how to describe the result.

The dashboard also flags repeated or delayed readings, checks companion channels, compares nearby and historically related stations, and generates a briefing with source references. It leaves missing readings blank and distinguishes simulated outages from recorded observations. A flag warrants investigation. It cannot diagnose equipment failure or establish population exposure.

In AWS Mumbai, EventBridge Scheduler triggers a Lambda poll every 15 minutes. S3 preserves the source polls, DynamoDB tracks incidents, and a second Lambda serves the dashboard through a public API Gateway endpoint. Secrets Manager holds the OpenAQ key. CloudWatch records execution and monitors failures. The repository includes an offline historical workflow after the initial data download.

**Credits and disclosure.** CPCB observations come through [OpenAQ](https://openaq.org/) and [Vonter’s historical archive](https://github.com/Vonter/india-cpcb-aqi) ([ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), with separate rights in individual contents). Map data comes from [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/). Codex assisted with coding, testing, deployment. Amazon Polly generated the narration.

# Controlled API outage — incident exercise postmortem

Date: 2026-12-17 UTC  
Status: resolved in both disposable CI exercises  
Classification: planned failure injection, not a production incident  
Application revision: dc6b53e7bb75a220c25933a0ddd680a2b3f5b1c9

## Summary and impact
Two independent GitHub Actions runs intentionally stopped the single Spring Boot API container after verifying application health, authorization, metrics, Grafana provisioning, trace ingestion and request telemetry. Both detected the failed scrape, fired the configured alert, delivered it to local Alertmanager, restarted the API, retrieved the previously stored synthetic verification record and observed alert resolution. Both runs completed all 13 recorded checks successfully. No customer traffic or AWS resources were involved. The number of failed business requests during the outage was not measured; no production impact, downtime percentage, or data-loss guarantee is inferred.

## Evidence
- [Runtime build 1](https://github.com/Jreddysdev/sre-observability-lab/actions/runs/49995819559), [recorded JSON](../evidence/runtime-49995819559.json).
- [Runtime build 2](https://github.com/Jreddysdev/sre-observability-lab/actions/runs/49995844608), [recorded JSON](../evidence/runtime-49995844608.json).
- [Configuration validation build 5](https://github.com/Jreddysdev/sre-observability-lab/actions/runs/49995844513).
- JSON is extracted from the actual workflow job logs, not reconstructed measurements. Both workflows also uploaded evidence artifacts.

## Timeline (UTC, rounded to milliseconds)
| Event | Build 1 | Build 2 |
|---|---|---|
| Stop requested | 06:55:57.464 | 06:55:52.915 |
| Stop completed | 06:55:57.961 | 06:55:53.627 |
| Failed scrape observed | 06:55:59.964 | 06:55:59.633 |
| Alert firing observed | 06:58:06.063 | 06:58:07.730 |
| Alertmanager receipt observed | 06:58:06.065 | 06:58:07.732 |
| Restart requested | 06:58:06.065 | 06:58:07.732 |
| Successful business read | 06:58:14.809 | 06:58:14.696 |
| Scrape recovered | 06:58:14.812 | 06:58:28.711 |
| Alert resolved | 06:58:22.819 | 06:58:36.718 |

## Measured durations (seconds)
| Metric | Build 1 | Build 2 | Arithmetic mean |
|---|---:|---:|---:|
| Stop request to failed scrape | 2.50 | 6.72 | 4.61 |
| Stop request to firing alert | 128.60 | 134.82 | 131.71 |
| Stop request to Alertmanager receipt | 128.60 | 134.82 | 131.71 |
| Restart request to successful business read | 8.75 | 6.97 | 7.86 |
| Restart request to alert resolution | 16.75 | 28.99 | 22.87 |
| Stop request to alert resolution | 145.36 | 163.80 | 154.58 |

## Cause and contributing conditions
The initiating cause was an intentional Compose stop command, not an unexpected defect. The single API replica provides no failover in this lab. The 15-second scrape/evaluation intervals, two-minute alert hold and two-second test polling contribute to detection timing. Restart was deliberately delayed until alert receipt. These two observations are not production MTTD/MTTR or a statistically representative reliability estimate.

## Telemetry evidence
Both runs observed HTTP 401 without a token, 403 with WRITER and 200 with MONITOR at the metrics endpoint. Authenticated scrapes, Grafana dashboard API, nonzero request-rate recording rule and latency histogram checks passed. Jaeger returned correlated credit-verification traces: build 1 ab25c654c65d49d1bc98c48f92e5931e; build 2 550de5b0d1d14193a2e4ed019570e1e4. The trace checks establish ingestion and correlation, not full database or Kafka span coverage. Grafana API access does not prove every panel renders correctly.

## Follow-up actions
- Add continuous synthetic business probes during failure to measure user-visible unavailability independently of scrape health.
- Add token-expiry and rotation exercise; separate authentication-related scrape failure from service failure.
- Exercise database and broker faults, including outbox backlog and recovery.
- Validate end-to-end trace spans and dashboard panel rendering.
- Add repeated trials and preserve evidence; consider multi-replica failover before making availability claims.

No corrective implementation change was required for these successful runs. No 30-day SLO compliance, external notification delivery, or production reliability claim is made.

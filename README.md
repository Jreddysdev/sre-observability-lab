# SRE Observability Lab

Local reliability engineering lab for the [Credit Verification Platform](https://github.com/Jreddysdev/credit-verification-platform). Prometheus collects authenticated application metrics, Grafana displays service indicators, Alertmanager groups local alerts, and an OpenTelemetry Collector forwards HTTP traces to Jaeger.

## Evidence at a glance

Two controlled API outage exercises passed 13 checks each. Mean scrape detection: 4.61 s; mean alert firing: 131.71 s; mean business recovery after restart: 7.86 s. See the [incident postmortem](postmortems/2026-12-17-controlled-api-outage.md). These are two lab observations, not production MTTD/MTTR.

## Run locally
Clone both repositories into sibling directories. In the application directory, export a disposable POSTGRES_PASSWORD and a random JWT_SECRET (at least 32 bytes). Start the application with the stable Compose project name and tracing enabled:

```bash
export TRACE_SAMPLE_RATE=1.0
export OTLP_TRACING_ENDPOINT=http://collector:4318/v1/traces
docker compose -p verification --profile fullstack up -d --build
```

In the same shell, change into the SRE repository. Generate a short-lived MONITOR token with the same JWT_SECRET:

```bash
mkdir -p secrets
umask 077
python3 ../credit-verification-platform/scripts/dev-token.py MONITOR > secrets/monitor.jwt
chmod 755 secrets
chmod 644 secrets/monitor.jwt
export GRAFANA_ADMIN_PASSWORD=$(openssl rand -hex 24)
docker compose up -d
```

The token is a local disposable credential, mounted read-only and readable by the Prometheus container user. Keep the directory on a trusted local machine; never commit it. Rotate the token before its 15-minute expiry, by writing a temporary file in secrets and renaming it over monitor.jwt. Prometheus reads the credentials file for requests. Production should use a dedicated rotating workload identity and TLS.

Open Prometheus at http://127.0.0.1:9090, Grafana at http://127.0.0.1:3000 (admin and the configured password), Alertmanager at http://127.0.0.1:9093 and Jaeger at http://127.0.0.1:16686. Generate authenticated business traffic using the application dashboard or its k6 script. Tracing sampling is 100% only for this exercise; default application sampling is zero.

## SLI and SLO definitions
- Availability SLI: 2xx responses divided by 2xx plus 5xx responses on verification routes. 4xx responses, including expected authentication and conflict responses, are excluded. This is a server-side request SLI, not a complete user journey measure.
- Availability SLO: 99.9% over a rolling 30 days. Error budget = 0.1% of eligible requests; remaining ratio = 1 - observed 5xx ratio / 0.001. Negative means exceeded budget. Missing traffic is not a successful SLI; a short lab run cannot demonstrate 30-day compliance.
- Latency indicator: histogram-derived p95 over 5 minutes, target below 500 ms. This is a lab target, not a separate percentile-based availability guarantee.
- Fast burn: 5m and 1h error ratios above 14.4 times the budget. Scrape failure and sustained high latency are separate alerts. Alertmanager has a local receiver only; no external pages are sent.

## Controlled incident exercise
With the application running, stop its API container using docker compose -p verification --profile fullstack stop api from the application repository. After two minutes plus evaluation delay, inspect the scrape alert in Prometheus and Alertmanager. Restart the API, confirm successful scrapes and perform a synthetic authenticated request. Record actual timestamps and observations using the runbooks. A separate exercise is allowing the monitoring token to expire and diagnosing a 401 scrape failure without treating it as a confirmed application outage.

## Validation
CI checks Prometheus configuration, rule tests, collector configuration, Compose and dashboard JSON. Runtime scraping, trace ingestion, dashboard provisioning and controlled incidents passed the separate runtime workflow; full visual dashboard rendering is not verified. No AWS resources are created. Stop the monitoring stack before stopping the application network.

## Automated runtime incident evidence
The Observability runtime workflow checks out the application at a fixed commit and starts both stacks on a disposable GitHub runner. It verifies 401/403/200 metrics authorization, a successful authenticated scrape, provisioned Grafana dashboard, a trace correlated by explicit trace ID in Jaeger, request SLI and latency data, then stops and restarts the API. It captures UTC timestamps and monotonic elapsed seconds from stop request to scrape failure, firing alert and Alertmanager receipt, and from restart request to business recovery and alert resolution. The JSON artifact and workflow logs are the evidence; results are not claimed until observed. These timings include polling and command overhead and are not production MTTD/MTTR statistics. No AWS resources are involved.

## Verified runtime results (2026-12-17 UTC)
Runtime builds [#1](https://github.com/Jreddysdev/sre-observability-lab/actions/runs/49995819559) and [#2](https://github.com/Jreddysdev/sre-observability-lab/actions/runs/49995844608) each passed 13 recorded checks. Failed scrape detection took 2.50 and 6.72 seconds; alert firing took 128.60 and 134.82 seconds; authenticated business recovery after restart took 8.75 and 6.97 seconds. See the [postmortem](postmortems/2026-12-17-controlled-api-outage.md) and [evidence](evidence/) for full measurements and limitations. These are controlled local exercises, not production statistics.

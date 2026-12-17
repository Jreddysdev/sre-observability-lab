# High API latency

Trigger: p95 above 500 ms with traffic for five minutes. Check request rate and histogram, then inspect JVM, database connection pool, slow queries and traces. Compare with the known local k6 benchmark only under comparable workload. Reduce load or roll back the suspected change. Confirm p95 recovery and document evidence.

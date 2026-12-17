# Rapid error-budget burn

Trigger: both 5-minute and 1-hour error ratios exceed 14.4 times the 0.1% budget for two minutes. This is a lab fast-burn policy.

Check request volume, route-specific 5xx, database health and recent changes. Correlate request traces in Jaeger. Pause risky changes, restore known-good configuration, and verify successful synthetic requests. Inspect pending outbox records independently. An empty or missing denominator means no usable SLI, not perfect availability. Record measured impact and residual budget.

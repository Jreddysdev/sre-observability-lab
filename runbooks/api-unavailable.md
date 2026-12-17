# Verification API unavailable

Trigger: Prometheus up equals zero for two minutes. This is scrape failure, not proof of user-facing outage.

1. Check Prometheus target error; distinguish HTTP 401/403, DNS, connection and timeout.
2. Verify MONITOR token expiry and role; rotate token without printing it in logs.
3. Check API health, container status and recent application logs.
4. If the API is down, restore the known-good configuration or restart the local lab service.
5. Confirm successful scrapes and a synthetic authenticated read before closing.

Record actual timestamps, impact, evidence, mitigation and follow-up. Never use this exercise to claim a production incident.

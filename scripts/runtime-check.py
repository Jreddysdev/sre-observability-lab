import base64
import datetime
import json
import os
import pathlib
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

APP = pathlib.Path(os.environ.get("APP_DIR", "../credit-verification-platform")).resolve()
OUT = pathlib.Path("runtime-results.json")
result = {"application_commit": subprocess.check_output(["git", "-C", str(APP), "rev-parse", "HEAD"], text=True).strip(), "checks": {}, "incident": {}}
def save():
    OUT.write_text(json.dumps(result, indent=2) + "\n")
def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
def request(url, token=None, data=None, headers=None):
    h = dict(headers or {})
    if token:
        h["Authorization"] = "Bearer " + token
    if data is not None:
        h["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h), timeout=5) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
def get(url, **kwargs):
    code, body = request(url, **kwargs)
    if code != 200:
        raise RuntimeError(f"HTTP {code} from {url}")
    return json.loads(body)
def wait(name, predicate, seconds=90):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                result["checks"][name] = {"passed": True, "at": stamp()}
                save()
                return value
        except (OSError, ValueError, RuntimeError):
            pass
        time.sleep(2)
    raise RuntimeError("Timeout: " + name)
def token(role):
    return subprocess.check_output(["python3", str(APP / "scripts/dev-token.py"), role], text=True).strip()
def query(q):
    return get("http://127.0.0.1:9090/api/v1/query?" + urllib.parse.urlencode({"query": q}))["data"]["result"]
def up(v):
    return any(float(x["value"][1]) == v for x in query('up{job="credit-verification"}'))
def firing():
    return any(x["labels"].get("alertname") == "VerificationApiUnavailable" and x["state"] == "firing" for x in get("http://127.0.0.1:9090/api/v1/alerts")["data"]["alerts"])
def delivered():
    return any(x["labels"].get("alertname") == "VerificationApiUnavailable" for x in get("http://127.0.0.1:9093/api/v2/alerts"))
def compose(*args):
    subprocess.run(["docker", "compose", "-p", "verification", "--profile", "fullstack", *args], cwd=APP, check=True)
api = "http://127.0.0.1:8080"
ref = "DEMO-" + uuid.uuid4().hex[:16].upper()
try:
    monitor, writer = token("MONITOR"), token("WRITER")
    wait("api_healthy", lambda: get(api + "/actuator/health")["status"] == "UP", 120)
    assert request(api + "/actuator/prometheus")[0] == 401
    assert request(api + "/actuator/prometheus", writer)[0] == 403
    code, metrics = request(api + "/actuator/prometheus", monitor)
    assert code == 200 and "jvm_" in metrics
    result["checks"]["metrics_role_isolation"] = {"passed": True, "anonymous": 401, "writer": 403, "monitor": 200}
    save()
    wait("authenticated_scrape", lambda: up(1))
    auth = "Basic " + base64.b64encode(("admin:" + os.environ["GRAFANA_ADMIN_PASSWORD"]).encode()).decode()
    wait("grafana_dashboard", lambda: get("http://127.0.0.1:3000/api/dashboards/uid/verification-sre", headers={"Authorization": auth})["dashboard"]["uid"] == "verification-sre")
    trace = uuid.uuid4().hex
    assert request(api + "/api/verifications", writer, {"reference": ref, "documentPresent": True}, {"traceparent": "00-" + trace + "-0123456789abcdef-01"})[0] == 200
    wait("jaeger_trace", lambda: any(t["traceID"] == trace and any(p.get("serviceName") == "credit-verification" for p in t["processes"].values()) for t in get("http://127.0.0.1:16686/api/traces/" + trace)["data"]), 120)
    result["trace_id"] = trace
    save()
    for _ in range(12):
        assert request(api + "/api/verifications/" + ref, writer)[0] == 200
        time.sleep(3)
    wait("request_sli", lambda: any(float(x["value"][1]) > 0 for x in query("verification:http_requests:rate5m")))
    wait("latency_histogram", lambda: any(float(x["value"][1]) >= 0 for x in query("verification:latency:p95_seconds")))
    incident = result["incident"]
    assert not firing()
    incident["stop_requested_at"] = stamp()
    start = time.monotonic()
    compose("stop", "api")
    incident["stop_completed_at"] = stamp()
    wait("scrape_down", lambda: up(0), 60)
    incident["scrape_detection_seconds"] = round(time.monotonic() - start, 2)
    wait("alert_firing", firing, 210)
    incident["alert_detection_seconds"] = round(time.monotonic() - start, 2)
    wait("alertmanager_received", delivered, 60)
    incident["alert_delivery_seconds"] = round(time.monotonic() - start, 2)
    incident["restart_requested_at"] = stamp()
    restart = time.monotonic()
    compose("start", "api")
    wait("business_recovered", lambda: request(api + "/api/verifications/" + ref, writer)[0] == 200, 120)
    incident["business_recovery_seconds"] = round(time.monotonic() - restart, 2)
    wait("scrape_recovered", lambda: up(1), 90)
    wait("alert_resolved", lambda: not firing(), 90)
    incident["alert_recovery_seconds"] = round(time.monotonic() - restart, 2)
    incident["exercise_elapsed_seconds"] = round(time.monotonic() - start, 2)
    result["status"] = "passed"
except Exception as e:
    result["status"] = "failed"
    result["error"] = str(e)
    raise
finally:
    save()
    print(json.dumps(result, indent=2))

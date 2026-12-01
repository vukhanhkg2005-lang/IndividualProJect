"""Measure the actual event-to-HITL JSON response over loopback with SQLite writes."""
import http.client
import json
import math
import platform
import statistics
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.server import serve


def run(count=35):
    runtimes = []
    failures = []
    with tempfile.TemporaryDirectory(dir=ROOT / ".local") as tmp:
        with serve(0, Path(tmp) / "metrics.sqlite3") as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for i in range(count + 3):
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=8)
                    headers = {"Content-Type": "application/json"}
                    try:
                        conn.request("POST", "/api/trips", '{"soc":58,"weather":"dry"}', headers)
                        response = conn.getresponse()
                        cookie = response.getheader("Set-Cookie").split(";", 1)[0]
                        created = json.load(response)
                        assert response.status == 201 and created["active"]["stops"]
                        stop = created["active"]["stops"][0]["id"]
                        headers["Cookie"] = cookie
                        start = time.perf_counter_ns()
                        conn.request("POST", "/api/trips/" + created["id"] + "/event",
                                     '{"revision":1,"kind":"full"}', headers)
                        response = conn.getresponse()
                        event = json.load(response)
                        duration = (time.perf_counter_ns() - start) / 1e6
                        assert response.status == 200 and event["state"] == "pending" and event["active"] is None
                        assert stop not in {s["id"] for s in event["proposal"]["stops"]}
                        assert all(l["arrival_soc"] >= 10 for l in event["proposal"]["legs"])
                        if i >= 3:
                            runtimes.append(duration)
                    except Exception as exc:
                        failures.append({"run": i, "error": type(exc).__name__})
                    finally:
                        conn.close()
            finally:
                server.shutdown()
                thread.join()
    ordered = sorted(runtimes)
    report = dict(scenario="58% dry, first stop full", scope="loopback POST event through parsed HITL JSON; includes SQLite commit; excludes UI polling and rendering",
                  python=platform.python_version(), os=platform.system(), warmups=3, requests=count,
                  successful=len(ordered), failures=failures)
    if ordered:
        report.update(p50_ms=round(statistics.median(ordered), 2), p95_ms=round(ordered[math.ceil(.95*len(ordered))-1], 2),
                      min_ms=round(ordered[0], 2), max_ms=round(ordered[-1], 2))
    return report


if __name__ == "__main__":
    (ROOT / ".local").mkdir(exist_ok=True)
    result = run()
    print(json.dumps(result, indent=2))
    (ROOT / "eval/http-results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    sys.exit(bool(result["failures"]))

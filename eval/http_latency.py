"""Measure the actual event-to-HITL JSON response over loopback with SQLite writes."""
import http.client
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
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


def percentile95(samples):
    return sorted(samples)[math.ceil(.95 * len(samples)) - 1] if samples else None


def run_gate_http(count=60):
    """Measure actual loopback planning/replanning and schedule 50 clients at once."""
    from eval.workflows import local_server
    from tests.test_http import Client

    create, event, answers, errors = [], [], [], []
    with tempfile.TemporaryDirectory(dir=ROOT / ".local") as tmp:
        with local_server(Path(tmp) / "latency.sqlite3") as server:
            port = server.server_port
            client = Client(port)
            for i in range(count + 5):
                try:
                    start = time.perf_counter_ns()
                    status, trip = client.request("/api/trips", {"soc": 58, "weather": "dry"})
                    ms = (time.perf_counter_ns() - start) / 1e6
                    assert status == 201 and trip["active"]["stops"], "Planning fixture did not return a stop"
                    if i >= 5:
                        create.append(ms)
                    queries = (
                        ("Pin còn bao nhiêu?", "58%"),
                        ("Tổng thời gian chờ và sạc?", "phút"),
                        ("Trong lúc sạc tôi làm gì được?", "phút"),
                        ("Trời mưa ảnh hưởng thế nào?", "giả lập"),
                    )
                    question, expected = queries[i % len(queries)]
                    start = time.perf_counter_ns()
                    status, reply = client.request("/api/ask", {"text": question, "trip_id": trip["id"]})
                    ask_ms = (time.perf_counter_ns() - start) / 1e6
                    assert status == 200 and expected in reply["answer"], "Local Q&A did not return expected fact"
                    if i >= 5:
                        answers.append(ask_ms)
                    old = trip["active"]["stops"][0]["id"]
                    start = time.perf_counter_ns()
                    status, review = client.request(f"/api/trips/{trip['id']}/event", {"revision": 1, "kind": "full"})
                    ms = (time.perf_counter_ns() - start) / 1e6
                    assert status == 200 and review["state"] == "pending", "Incident did not produce a proposal"
                    assert old not in {stop["id"] for stop in review["proposal"]["stops"]}, "Full station reused"
                    assert min(leg["arrival_soc"] for leg in review["proposal"]["legs"]) >= 10, "Reserve violation"
                    if i >= 5:
                        event.append(ms)
                except (OSError, ValueError, AssertionError, KeyError, TypeError) as error:
                    errors.append({"iteration": i, "kind": type(error).__name__})
            barrier = threading.Barrier(50, timeout=10)

            def create_concurrently(_):
                try:
                    barrier.wait()
                    status, item = Client(port).request("/api/trips", {"soc": 58, "weather": "rain"})
                    return status == 201 and item["active"]["min_soc"] >= 10
                except (OSError, ValueError, TypeError, KeyError, threading.BrokenBarrierError):
                    return False

            with ThreadPoolExecutor(max_workers=50) as pool:
                concurrent_ok = sum(pool.map(create_concurrently, range(50)))
            chain_ok = chain_count = 0
            status, item = client.request("/api/trips", {"soc": 58, "weather": "dry"})
            if status == 201:
                for kind in ("traffic", "full", "offline", "drain", "outage", "traffic"):
                    chain_count += 1
                    was_blocked = item["state"] == "blocked"
                    request = {"revision": item["revision"], "kind": kind}
                    status, result = client.request(f"/api/trips/{item['id']}/event", request)
                    if was_blocked:
                        chain_ok += status == 409
                    elif status == 200:
                        item = result
                        candidate = item.get("proposal")
                        safe = not candidate or all(leg["arrival_soc"] >= 10 for leg in candidate["legs"])
                        chain_ok += safe and item["state"] in ("pending", "blocked")
    return dict(
        requested=count, warmups=5, plan_n=len(create), replan_n=len(event), qa_n=len(answers),
        plan_p95_ms=percentile95(create), replan_p95_ms=percentile95(event), qa_p95_ms=percentile95(answers),
        errors=errors,
        concurrent_n=50, concurrent_ok=concurrent_ok, incident_chain_n=chain_count, incident_chain_ok=chain_ok,
        python=platform.python_version(), os=platform.platform(),
        processor=platform.processor(), logical_cores=os.cpu_count(), transport="HTTP loopback, no external model",
    )


if __name__ == "__main__":
    (ROOT / ".local").mkdir(exist_ok=True)
    result = run()
    print(json.dumps(result, indent=2))
    (ROOT / "eval/http-results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    sys.exit(bool(result["failures"]))

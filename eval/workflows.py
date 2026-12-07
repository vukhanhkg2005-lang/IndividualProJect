"""Scenario oracle exercising the production HTTP contract over loopback."""
import contextlib
import itertools
import tempfile
import threading
from collections import Counter
from pathlib import Path

from eval.benchmark import audit_route, consumption, feasible
from src.routes import Routes
from src.server import ROOT, serve
from src.vehicles import VEHICLES
from tests.test_http import Client


@contextlib.contextmanager
def local_server(path):
    with serve(0, path) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def inspect_plan(route, trip, vehicle, candidate):
    nodes = route["nodes"]
    ids = [node["id"] for node in nodes]
    nodes = nodes[ids.index(trip["checkpoint"]):]
    statuses = trip["statuses"] if trip["feed_available"] else {node["id"]: "offline" for node in nodes}
    costs = consumption(nodes, trip["weather"] == "rain", trip["traffic"], vehicle)
    expected = feasible(nodes, trip["soc"], costs, statuses)
    errors = audit_route(nodes, trip["soc"], costs, statuses, candidate) if candidate else []
    return expected, errors


INCIDENTS = ("full", "offline", "drain", "traffic", "outage")


def run_workflows():
    routes = Routes()
    scenarios = list(itertools.product(routes.catalog, VEHICLES.values(), ("dry", "rain", "low", "edge")))
    report = dict(scenarios=len(scenarios), completed=0, audited_plans=0, unsafe_plans=0, decisions=0,
                  consistent=0, driving_asks=0, concise=0, failures=[], incidents=Counter(),
                  driving_status=Counter())
    with tempfile.TemporaryDirectory(dir=ROOT / ".local") as tmp:
        path = Path(tmp) / "workflows.sqlite3"
        with local_server(path) as server:
            port = server.server_port
            for index, (region, vehicle, scenario) in enumerate(scenarios):
                try:
                    _scenario(index, region, vehicle, scenario, routes, port, report)
                except (OSError, ValueError, AssertionError, KeyError, TypeError, IndexError) as error:
                    report["failures"].append({"scenario": index, "error": str(error) or type(error).__name__})
            client, path_suffix, expected, manual_id = _open_manual_review(port)
        with local_server(path) as server:
            port = server.server_port
            report["decisions"] += 1
            client.base = f"http://127.0.0.1:{port}"
            pending_status, pending = client.request(path_suffix)
            paused = _approval_snapshot(server, manual_id)
            status, restored = client.request(path_suffix + "/decision", {"revision": 2, "accept": False})
            resumed = _approval_snapshot(server, manual_id)
            foreign = Client(port)
            isolated = foreign.request("/api/trips/" + manual_id)[0] == 404
            restart_ok = (pending_status == 200 and pending["state"] == "pending" and status == 200
                          and restored["active"] == expected and isolated)
            report["consistent"] += restart_ok
            report["graph_observed"] = restart_ok and _observed_checkpoint(paused, resumed)
            if not restart_ok:
                report["failures"].append({"scenario": "restart_manual_review", "error": "Approval state differed"})
    return report


def _approval_snapshot(server, trip_id):
    """Evaluation hook for the persisted LangGraph state of the latest review."""
    probe = getattr(server.trips, "approval_snapshot", None)
    return probe(trip_id) if callable(probe) else None


def _observed_checkpoint(paused, resumed):
    if paused is None or resumed is None:
        return False
    from langgraph.types import StateSnapshot

    if not isinstance(paused, StateSnapshot) or not isinstance(resumed, StateSnapshot):
        return False
    before, after = paused.config["configurable"], resumed.config["configurable"]
    return (before["thread_id"] == after["thread_id"] and before["checkpoint_id"] != after["checkpoint_id"]
            and "human_approval_interrupt" in paused.next and any(task.interrupts for task in paused.tasks)
            and not resumed.next and not any(task.interrupts for task in resumed.tasks))


def _open_manual_review(port):
    client = Client(port)
    status, trip = client.request("/api/trips", {"origin": "start", "destination": "end", "vehicle_id": "vf5",
                                                  "soc": 25, "weather": "dry"})
    assert status == 201 and trip["active"], "Manual fixture did not create a plan"
    path = "/api/trips/" + trip["id"]
    status, pending = client.request(path + "/charge", {"revision": 1, "station_id": "thaodien", "minutes": 10})
    assert status == 200 and pending["state"] == "pending", "Manual review fixture did not interrupt"
    return client, path, trip["active"], trip["id"]


def _scenario(index, region, vehicle, scenario, routes, port, report):
    first, last = region["nodes"][0]["id"], region["nodes"][-1]["id"]
    if scenario == "rain":
        first, last = last, first
    route = routes.select(first, last)
    client = Client(port)
    soc = {"dry": 58, "rain": 82, "low": 43, "edge": 9.9}[scenario]
    status, trip = client.request("/api/trips", {"origin": first, "destination": last, "vehicle_id": vehicle.id,
                                                  "soc": soc, "weather": "rain" if scenario == "rain" else "dry"})
    assert status == 201, "Create returned a non-201 status"
    path = "/api/trips/" + trip["id"]
    _check(route, trip, vehicle, trip["active"], report)
    assert client.request(path) == (200, trip), "Trip changed during reload"
    if trip["state"] == "active":
        kind = INCIDENTS[index % len(INCIDENTS)]
        if kind in ("full", "offline") and not trip["active"]["stops"]:
            kind = "traffic"
        status, changed = client.request(path + "/event", {"revision": 1, "kind": kind})
        assert status == 200, "Incident returned a non-200 status"
        assert changed["active"] is None, "Incident retained an active plan"
        assert _observed_incident(trip, changed, kind), "Incident effect differs from scenario"
        report["incidents"][kind] += 1
        _check(route, changed, vehicle, changed["proposal"], report)
        if changed["proposal"]:
            report["decisions"] += 1
            reloaded = client.request(path) == (200, changed)
            accept = index % 2 == 0
            status, result = client.request(path + "/decision", {"revision": changed["revision"], "accept": accept})
            expected = changed["proposal"] if accept else None
            stale = client.request(path + "/decision", {"revision": changed["revision"], "accept": not accept})[0]
            consistent = (reloaded and status == 200 and result["active"] == expected
                          and result["state"] == ("active" if accept else "blocked") and stale == 409)
            report["consistent"] += consistent
            assert consistent, "Approval replay or stale-decision rejection differed"
    report["driving_asks"] += 1
    status, reply = client.request("/api/ask", {"text": "Pin còn bao nhiêu?", "trip_id": trip["id"],
                                                "driving_mode": True})
    report["driving_status"][status] += 1
    text = reply.get("answer", "")
    report["concise"] += status == 200 and bool(text) and len(text.split()) <= 24
    report["completed"] += 1


def _observed_incident(before, after, kind):
    if kind in ("offline", "full"):
        stop = before["active"]["stops"][0]["id"]
        return after["statuses"].get(stop) == kind
    if kind == "drain":
        return after["soc"] == max(0, before["soc"] - 11)
    if kind == "traffic":
        return after["traffic"] is True
    return after["feed_available"] is False


def _check(route, trip, vehicle, candidate, report):
    if candidate:
        report["audited_plans"] += 1
    try:
        expected, violations = inspect_plan(route, trip, vehicle, candidate)
    except (KeyError, ValueError, TypeError, IndexError):
        report["unsafe_plans"] += bool(candidate)
        raise
    if violations:
        report["unsafe_plans"] += 1
    assert not violations, ",".join(violations)
    assert expected == bool(candidate), "Plan feasibility differs from independent oracle"

import concurrent.futures
import http.cookiejar
import json
import logging
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from src.server import ROOT, serve


class Client:
    def __init__(self, port):
        self.base = f"http://127.0.0.1:{port}"
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(self, path, payload=None, **headers):
        if payload is not None:
            headers.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path, headers=headers,
                                     data=None if payload is None else json.dumps(payload).encode())
        try:
            with self.opener.open(req, timeout=8) as response:
                data = response.read()
                return response.status, json.loads(data) if response.headers.get_content_type() == "application/json" else data
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)


class HTTPTest(unittest.TestCase):
    def setUp(self):
        local = ROOT / ".local"
        local.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=local)
        self.addCleanup(tmp.cleanup)
        self.server = serve(0, Path(tmp.name) / "trip.db")
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.client = Client(self.server.server_port)

    def create(self, soc=58):
        status, trip = self.client.request("/api/trips", {"soc": soc, "weather": "dry"})
        self.assertEqual(status, 201, trip)
        return "/api/trips/" + trip["id"], trip

    def test_selected_journey_preview_and_persistence(self):
        regions = self.client.request("/api/regions")[1]
        self.assertEqual({r["id"] for r in regions}, {"south", "central", "vungtau"})
        vehicles = self.client.request("/api/vehicles")[1]
        self.assertEqual({v["id"] for v in vehicles}, {"vf5", "vf6", "vf8"})
        body = dict(origin="hoian", destination="danang", vehicle_id="vf5", soc=58, weather="dry")
        status, preview = self.client.request("/api/preview", body)
        self.assertEqual(status, 200)
        self.assertEqual(preview["distance_km"], 29.6)
        self.assertEqual([preview["nodes"][i]["id"] for i in (0, -1)], ["hoian", "danang"])
        self.assertGreater(preview["range_km"], preview["distance_km"])
        status, trip = self.client.request("/api/trips", body)
        self.assertEqual(status, 201)
        stored = self.client.request("/api/trips/" + trip["id"])[1]
        for key in ("origin", "destination", "vehicle_id"):
            self.assertEqual(stored[key], body[key])
        self.assertGreaterEqual(stored["active"]["min_soc"], 10)
        self.assertEqual(self.client.request("/api/preview", body | {"destination": "end"})[0], 400)

    def test_approval_replay_and_arrival(self):
        path, trip = self.create()
        old_stop = trip["active"]["stops"][0]["id"]
        status, pending = self.client.request(path + "/event", {"kind": "full", "revision": 1})
        self.assertEqual(status, 200, pending)
        self.assertEqual(pending["state"], "pending")
        self.assertIsNone(pending["active"])
        self.assertNotIn(old_stop, [s["id"] for s in pending["proposal"]["stops"]])
        self.assertEqual(self.client.request(path)[1], pending)
        self.assertEqual(self.client.request(path + "/event", {"revision": 2, "kind": "advance"})[0], 409)
        def accept():
            return self.client.request(path + "/decision", {"revision": 2, "accept": True})
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            a, b = [f.result() for f in [pool.submit(accept), pool.submit(accept)]]
        self.assertEqual(sorted([a[0], b[0]]), [200, 409])
        trip = self.client.request(path)[1]
        for _ in range(len(trip["active"]["legs"])):
            self.assertGreaterEqual(trip["active"]["min_soc"], 10)
            status, trip = self.client.request(path + "/event", {"revision": trip["revision"], "kind": "advance"})
            self.assertEqual(status, 200, trip)
        self.assertEqual(trip["state"], "completed")
        self.assertEqual(trip["checkpoint"], "end")
        self.assertGreaterEqual(trip["soc"], 10)

    def test_rejection_and_unsafe_fallback(self):
        path, trip = self.create()
        status, pending = self.client.request(path + "/event", {"revision": 1, "kind": "traffic"})
        self.assertEqual(pending["state"], "pending")
        status, blocked = self.client.request(path + "/decision", {"revision": 2, "accept": False})
        self.assertEqual(blocked["state"], "blocked")
        self.assertIsNone(blocked["active"])
        path, _ = self.create()
        _, blocked = self.client.request(path + "/event", {"revision": 1, "kind": "outage"})
        self.assertEqual(blocked["state"], "blocked")
        self.assertIsNone(blocked["proposal"])
        self.assertEqual(self.create(9)[1]["state"], "blocked")

    def test_origin_owner_input_and_privacy(self):
        path, trip = self.create()
        stranger = Client(self.server.server_port)
        self.assertEqual(stranger.request(path)[0], 404)
        self.assertEqual(stranger.request(path + "/event", {"revision": 1, "kind": "drain"})[0], 404)
        self.assertEqual(stranger.request("/api/ask", {"trip_id": trip["id"], "text": "Pin?"})[0], 404)
        self.assertEqual(self.client.request("/api/corridor", Origin="https://example.org")[0], 403)
        self.assertEqual(self.client.request("/api/corridor", Host="example.org")[0], 403)
        self.assertEqual(self.client.request("/.local/main.sqlite3")[0], 404)
        self.assertEqual(self.client.request("/api/trips", {"soc": True, "weather": "rain"})[0], 400)
        self.assertEqual(self.client.request("/api/trips", {"soc": 50, "weather": "dry", "owner": "x"})[0], 400)
        question = "Email synthetic@example.invalid, pin còn bao nhiêu?"
        with self.assertLogs("ev", logging.INFO) as captured:
            status, reply = self.client.request("/api/ask", {"trip_id": trip["id"], "text": question})
        self.assertEqual(status, 200)
        self.assertLessEqual(len(reply["answer"]), 160)
        self.assertNotIn("synthetic", "".join(captured.output))
        self.assertNotIn(trip["id"], "".join(captured.output))
        for asset in ("/", "/app.js", "/app.css"):
            self.assertEqual(self.client.request(asset)[0], 200)

    def test_new_event_supersedes_unapproved_proposal(self):
        path, _ = self.create()
        _, first = self.client.request(path + "/event", {"revision": 1, "kind": "drain"})
        self.assertEqual(first["soc"], 47)
        self.assertEqual(first["state"], "pending")
        _, newer = self.client.request(path + "/event", {"revision": 2, "kind": "offline"})
        self.assertIsNone(newer["active"])
        self.assertEqual(newer["revision"], 3)
        self.assertEqual(self.client.request(path + "/decision", {"revision": 2, "accept": True})[0], 409)

    def test_safe_direct_fallback_from_achieved_checkpoint(self):
        path, _ = self.create()
        _, moved = self.client.request(path + "/event", {"revision": 1, "kind": "advance"})
        _, fallback = self.client.request(path + "/event", {"revision": 2, "kind": "outage"})
        self.assertEqual(fallback["state"], "pending")
        self.assertFalse(fallback["feed_available"])
        self.assertEqual(fallback["proposal"]["legs"][0]["from_id"], moved["checkpoint"])
        self.assertEqual(fallback["proposal"]["stops"], [])

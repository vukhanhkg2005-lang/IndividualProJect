"""Trip ownership and transitions, persisted atomically in SQLite."""
import json
import math
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from .planner import plan
from .routes import preview
from .vehicles import REFERENCE, VEHICLES


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def fields(body, required, optional=()):
    if type(body) is not dict or not set(required) <= body.keys() <= set(required) | set(optional):
        raise Problem(400, "Thông tin gửi lên chưa đúng mẫu.")


def create_schema(db):
    db.execute("CREATE TABLE IF NOT EXISTS trips (id TEXT PRIMARY KEY, owner TEXT NOT NULL, body TEXT NOT NULL)")


class Trips:
    def __init__(self, path, routes):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.routes = routes
        self.corridor = routes.legacy
        with closing(sqlite3.connect(self.path)) as db, db:
            create_schema(db)

    def calculate(self, trip):
        route = self.routes.select(trip["origin"], trip["destination"]) if "origin" in trip else self.corridor
        statuses = trip["statuses"]
        if not trip["feed_available"]:
            # Unknown occupancy cannot support a proposed stop.
            statuses = {n["id"]: "offline" for n in route["nodes"] if n["charger_kw"] > 0}
        return plan(route, soc=trip["soc"], start_id=trip["checkpoint"],
                    weather=trip["weather"], statuses=statuses, traffic=trip["traffic"],
                    vehicle=VEHICLES.get(trip.get("vehicle_id"), REFERENCE))

    def inputs(self, body):
        fields(body, ("soc", "weather"), ("origin", "destination", "vehicle_id"))
        soc = body["soc"]
        if type(soc) not in (float, int) or not math.isfinite(soc) or not 0 <= soc <= 100:
            raise Problem(400, "Mức pin phải từ 0 đến 100%.")
        if body["weather"] not in ("dry", "rain"):
            raise Problem(400, "Chọn thời tiết khô ráo hoặc mưa.")
        vid = body.get("vehicle_id", "reference")
        if type(vid) is not str or (vid != "reference" and vid not in VEHICLES):
            raise Problem(400, "Mẫu xe chưa có hồ sơ.")
        origin, dest = body.get("origin", "start"), body.get("destination", "end")
        try:
            route = self.routes.select(origin, dest)
        except ValueError as error:
            raise Problem(400, str(error)) from None
        return route, VEHICLES.get(vid, REFERENCE)

    def preview(self, body):
        route, vehicle = self.inputs(body)
        return preview(route, vehicle, body["soc"], body["weather"])

    def create(self, owner, body):
        route, vehicle = self.inputs(body)
        trip = dict(id=secrets.token_urlsafe(18), revision=1, checkpoint=route["nodes"][0]["id"], soc=body["soc"],
                    weather=body["weather"], statuses={}, traffic=False, feed_available=True,
                    active=None, proposal=None)
        if set(body) - {"soc", "weather"}:
            trip.update(origin=route["nodes"][0]["id"], destination=route["nodes"][-1]["id"],
                        vehicle_id=vehicle.id, initial_soc=body["soc"])
        result = self.calculate(trip)
        trip.update(state="active" if result["safe"] else "blocked",
                    active=result if result["safe"] else None, message=result["message"])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO trips VALUES (?, ?, ?)", (trip["id"], owner, json.dumps(trip)))
        return trip

    @staticmethod
    def read(db, owner, trip_id):
        row = db.execute("SELECT body FROM trips WHERE id=? AND owner=?", (trip_id, owner)).fetchone()
        if row is None:
            raise Problem(404, "Không tìm thấy hành trình trong phiên này.")
        return json.loads(row[0])

    def get(self, owner, trip_id):
        with closing(sqlite3.connect(self.path)) as db:
            return self.read(db, owner, trip_id)

    def change(self, owner, trip_id, action, body):
        fields(body, ("revision", "accept" if action == "decision" else "kind"))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            trip = self.read(db, owner, trip_id)
            if type(body["revision"]) is not int or body["revision"] != trip["revision"]:
                raise Problem(409, "Hành trình đã thay đổi. Hãy tải lại trước khi duyệt.")
            if action == "decision":
                self.decide(trip, body["accept"])
            else:
                self.event(trip, body["kind"])
            trip["revision"] += 1
            db.execute("UPDATE trips SET body=? WHERE id=? AND owner=?",
                       (json.dumps(trip), trip_id, owner))
            return trip

    @staticmethod
    def decide(trip, accept):
        if type(accept) is not bool:
            raise Problem(400, "Chọn duyệt hoặc từ chối.")
        if trip["state"] != "pending":
            raise Problem(409, "Hiện chưa có phương án chờ duyệt.")
        trip["active"] = trip["proposal"] if accept else None
        trip["proposal"] = None
        trip["state"] = "active" if accept else "blocked"
        trip["message"] = "Đã duyệt phương án mới." if accept else "Đã dừng theo lựa chọn của tài xế."

    def event(self, trip, kind):
        if kind not in ("full", "offline", "drain", "traffic", "advance", "outage"):
            raise Problem(400, "Sự kiện chưa được hỗ trợ.")
        if trip["state"] not in ("active", "pending"):
            raise Problem(409, "Hành trình hiện không thể đi tiếp.")
        last = trip["proposal"] or trip["active"]
        if kind == "advance":
            if trip["state"] != "active":
                raise Problem(409, "Hãy duyệt phương án trước khi đi tiếp.")
            self.advance(trip, last)
            return
        if kind in ("full", "offline"):
            if not last["stops"]:
                raise Problem(409, "Chặng còn lại không cần dừng sạc.")
            trip["statuses"][last["stops"][0]["id"]] = kind
        elif kind == "drain":
            trip["soc"] = max(0, trip["soc"] - 11)
        elif kind == "traffic":
            trip["traffic"] = True
        else:
            trip["feed_available"] = False
        result = self.calculate(trip)
        trip.update(active=None, state="pending" if result["safe"] else "blocked",
                    proposal=result if result["safe"] else None)
        prefix = "Mất kết nối trụ sạc. " if kind == "outage" else ""
        trip["message"] = prefix + ("Có phương án mới, hãy duyệt để đi tiếp." if result["safe"] else result["message"])

    @staticmethod
    def advance(trip, active):
        arrived, *remaining = active["legs"]
        trip["checkpoint"] = arrived["to_id"]
        trip["soc"] = remaining[0]["departure_soc"] if remaining else arrived["arrival_soc"]
        future = {leg["to_id"] for leg in remaining}
        stops = [s for s in active["stops"] if s["id"] in future]
        active.update(legs=remaining, stops=stops, min_soc=min([trip["soc"]] + [l["arrival_soc"] for l in remaining]),
                      total_min=round(sum(l["drive_min"] for l in remaining) +
                                      sum(s["charge_min"] + s.get("queue_min", 0) for s in stops), 1))
        trip["state"] = "active" if remaining else "completed"
        trip["message"] = "Đã tới mốc tiếp theo và hoàn tất phần sạc dự kiến." if remaining else "Đã tới đích."
        active["message"] = trip["message"]

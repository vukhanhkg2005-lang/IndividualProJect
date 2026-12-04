"""Trip ownership and transitions, persisted atomically in SQLite."""
import json
import math
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from .planner import RESERVE, charge_target_for_minutes, estimate_segments, plan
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

    def calculate(self, trip, charge_override=None):
        route = self.routes.select(trip["origin"], trip["destination"]) if "origin" in trip else self.corridor
        statuses = trip["statuses"]
        if not trip["feed_available"]:
            # Unknown occupancy cannot support a proposed stop.
            statuses = {n["id"]: "offline" for n in route["nodes"] if n["charger_kw"] > 0}
        active_overrides = trip["active"].get("charge_overrides", {}) if charge_override and trip["active"] else {}
        remaining_ids = {stop["id"] for stop in trip["active"]["stops"]} if trip["active"] else set()
        active_overrides = {station: minutes for station, minutes in active_overrides.items()
                            if station in remaining_ids}
        return plan(route, soc=trip["soc"], start_id=trip["checkpoint"],
                    weather=trip["weather"], statuses=statuses, traffic=trip["traffic"],
                    vehicle=VEHICLES.get(trip.get("vehicle_id"), REFERENCE),
                    charge_override=charge_override, charge_overrides=active_overrides)

    def charge_option(self, trip, body):
        fields(body, ("revision", "station_id", "minutes"))
        if type(body["revision"]) is not int or body["revision"] != trip["revision"]:
            raise Problem(409, "Hành trình đã thay đổi. Hãy tải lại trước khi duyệt.")
        if trip["state"] != "active" or not trip["active"] or len(trip["active"]["stops"]) < 2:
            raise Problem(409, "Chỉ điều chỉnh khi hành trình còn ít nhất hai lần sạc.")
        station_id, minutes = body["station_id"], body["minutes"]
        if type(station_id) is not str or type(minutes) is not int or not 5 <= minutes <= 120:
            raise Problem(400, "Thời gian sạc phải là số phút từ 5 đến 120.")
        eligible = {s["id"]: s for s in trip["active"]["stops"][:-1]}
        if station_id not in eligible:
            raise Problem(409, "Chỉ điều chỉnh một lần sạc chưa phải cuối trong kế hoạch hiện tại.")
        route = self.routes.select(trip["origin"], trip["destination"]) if "origin" in trip else self.corridor
        vehicle = VEHICLES.get(trip.get("vehicle_id"), REFERENCE)
        try:
            proposal = self.calculate(trip, {"station_id": station_id, "minutes": minutes})
        except ValueError as error:
            raise Problem(400, str(error)) from None
        previous = eligible[station_id]
        changed = next((s for s in proposal["stops"] if s["id"] == station_id), None)
        station = next(n for n in route["nodes"] if n["id"] == station_id)
        arrival = changed["arrival_soc"] if changed else previous["arrival_soc"]
        departure = (changed["departure_soc"] if changed else
                     charge_target_for_minutes(round(arrival * 10), minutes, station["charger_kw"], vehicle) / 10)
        start_index = route["nodes"].index(station)
        remaining_nodes = route["nodes"][start_index:]
        energies, _ = estimate_segments(remaining_nodes, trip["weather"], trip["traffic"], vehicle)
        remaining_km = remaining_nodes[-1]["km"] - remaining_nodes[0]["km"]
        km_per_soc_point = remaining_km * 10 / energies[-1]
        active = trip["active"]
        old_ids = {s["id"] for s in active["stops"]}
        old_leg = next(leg for leg in active["legs"] if leg["from_id"] == station_id)
        node_indices = {node["id"]: i for i, node in enumerate(remaining_nodes)}
        old_next_energy = energies[node_indices[old_leg["to_id"]]]
        old_next_reachable = round(departure * 10) - old_next_energy >= RESERVE

        def next_point(leg):
            node = remaining_nodes[node_indices[leg["to_id"]]]
            return dict(id=node["id"], name=node["name"], km=leg["km"], arrival_soc=leg["arrival_soc"],
                        simulated=node.get("station_location") == "simulated",
                        destination=node["id"] == remaining_nodes[-1]["id"])

        new_leg = next((leg for leg in proposal["legs"] if leg["from_id"] == station_id), None)
        summary = dict(safe=proposal["safe"], station_id=station_id, minutes=minutes,
                       station_simulated=station.get("station_location") == "simulated",
                       previous_minutes=previous["charge_min"], previous_next=next_point(old_leg),
                       previous_next_reachable=old_next_reachable,
                       next_point=next_point(new_leg) if new_leg else None,
                       previous_total_min=active["total_min"],
                       proposed_total_min=proposal["total_min"] if proposal["safe"] else None,
                       time_delta_min=round(proposal["total_min"] - active["total_min"], 1)
                       if proposal["safe"] else None,
                       activity=changed.get("activity") if changed else None,
                       arrival_soc=arrival, departure_soc=departure,
                       gain_soc=round(departure - arrival, 1),
                       gain_km=round((departure - arrival) * km_per_soc_point, 1),
                       range_km=round(max(0, departure - RESERVE / 10) * km_per_soc_point, 1),
                       added_stations=[s["id"] for s in proposal["stops"] if s["id"] not in old_ids],
                       message=("Phương án mới giữ dự phòng pin tối thiểu 10%." if proposal["safe"] else
                                "Chưa tìm được lộ trình giữ 10% pin với thời gian sạc này. Thử tăng số phút sạc."))
        if proposal["safe"]:
            proposal["charge_adjustment"] = summary
        return summary | {"plan": proposal if proposal["safe"] else None}

    def preview_charge(self, owner, trip_id, body):
        with closing(sqlite3.connect(self.path)) as db:
            return self.charge_option(self.read(db, owner, trip_id), body)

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
        if action == "charge":
            fields(body, ("revision", "station_id", "minutes"))
        elif action == "decision":
            fields(body, ("revision", "accept"))
        elif action == "event":
            fields(body, ("revision", "kind"))
        else:
            raise Problem(404, "Không tìm thấy tài nguyên.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            trip = self.read(db, owner, trip_id)
            if type(body["revision"]) is not int or body["revision"] != trip["revision"]:
                raise Problem(409, "Hành trình đã thay đổi. Hãy tải lại trước khi duyệt.")
            if action == "decision":
                self.decide(trip, body["accept"])
            elif action == "charge":
                self.charge(trip, body)
            else:
                self.event(trip, body["kind"])
            trip["revision"] += 1
            db.execute("UPDATE trips SET body=? WHERE id=? AND owner=?",
                       (json.dumps(trip), trip_id, owner))
            return trip

    def charge(self, trip, body):
        option = self.charge_option(trip, body)
        if not option["safe"]:
            raise Problem(422, option["message"])
        trip.update(previous_plan=trip["active"], active=None, proposal=option["plan"], state="pending",
                    message="Chọn dùng phương án mới hoặc giữ kế hoạch đã duyệt.")

    @staticmethod
    def decide(trip, accept):
        if type(accept) is not bool:
            raise Problem(400, "Chọn duyệt hoặc từ chối.")
        if trip["state"] != "pending":
            raise Problem(409, "Hiện chưa có phương án chờ duyệt.")
        previous = trip.pop("previous_plan", None)
        trip["active"] = trip["proposal"] if accept else previous
        trip["proposal"] = None
        trip["state"] = "active" if trip["active"] else "blocked"
        if accept:
            trip["message"] = "Đã duyệt phương án mới."
        else:
            trip["message"] = "Đã giữ kế hoạch đã duyệt." if previous else "Đã dừng theo lựa chọn của tài xế."

    def event(self, trip, kind):
        if kind not in ("full", "offline", "drain", "traffic", "advance", "outage"):
            raise Problem(400, "Sự kiện chưa được hỗ trợ.")
        if trip["state"] not in ("active", "pending"):
            raise Problem(409, "Hành trình hiện không thể đi tiếp.")
        last = trip.get("previous_plan") or trip["proposal"] or trip["active"]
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
        # An incident supersedes the trial and the saved plan under the same revision lock.
        trip.pop("previous_plan", None)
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

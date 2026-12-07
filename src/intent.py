"""Small local intent classifier. Responses are assembled from approved trip facts."""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

from .assistant_scope import BLOCKED, normalize, question_cues

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("route", "energy", "amenity", "weather", "charge", "other")
HOLD = "Tôi chỉ hỗ trợ pin, trạm sạc và hành trình đang mở."


def features(text):
    words = normalize(text).split()
    tokens = set(words) | {a + "_" + b for a, b in zip(words, words[1:])}
    return [str(int.from_bytes(hashlib.blake2s(t.encode(), digest_size=4).digest(), "big") % 8192)
            for t in sorted(tokens)]


def probabilities(weights, keys):
    norm = max(1, math.sqrt(len(keys)))
    scores = [sum(row.get(k, 0.0) for k in keys) / norm for row in weights]
    values = [math.exp(s - max(scores)) for s in scores]
    return [v / sum(values) for v in values]


@lru_cache(maxsize=1)
def model():
    return json.loads((ROOT / "models/intent.json").read_text(encoding="utf-8"))["weights"]


def classify(text):
    normalized = normalize(text)
    if BLOCKED.search(normalized):
        return "other"
    scores = probabilities(model(), features(text))
    return LABELS[scores.index(max(scores))] if max(scores) >= 0.49 else "other"


def resolve_intent(text, remote=None):
    normalized = normalize(text)
    if BLOCKED.search(normalized):
        return "other", ()
    cues, candidates = question_cues(normalized)
    if not candidates:
        return "other", ()
    label = classify(text)
    if label not in candidates:
        label = "other"
    if remote and (len(candidates) > 1 or label == "other"):
        selected = remote(cues, candidates)
        if selected == "other" or selected in candidates:
            label = selected
    return label, cues


def answer(text, trip, *, remote=None):
    available_router = remote if trip and trip["state"] in ("active", "pending") else None
    label, cues = resolve_intent(text, available_router)
    return render_answer(text, trip, label, cues)


def render_answer(text, trip, label, cues):
    if label == "other":
        return HOLD
    if trip is None:
        return "Hãy lập hành trình để tôi kiểm tra pin và điểm sạc."
    comparing_activity = trip["state"] == "pending" and label == "amenity" and trip.get("previous_plan")
    if trip["state"] == "pending" and not comparing_activity:
        return "Có phương án mới. Hãy xem và duyệt trước khi đi tiếp."
    if trip["state"] == "blocked":
        return "Hành trình đang dừng. Hãy kiểm tra pin và điều kiện trạm trước khi tiếp tục."
    if trip["state"] == "completed":
        return f'Đã đến đích. Pin hiện tại theo mô phỏng là {trip["soc"]:g}%.'
    plan = trip["proposal"] if comparing_activity else trip["active"]
    stops = plan["stops"]
    first = stops[0] if stops else None
    if comparing_activity:
        edited_id = plan["charge_adjustment"]["station_id"]
        first = next((stop for stop in stops if stop["id"] == edited_id), first)
    if label == "energy":
        if plan.get("legs") and ("toi dich" in normalize(text) or "den dich" in normalize(text)):
            return f'Dự kiến đến đích còn {plan["legs"][-1]["arrival_soc"]:g}% pin theo kế hoạch hiện tại.'
        arrival = f' Đến {first["name"]} còn {first["arrival_soc"]:g}%.' if first else ""
        return f'Pin hiện tại {trip["soc"]:g}%.{arrival} Thấp nhất dự báo {plan["min_soc"]:g}%.'
    if label == "weather":
        condition = "mưa" if trip["weather"] == "rain" else "khô ráo"
        return f'Kế hoạch dùng thời tiết giả lập {condition}. Pin thấp nhất dự kiến {plan["min_soc"]:g}%.'
    if label == "amenity":
        if not first:
            return "Chuyến này không cần sạc, bạn có thể đi thẳng tới đích."
        if activity := first.get("activity"):
            prefix = "Phương án mới. " if comparing_activity else ""
            timing = (f' Sạc {first["charge_min"]:g} phút. Đi bộ một chiều {activity["walk_min"]:g} phút. '
                      f'Cả đi, ghé và về {activity["total_min"]:g} phút, dư {activity["spare_min"]:g} phút.')
            name = activity["name"]
            limit = 160 - len(prefix) - len("Ghé .") - len(timing)
            if len(name) > limit:
                name = name[:limit - 1].rstrip() + "…"
            return f"{prefix}Ghé {name}.{timing}"
        if first.get("amenity"):
            return (f'Tại {first["name"]}, sạc khoảng {first["charge_min"]:g} phút. '
                    f'Bạn có thể ghé {first["amenity"]}; quay lại trước khi sạc xong.')[:160]
        if comparing_activity:
            return f'Phương án mới sạc {first["charge_min"]:g} phút. Chưa có điểm ăn nghỉ phù hợp.'
        return (f'Tại {first["name"]}, sạc khoảng {first["charge_min"]:g} phút. '
                "Chưa có điểm ăn nghỉ phù hợp; hãy ở gần xe.")[:160]
    if label == "charge":
        if not first:
            return "Với mức pin dự báo, bạn có thể đi tới đích mà không cần sạc."
        queue = first.get("queue_min", 0)
        total = queue + first["charge_min"]
        wait = f'chờ trụ {queue:g} phút, ' if queue else ""
        return (f'Tại {first["name"]}, dự kiến {wait}cắm sạc {first["charge_min"]:g} phút. '
                f'Tổng dừng khoảng {total:g} phút.')[:160]
    if "next_stop" in cues and any(phrase in normalize(text) for phrase in ("tram day", "tram hong", "tru hong")):
        return "Nếu trạm đầy hoặc hỏng, hãy tính lại lộ trình và duyệt phương án mới trước khi đi tiếp."
    if "next_stop" in cues and first:
        return f'Điểm sạc kế tiếp theo kế hoạch là {first["name"]}, dự kiến tới với {first["arrival_soc"]:g}% pin.'
    if "next_stop" in cues:
        return "Theo kế hoạch, chuyến này đi thẳng tới đích."
    return f'Còn khoảng {plan["total_min"]:g} phút và {len(stops)} lần dừng sạc.'

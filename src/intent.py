"""Small local intent classifier. Responses are assembled from approved trip facts."""
import hashlib
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("route", "energy", "amenity", "weather", "charge", "other")
HOLD = "Tôi chỉ hỗ trợ pin, trạm sạc và hành trình đang mở."


def normalize(text):
    plain = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in plain if not unicodedata.combining(c))))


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
    if any(term in normalized for term in ("chinh tri", "the che", "lanh tho", "chu quyen", "bien gioi",
                                            "hoang sa", "truong sa", "lich su", "xa hoi", "politic", "sovereign")):
        return "other"
    scores = probabilities(model(), features(text))
    return LABELS[scores.index(max(scores))] if max(scores) >= 0.49 else "other"


def answer(text, trip):
    label = classify(text)
    if label == "other":
        return HOLD
    if trip is None:
        return "Hãy lập hành trình để tôi kiểm tra pin và điểm sạc."
    if trip["state"] == "pending":
        return "Có phương án mới. Hãy xem và duyệt trước khi đi tiếp."
    if trip["state"] == "blocked":
        return "Hành trình đang dừng. Hãy kiểm tra pin và điều kiện trạm trước khi tiếp tục."
    plan = trip["active"]
    stops = plan["stops"]
    first = stops[0] if stops else None
    if label == "energy":
        arrival = f' Đến {first["name"]} còn {first["arrival_soc"]:g}%.' if first else ""
        return f'Pin hiện tại {trip["soc"]:g}%.{arrival} Thấp nhất dự báo {plan["min_soc"]:g}%.'
    if label == "weather":
        condition = "mưa" if trip["weather"] == "rain" else "khô ráo"
        return f'Đã tính điều kiện {condition}. Dự phòng thấp nhất dự báo {plan["min_soc"]:g}%.'
    if label == "amenity":
        if not first:
            return "Chuyến này không cần sạc, bạn có thể đi thẳng tới đích."
        if first and first.get("amenity"):
            return (f'Tại {first["name"]}, sạc khoảng {first["charge_min"]:g} phút. '
                    f'Bạn có thể ghé {first["amenity"]}; quay lại trước khi sạc xong.')[:160]
        return (f'Tại {first["name"]}, sạc khoảng {first["charge_min"]:g} phút. '
                "Chưa có điểm ăn nghỉ phù hợp; hãy ở gần xe.")[:160]
    if label == "charge":
        if not first:
            return "Với mức pin dự báo, bạn có thể đi tới đích mà không cần sạc."
        queue = first.get("queue_min", 0)
        total = queue + first["charge_min"]
        wait = f'chờ trụ {queue:g} phút, ' if queue else ""
        return (f'Tại {first["name"]}: {wait}cắm sạc {first["charge_min"]:g} phút; '
                f'tổng dừng khoảng {total:g} phút.')[:160]
    return f'Còn khoảng {plan["total_min"]:g} phút và {len(stops)} lần dừng sạc.'

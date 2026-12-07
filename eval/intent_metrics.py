"""Score raw predictions on the frozen test set."""
import hashlib
import json
import math
from pathlib import Path

from src.intent import LABELS, normalize
from src.routes import Routes
from src.vehicles import VEHICLES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "eval"
SLOTS = ("vehicle_id", "soc", "incident", "place_id")
INCIDENTS = ("full", "offline", "drain", "traffic", "outage")


def load_test():
    raw = (DATA / "test.jsonl").read_text(encoding="utf-8")
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    manifest = json.loads((DATA / "test-manifest.json").read_text(encoding="utf-8"))
    if digest != manifest["sha256"]:
        raise ValueError("Frozen test fingerprint differs")
    rows = [json.loads(line) for line in raw.splitlines()]
    if (len(rows) != manifest["rows"] or len({row["id"] for row in rows}) != len(rows)
            or len({normalize(row["text"]) for row in rows}) != len(rows)):
        raise ValueError("Unexpected test rows")
    # Keep the evaluation rows distinct from examples used by the existing classifier trainer.
    training = {normalize(line.split(" | ", 2)[2])
                for chunk in (ROOT / "data/chunks").glob("*.md")
                for line in chunk.read_text(encoding="utf-8").splitlines() if line.startswith("train | ")}
    if any(normalize(row["text"]) in training for row in rows):
        raise ValueError("Frozen question also appears in training")
    return rows, digest


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def valid_extraction(value, places):
    if not isinstance(value, dict) or set(value) != {"intent", *SLOTS}:
        return False
    intent, vehicle, soc, incident, place = (value[key] for key in ("intent", *SLOTS))
    return (
        intent in LABELS
        and (vehicle is None or isinstance(vehicle, str) and vehicle in VEHICLES)
        and (soc is None or type(soc) in (float, int) and 0 <= soc <= 100 and math.isfinite(soc))
        and (incident is None or incident in INCIDENTS)
        and (place is None or isinstance(place, str) and place in places)
    )


def score(rows, outputs, *, legacy=False):
    extract = [row for row in rows if row["task"] == "extract"]
    ids = {row["id"] for row in extract}
    if not ids or ids != set(outputs):
        raise ValueError("Predictions must cover the same frozen extraction rows")
    places = {node["id"] for region in Routes().catalog for node in region["nodes"]}
    gold = [row["target"]["intent"] for row in extract]
    predicted = []
    bad = []
    schema_ok = slot_ok = explicit_ok = explicit_count = 0
    for row in extract:
        target = row["target"]
        if not valid_extraction(target, places):
            raise ValueError(f"Invalid test target {row['id']}")
        raw = outputs[row["id"]]
        try:
            value = json.loads(raw, object_pairs_hook=unique_fields)
        except (ValueError, TypeError, RecursionError):
            value = None
        valid = valid_extraction(value, places)
        label = value["intent"] if valid else raw if legacy and raw in LABELS else None
        exact = valid and all(value[key] == target[key] for key in SLOTS)
        explicit = any(target[key] is not None for key in SLOTS)
        predicted.append(label)
        schema_ok += valid
        slot_ok += exact
        explicit_count += explicit
        explicit_ok += explicit and exact
        if not valid or not exact or label != target["intent"]:
            bad.append(row["id"])
    scores = {}
    for label in LABELS:
        tp = sum(a == b == label for a, b in zip(gold, predicted))
        denominator = gold.count(label) + predicted.count(label)
        scores[label] = 2 * tp / denominator if denominator else 0
    return {
        "n": len(extract), "macro_f1": sum(scores.values()) / len(LABELS),
        "schema_rate": schema_ok / len(extract), "slot_em": slot_ok / len(extract),
        "slot_bearing_n": explicit_count, "slot_bearing_em": explicit_ok / explicit_count if explicit_count else None,
        "f1_by_intent": scores, "error_ids": bad,
    }

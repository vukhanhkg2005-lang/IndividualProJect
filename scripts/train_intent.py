"""Pretrain and fine-tune a hashed multinomial logistic model on local CPU."""
import hashlib
import json
import random
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.intent import LABELS, features, probabilities

URL = ("https://huggingface.co/datasets/AmazonScience/massive/resolve/"
       "ed58ac423a2f4121720918bf5301577edce4ffd3/vi-VN/train/0000.parquet")
SHA = "e360aeb04dd992873365c820e96b16b0783212407c5d935061807b3b2b7b0c7d"


def base_examples():
    import pyarrow.parquet as pq
    path = ROOT / ".local/ml/train.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urllib.request.urlopen(URL, timeout=45) as response:
            path.write_bytes(response.read())
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("MASSIVE snapshot digest mismatch")
    table = pq.read_table(path, columns=["intent", "utt"])
    names = json.loads(table.schema.metadata[b"huggingface"])["info"]["features"]["intent"]["names"]
    mapping = {"transport_traffic": "route", "transport_query": "route", "takeaway_query": "amenity",
               "weather_query": "weather", "news_query": "other", "general_joke": "other"}
    counts = Counter()
    examples = []
    for item in table.to_pylist():
        label = mapping.get(names[item["intent"]])
        if label and counts[label] < 100:
            examples.append((features(item["utt"]), LABELS.index(label)))
            counts[label] += 1
    return examples


def examples(partition):
    result = []
    for path in sorted((ROOT / "data/chunks").glob("*.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(partition + " | "):
                split, intent, sentence = line.split(" | ", 2)
                result.append((features(sentence), LABELS.index(intent)))
    return result


def fit(weights, rows, epochs, rate):
    rng = random.Random(2026)
    for _ in range(epochs):
        rng.shuffle(rows)
        for keys, target in rows:
            scores = probabilities(weights, keys)
            for i, row in enumerate(weights):
                delta = rate * ((i == target) - scores[i]) / max(1, len(keys) ** 0.5)
                for key in keys:
                    row[key] = row.get(key, 0.0) + delta


def evaluate(weights, rows):
    correct = 0
    for keys, target in rows:
        scores = probabilities(weights, keys)
        predicted = scores.index(max(scores)) if max(scores) >= .49 else LABELS.index("other")
        correct += predicted == target
    return correct


def main():
    base, train, test = base_examples(), examples("train"), examples("test")
    weights = [{} for _ in LABELS]
    fit(weights, base, 8, .25)
    before = evaluate(weights, test)
    fit(weights, train, 65, .43)
    weights = [{k: round(v, 5) for k, v in sorted(row.items())} for row in weights]
    report = dict(base_examples=len(base), ev_train=len(train), ev_test=len(test),
                  base_correct=before, adapted_correct=evaluate(weights, test), seed=2026)
    (ROOT / "models/intent.json").write_text(json.dumps(dict(labels=LABELS, weights=weights),
        separators=(",", ":")) + "\n", encoding="utf-8")
    (ROOT / "eval/intent-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()


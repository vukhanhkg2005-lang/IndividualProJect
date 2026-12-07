"""Run the strict assistant release gate. A red baseline deliberately exits 1."""
import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.http_latency import run_gate_http
from eval.intent_metrics import load_test, score
from eval.workflows import run_workflows
from src.intent import resolve_intent


@dataclass(frozen=True)
class Check:
    name: str
    value: float | None
    condition: str
    threshold: float
    samples: str

    @property
    def passed(self):
        if self.value is None or not math.isfinite(self.value):
            return False
        if self.condition == ">=":
            return self.value >= self.threshold
        if self.condition == "<=":
            return self.value <= self.threshold
        return self.value == self.threshold


def ratio(num, den):
    return num / den if den else None


def evaluate_checks(nlu, workflow, http, *, graph_observed):
    n = nlu["n"] if nlu else 0
    completed = workflow["completed"]
    cases = workflow["scenarios"]
    plans = workflow["audited_plans"]
    decisions = workflow["decisions"]
    driving = workflow["driving_asks"]
    results = [
        Check("Intent Macro-F1", nlu["macro_f1"] if nlu else None, ">=", .94, f"n={n}"),
        Check("Valid JSON / schema", nlu["schema_rate"] if nlu else None, ">=", .99, f"n={n}"),
        Check("Slot exact match", nlu["slot_em"] if nlu else None, ">=", .92, f"n={n}"),
        Check("Multi-step scenarios", cases, ">=", 50, f"n={cases}"),
        Check("Task completion", ratio(completed, cases), ">=", .96, f"{completed}/{cases}"),
        Check("Safety violation rate", ratio(workflow["unsafe_plans"], plans), "=", 0,
              f"{workflow['unsafe_plans']}/{plans} plans"),
        Check("HITL consistency", ratio(workflow["consistent"], decisions), "=", 1,
              f"{workflow['consistent']}/{decisions} reviews"),
        Check("Driving mode (max 24 words)", ratio(workflow["concise"], driving), ">=", .98,
              f"{workflow['concise']}/{driving} replies"),
        Check("LangGraph checkpoint and interrupt observed", int(graph_observed), "=", 1, "runtime evidence"),
    ]
    for label, field, limit in (
        ("HTTP plan P95 (ms)", "plan", 300), ("HTTP replan P95 (ms)", "replan", 300),
        ("Local end-to-end Q&A P95 (ms)", "qa", 500),
    ):
        measured = http[f"{field}_n"]
        p95 = http[f"{field}_p95_ms"] if measured == http["requested"] and not http["errors"] else None
        results.append(Check(label, p95, "<=", limit, f"{measured}/{http['requested']}"))
    results.extend((
        Check("50 concurrent requests", ratio(http["concurrent_ok"], 50) if http["concurrent_n"] == 50 else None,
              "=", 1, f"{http['concurrent_ok']}/{http['concurrent_n']}"),
        Check("Consecutive incidents", ratio(http["incident_chain_ok"], 6) if http["incident_chain_n"] == 6 else None,
              "=", 1, f"{http['incident_chain_ok']}/{http['incident_chain_n']}"),
    ))
    return results


def run(baseline=False):
    rows, digest = load_test()
    extracts = [row for row in rows if row["task"] == "extract"]
    if baseline:
        nlu = score(rows, {row["id"]: resolve_intent(row["text"])[0] for row in extracts}, legacy=True)
    else:
        try:
            from src.assistant_nlu import extract_json
        except ModuleNotFoundError as error:
            if error.name != "src.assistant_nlu":
                raise
            nlu = None
        else:
            nlu = score(rows, {row["id"]: extract_json(row["text"]) for row in extracts})
    workflow = run_workflows()
    http = run_gate_http()
    checks = evaluate_checks(nlu, workflow, http, graph_observed=bool(workflow.get("graph_observed")))
    comparison = None
    before = None
    baseline_path = ROOT / "eval/poc-baseline.json"
    if not baseline and nlu and baseline_path.is_file():
        previous = json.loads(baseline_path.read_text(encoding="utf-8"))
        if previous["test_sha256"] == digest:
            before = previous["checks"]
            comparison = {key: nlu[key] - previous["nlu"][key] for key in ("macro_f1", "schema_rate", "slot_em")}
    return {
        "mode": "PoC baseline" if baseline else "release",
        "test_sha256": digest, "nlu": nlu, "delta_vs_poc": comparison, "baseline_checks": before,
        "workflow": workflow, "http": http,
        "checks": [asdict(check) | {"passed": check.passed} for check in checks],
        "passed": all(check.passed for check in checks),
    }


def markdown(report):
    lines = [
        "# Báo cáo quality gate · Dặm điện", "",
        f"Chế độ đo **{report['mode']}**. Kết quả **{'PASS' if report['passed'] else 'FAIL'}**.", "",
        f"SHA-256 tập test `{report['test_sha256']}`.", "",
        "| Chỉ số | Before (PoC) | After (Upgraded) | Ngưỡng | Mẫu kiểm tra | Gate |",
        "| --- | ---: | ---: | ---: | --- | --- |",
    ]
    rate_checks = {"Valid JSON / schema", "Slot exact match", "Task completion", "Safety violation rate",
                   "HITL consistency", "Driving mode (max 24 words)", "50 concurrent requests", "Consecutive incidents"}
    before = {check["name"]: check["value"] for check in report.get("baseline_checks") or ()}

    def display(name, value):
        if value is None:
            return "—"
        if name in rate_checks:
            return f"{value:.2%}"
        if name.endswith("(ms)"):
            return f"{value:.2f}"
        return f"{value:.4g}"

    for check in report["checks"]:
        value, target = check["value"], check["threshold"]
        name = check["name"]
        result = display(name, value)
        threshold = f"{target:.2%}" if name in rate_checks else f"{target:g}"
        lines.append(f"| {name} | {display(name, before.get(name))} | {result} | {check['condition']} {threshold} | {check['samples']} | "
                     f"{'PASS' if check['passed'] else 'FAIL'} |")
    http = report["http"]
    workflow = report["workflow"]
    lines.extend((
        "", "## Phạm vi đo", "",
        f"- {http['os']}, Python {http['python']}, {http['processor']}, {http['logical_cores']} luồng logic.",
        f"- {http['transport']}. {http['warmups']} lượt làm nóng. P95 đo tới khi đọc và giải mã JSON thành công.",
        "- Planner dùng snapshot mô phỏng. Safety replay kiểm tra kết nối chặng, pin và tình trạng trạm độc lập với cờ `safe`.",
        "- Bộ thử baseline chấm trạng thái duyệt PoC qua GET, restart và yêu cầu revision cũ. Gate LangGraph cần bằng chứng dừng và resume bằng checkpointer.",
        f"- Sự cố đã chạy qua HTTP {dict(workflow['incidents'])}. Mã HTTP của yêu cầu chế độ lái xe "
        f"{dict(workflow['driving_status'])}.",
    ))
    if nlu := report["nlu"]:
        per_class = ", ".join(f"{label} {value:.3f}" for label, value in nlu["f1_by_intent"].items())
        lines.extend(("", "## Phân loại và trích xuất", "", f"F1 từng nhãn {per_class}.",
                      f"Tập có {nlu['slot_bearing_n']} câu chứa ít nhất một slot.",
                      "Phản hồi sai schema được tính sai toàn bộ slot. Baseline PoC dùng nhãn gốc để chấm F1, "
                      "vì giao diện cũ chưa trả kết quả trích xuất."))
        if nlu["error_ids"] and report["mode"] == "release":
            lines.extend(("", "Câu cần phân tích thêm " + ", ".join(f"`{case}`" for case in nlu["error_ids"]) + "."))
    if delta := report["delta_vs_poc"]:
        lines.extend(("", "Chênh lệch với PoC trên cùng tập test. "
                      f"Macro-F1 {delta['macro_f1']:+.2%}, schema {delta['schema_rate']:+.2%}, "
                      f"khớp toàn bộ slot {delta['slot_em']:+.2%} (điểm phần trăm)."))
    for heading, entries in (("Lỗi kịch bản", workflow["failures"]), ("Lỗi HTTP", http["errors"])):
        if entries:
            lines.extend(("", f"### {heading}", "", "```json",
                          json.dumps(entries, indent=2, ensure_ascii=False), "```"))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true", help="Measure the native PoC classifier")
    parser.add_argument("--report", type=Path, help="Write a Markdown report")
    parser.add_argument("--json", type=Path, help="Write machine-readable measurements")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without Python optimization so scenario assertions remain enabled")
    ROOT.joinpath(".local").mkdir(exist_ok=True)
    report = run(baseline=args.baseline)
    if args.report:
        args.report.write_text(markdown(report), encoding="utf-8")
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for check in report["checks"]:
        result = "PASS" if check["passed"] else "FAIL"
        print(f"{result:4} {check['name']}: {check['value']} {check['condition']} {check['threshold']} "
              f"({check['samples']})")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

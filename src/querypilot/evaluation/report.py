"""Tổng hợp kết quả thí nghiệm #21 thành bảng Markdown.

Chạy: python -m querypilot.evaluation.report eval/results/ablation-2026-12-08
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .scoring import bootstrap_diff_ci, majority, mcnemar_exact, wilson_ci

BASELINE = "full"
ORDER = [
    "full_bare",
    "full",
    "rag_columns",
    "rag_tables",
    "rag_columns_fewshot",
    "full_fewshot",
]
TIERS = ["easy", "medium", "hard", "followup"]


def load(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def fmt(value: float | None, digits: int = 3) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return math.nan
    index = min(len(ordered) - 1, max(0, math.ceil(q * len(ordered)) - 1))
    return ordered[index]


def paired_sample_size(
    discordant: float, delta: float, z_alpha: float = 1.96, z_beta: float = 0.8416
) -> int:
    """Cỡ mẫu cho kiểm định McNemar với tỷ lệ cặp bất đồng và chênh lệch mong muốn, công thức Connor 1987."""
    if discordant <= delta**2 or delta <= 0:
        return 0
    n = (
        z_alpha * math.sqrt(discordant) + z_beta * math.sqrt(discordant - delta**2)
    ) ** 2 / delta**2
    return math.ceil(n)


def stability(
    records: list[dict], item_ids: list[str], runs: int
) -> tuple[int, int, list[str]]:
    """Trả về số câu ổn định, số câu được đo và các câu có lượt không cho kết quả."""
    by_item: dict[str, list[str | None]] = defaultdict(list)
    for r in records:
        by_item[r["item_id"]].append(r.get("result_hash"))
    measured = stable = 0
    no_result: list[str] = []
    for item in item_ids:
        digests = by_item[item]
        if len(digests) != runs or any(d is None for d in digests):
            no_result.append(item)
            continue
        measured += 1
        stable += len(set(digests)) == 1
    return stable, measured, no_result


def coverage(
    records: list[dict], configs: list[str], item_ids: list[str], runs: int
) -> dict[str, list[tuple[str, str, int]]]:
    """Đối chiếu khóa (config, item_id, run) đã ghi với danh sách dự kiến."""
    seen = Counter((r["config"], r["item_id"], r["run"]) for r in records)
    expected = {
        (c, i, n) for c in configs for i in item_ids for n in range(1, runs + 1)
    }
    return {
        "missing": sorted(expected - set(seen)),
        "duplicate": sorted(k for k, n in seen.items() if n > 1),
        "extra": sorted(set(seen) - expected),
    }


def build(out_dir: Path, runs: int | None = None) -> str:
    """Tổng hợp. runs giới hạn số lần chạy được tính, dùng khi hạn mức chưa đủ cho mọi lần."""
    records = load(out_dir / "records.jsonl")
    retrieval = load(out_dir / "retrieval.jsonl")
    meta = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))
    if runs is not None:
        records = [r for r in records if r["run"] <= runs]
        meta["runs"] = runs
    configs = [c for c in ORDER if any(r["config"] == c for r in records)]

    by_item: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in records:
        by_item[r["config"]][r["item_id"]].append(r)
    items = sorted({r["item_id"] for r in records})
    tier_of = {r["item_id"]: r["tier"] for r in records}
    complete = [
        i for i in items if all(len(by_item[c][i]) == meta["runs"] for c in configs)
    ]

    def correct_major(config: str) -> dict[str, bool]:
        return {
            i: majority([r["correct"] for r in by_item[config][i]]) for i in complete
        }

    lines: list[str] = []
    expected_items = meta.get("item_ids") or sorted({r["item_id"] for r in retrieval})
    expected_configs = [c["name"] for c in meta.get("configs", [])] or configs
    gaps = coverage(records, expected_configs, expected_items, meta["runs"])
    if any(gaps.values()):
        lines.append(
            "> **BẢN TẠM, không dùng làm số liệu chính thức.** Tập lượt chạy chưa khớp dự kiến."
        )
        for label, key in (
            ("Thiếu", "missing"),
            ("Trùng", "duplicate"),
            ("Thừa", "extra"),
        ):
            if gaps[key]:
                names = ", ".join(f"{c}/{i}/{n}" for c, i, n in gaps[key])
                lines.append(f"> {label} {len(gaps[key])}: {names}")
        lines.append("")
    lines.append(
        f"Mô hình sinh SQL `{meta['llm_model']}`, embedding `{meta['embedding_model']}`. "
        f"{len(complete)} lượt có đáp án, {meta['runs']} lần chạy mỗi cấu hình. EX đo tầng sinh SQL với câu hỏi đã viết lại độc lập, câu mơ hồ đánh giá riêng."
    )
    lines.append("")
    lines.append("### Kết quả cuối")
    lines.append("")
    lines.append(
        "| Cấu hình | EX đa số 3 lần | KTC 95% | EX trung bình 3 lần | SQL chạy được | Qua bộ kiểm tra Backend "
        "| Consistency@3 | Token vào TB | Token ra TB | Độ trễ LLM p50 | Độ trễ LLM p95 |"
    )
    lines.append(
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    )
    summary: dict[str, dict] = {}
    unstable_notes: list[str] = []
    for c in configs:
        major = correct_major(c)
        rs = [r for i in complete for r in by_item[c][i]]
        k = sum(major.values())
        lo, hi = wilson_ci(k, len(complete))
        mean_ex = statistics.mean(r["correct"] for r in rs)
        executed = statistics.mean(r.get("status") == "executed" for r in rs)
        product = statistics.mean(bool(r.get("product_validator_pass")) for r in rs)
        stable, measured, no_result = stability(rs, complete, meta["runs"])
        if no_result:
            unstable_notes.append(
                f"- `{c}` có {len(no_result)} câu có lượt không trả kết quả: {', '.join(no_result)}."
            )
        prompt = [r["prompt_tokens"] for r in rs if r.get("prompt_tokens") is not None]
        completion = [
            r["completion_tokens"] for r in rs if r.get("completion_tokens") is not None
        ]
        latency = [r["llm_ms"] for r in rs if r.get("llm_ms") is not None]
        summary[c] = {
            "major": major,
            "prompt": statistics.mean(prompt) if prompt else math.nan,
        }
        lines.append(
            f"| `{c}` | {k}/{len(complete)} = {pct(k / len(complete))} | {lo:.1f}–{hi:.1f}% | {pct(mean_ex)} "
            f"| {pct(executed)} | {pct(product)} | {f'{stable}/{measured}' if measured else '—'} | {statistics.mean(prompt):,.0f} "
            f"| {statistics.mean(completion):,.0f} | {percentile(latency, 0.5) / 1000:.1f} s "
            f"| {percentile(latency, 0.95) / 1000:.1f} s |"
        )
    lines.append("")

    if unstable_notes:
        lines += [*unstable_notes, ""]

    if BASELINE in configs:
        lines.append(f"### So từng câu với baseline `{BASELINE}`")
        lines.append("")
        lines.append(
            "| Cấu hình | Chênh EX | KTC 95% bootstrap | Chỉ cấu hình này đúng | Chỉ baseline đúng "
            "| p McNemar | Chênh token vào |"
        )
        lines.append("| :--- | ---: | ---: | ---: | ---: | ---: | ---: |")
        base = summary[BASELINE]["major"]
        for c in configs:
            if c == BASELINE:
                continue
            mine = summary[c]["major"]
            b = sum(mine[i] and not base[i] for i in complete)
            d = sum(base[i] and not mine[i] for i in complete)
            diff = (sum(mine.values()) - sum(base.values())) / len(complete) * 100
            lo, hi = bootstrap_diff_ci(
                [base[i] for i in complete], [mine[i] for i in complete]
            )
            token = summary[c]["prompt"] / summary[BASELINE]["prompt"] - 1
            lines.append(
                f"| `{c}` | {diff:+.1f} điểm | {lo:+.1f} đến {hi:+.1f} | {b} | {d} "
                f"| {mcnemar_exact(b, d):.3f} | {token * 100:+.0f}% |"
            )
        lines.append("")

    lines.append("### EX theo mức độ, đa số 3 lần")
    lines.append("")
    tiers = [t for t in TIERS if any(tier_of[i] == t for i in complete)]
    lines.append(
        "| Cấu hình | "
        + " | ".join(f"{t} ({sum(tier_of[i] == t for i in complete)})" for t in tiers)
        + " |"
    )
    lines.append("| :--- |" + " ---: |" * len(tiers))
    for c in configs:
        major = summary[c]["major"]
        cells = []
        for t in tiers:
            ids = [i for i in complete if tier_of[i] == t]
            cells.append(f"{sum(major[i] for i in ids)}/{len(ids)}")
        lines.append(f"| `{c}` | " + " | ".join(cells) + " |")
    lines.append("")

    lines.append("### Truy xuất, tất định nên đo một lần")
    lines.append("")
    lines.append(
        "| Cấu hình | Recall bảng | Precision bảng | F1 bảng | Recall cột | Precision cột | F1 cột "
        "| Context Precision | Lượt thiếu bảng | Số cột TB | Ký tự ngữ cảnh TB |"
    )
    lines.append(
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    )
    by_config: dict[str, list[dict]] = defaultdict(list)
    for r in retrieval:
        if r["item_id"] in complete:
            by_config[r["config"]].append(r)
    for c in configs:
        rs = by_config[c]
        cps = [r["context_precision"] for r in rs if r["context_precision"] is not None]
        lines.append(
            f"| `{c}` | {fmt(statistics.mean(r['table_recall'] for r in rs))} "
            f"| {fmt(statistics.mean(r['table_precision'] for r in rs))} "
            f"| {fmt(statistics.mean(r['table_f1'] for r in rs))} "
            f"| {fmt(statistics.mean(r['column_recall'] for r in rs))} "
            f"| {fmt(statistics.mean(r['column_precision'] for r in rs))} "
            f"| {fmt(statistics.mean(r['column_f1'] for r in rs))} "
            f"| {fmt(statistics.mean(cps) if cps else None)} "
            f"| {sum(bool(r['missing_tables']) for r in rs)} "
            f"| {statistics.mean(r['n_columns'] for r in rs):.1f} "
            f"| {statistics.mean(r['context_chars'] for r in rs):,.0f} |"
        )
    lines.append("")

    if BASELINE in configs:
        base = summary[BASELINE]["major"]
        discordant = []
        for c in configs:
            if c != BASELINE:
                mine = summary[c]["major"]
                discordant.append(
                    sum(mine[i] != base[i] for i in complete) / len(complete)
                )
        p_d = max(discordant) if discordant else 0.0
        lines.append("### Cỡ mẫu cần để phát hiện chênh lệch")
        lines.append("")
        lines.append(
            f"Tỷ lệ cặp bất đồng lớn nhất quan sát được là {p_d * 100:.1f}%. "
            "Số câu cần để McNemar hai phía, alpha 0,05, power 0,8 phát hiện chênh lệch:"
        )
        lines.append("")
        lines.append("| Chênh lệch EX | Số câu cần |")
        lines.append("| ---: | ---: |")
        for delta in (0.05, 0.10, 0.15, 0.20):
            n = paired_sample_size(max(p_d, delta + 0.01), delta)
            lines.append(f"| {delta * 100:.0f} điểm | {n} |")
        lines.append("")

    lines.append("### Lượt sai theo cấu hình, đa số 3 lần")
    lines.append("")
    for c in configs:
        wrong = [i for i in complete if not summary[c]["major"][i]]
        statuses = defaultdict(int)
        for i in complete:
            for r in by_item[c][i]:
                statuses[r.get("status", "?")] += 1
        status_text = ", ".join(f"{k} {v}" for k, v in sorted(statuses.items()))
        lines.append(
            f"- `{c}` sai {len(wrong)}: {', '.join(wrong) or 'không có'}. Trạng thái: {status_text}."
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    target = Path(sys.argv[1])
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else None
    text = build(target, runs)
    name = f"summary-run{runs}.md" if runs else "summary.md"
    (target / name).write_text(text, encoding="utf-8")
    print(text)

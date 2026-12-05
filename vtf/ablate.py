"""Controlled log-axis ablation: re-render stress bar/line tasks with a linear axis."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from .evaluate import evaluate
from .tasks import DIFF, POOLS, load_tasks, render_bar, render_line
from .verify import verify_dataset


def _infer_title_ylabel(family: str, labels: list[str]) -> tuple[str, str]:
    if family == "line":
        return "Trend over time", "Value"
    lbl_set = set(labels)
    for _, (pool, title, ylabel) in POOLS.items():
        if lbl_set.issubset(pool):
            return title, ylabel
    return "Chart", "Value"


def build_ablation(dataset_dir="data", out_dir="data/ablation", n: int = 60, seed: int = 0):
    dataset_dir = Path(dataset_dir)
    out_dir = Path(out_dir)
    (out_dir / "images").mkdir(parents=True, exist_ok=True)

    tasks = load_tasks(dataset_dir / "verified.jsonl")
    pool = [t for t in tasks if t["difficulty"] == "stress" and t["family"] in ("bar", "line")]
    rng = random.Random(seed)
    chosen = rng.sample(pool, min(n, len(pool)))

    cfg_lin = {**DIFF["stress"], "log": False}
    ablation_tasks = []
    for orig in chosen:
        t = json.loads(json.dumps(orig))
        fam = t["family"]
        labels = t["data"]["labels"]
        values = t["data"]["values"]
        title, ylabel = _infer_title_ylabel(fam, labels)
        img_rel = f"images/{t['id']}.png"
        img_path = str(out_dir / img_rel)
        r_rng = random.Random(t.get("seed") or t["id"])
        if fam == "bar":
            meta, _ = render_bar(r_rng, labels, values, cfg_lin, title, ylabel, img_path)
        else:
            distractor = t["data"].get("distractor")
            names = [t["data"].get("series") or "Series A", t["data"].get("distractor_name") or "Series B"]
            meta, _ = render_line(r_rng, labels, values, distractor, names, cfg_lin, title, ylabel, img_path)
        t["image"] = img_rel
        t["meta"] = meta
        ablation_tasks.append(t)

    with open(out_dir / "tasks.jsonl", "w") as f:
        for t in ablation_tasks:
            f.write(json.dumps(t) + "\n")

    summary = verify_dataset(out_dir)
    print(f"ablation built: {len(ablation_tasks)} tasks in {out_dir}; "
          f"pixel verification: {summary['accepted']}/{summary['total']} ({summary['agreement']:.1%})")
    return summary


def _mcnemar_exact_p(b: int, c: int) -> float:
    m = b + c
    if m == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(m, i) for i in range(k + 1)) / (2 ** m)
    return min(1.0, 2.0 * tail)


def eval_ablation(dataset_dir="data", out_dir="data/ablation", spec: str = "", workers: int = 1):
    dataset_dir = Path(dataset_dir)
    out_dir = Path(out_dir)
    lin_rows = evaluate(out_dir, spec, workers=workers, tasks_file="verified.jsonl")
    lin_by_id = {r["id"]: r for r in lin_rows}

    safe = spec.replace(":", "_").replace("/", "_")
    main_res = dataset_dir / "results" / f"{safe}.jsonl"
    log_by_id = {}
    if main_res.exists():
        log_by_id = {r["id"]: r for r in map(json.loads, open(main_res)) if r.get("error") is None}

    missing = [tid for tid in lin_by_id if tid not in log_by_id]
    if missing:
        log_tasks = [t for t in load_tasks(dataset_dir / "verified.jsonl") if t["id"] in set(missing)]
        tmp_tasks = out_dir / "log_subset_tasks.jsonl"
        tmp_tasks.write_text("\n".join(json.dumps(t) for t in log_tasks) + "\n")
        extra = evaluate(dataset_dir, spec, out_path=out_dir / f"{safe}_log.jsonl",
                         workers=workers, tasks_file=str(tmp_tasks.resolve()))
        for r in extra:
            log_by_id[r["id"]] = r

    both_ok = log_only = lin_only = both_bad = 0
    for tid, lr in lin_by_id.items():
        gr = log_by_id[tid]
        a, b_ok = bool(gr["correct"]), bool(lr["correct"])
        if a and b_ok:
            both_ok += 1
        elif a and not b_ok:
            log_only += 1
        elif not a and b_ok:
            lin_only += 1
        else:
            both_bad += 1

    n = len(lin_by_id)
    log_acc = (both_ok + log_only) / max(1, n)
    lin_acc = (both_ok + lin_only) / max(1, n)
    p_val = _mcnemar_exact_p(log_only, lin_only)
    rep = {
        "model": spec, "n": n,
        "log_correct": both_ok + log_only, "log_acc": round(log_acc, 4),
        "linear_correct": both_ok + lin_only, "linear_acc": round(lin_acc, 4),
        "both_correct": both_ok, "log_only": log_only, "linear_only": lin_only, "both_wrong": both_bad,
        "mcnemar_p": round(p_val, 4),
    }
    (out_dir / "ablation_report.json").write_text(json.dumps(rep, indent=2))
    print(f"\nLog-axis ablation ({spec}, n={n} pairs):")
    print(f"  log accuracy:    {both_ok + log_only}/{n} ({log_acc:.1%})")
    print(f"  linear accuracy: {both_ok + lin_only}/{n} ({lin_acc:.1%})")
    print(f"  paired counts:   both_ok={both_ok}, log_only={log_only}, linear_only={lin_only}, both_wrong={both_bad}")
    print(f"  McNemar exact p: {p_val:.4f}")
    return rep

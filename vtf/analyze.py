"""Failure analysis: where does a model succeed or struggle?"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ORDER = ["easy", "medium", "hard", "expert", "stress"]


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def load_results(paths):
    rows = []
    for p in paths:
        rows += [json.loads(l) for l in open(p) if l.strip()]
    return [r for r in rows if not r.get("error")]


def group(rows, keys):
    g = defaultdict(lambda: [0, 0])
    for r in rows:
        k = tuple(r[x] for x in keys)
        g[k][0] += r["correct"]
        g[k][1] += 1
    return g


def md_table(rows, keys, title):
    g = group(rows, ["model"] + keys)
    lines = [f"### {title}", "", "| model | " + " | ".join(keys) + " | n | accuracy (95% CI) |",
             "|---|" + "---|" * (len(keys) + 2)]
    for k in sorted(g):
        c, n = g[k]
        p, lo, hi = wilson(c, n)
        lines.append("| " + " | ".join(map(str, k)) + f" | {n} | {p:.1%} ({lo:.1%}-{hi:.1%}) |")
    return "\n".join(lines) + "\n"


def plot_family_difficulty(rows, path):
    rows = [r for r in rows if r["model"] != "file:claude_in_session"]
    models = sorted({r["model"] for r in rows})
    fams = sorted({r["family"] for r in rows})
    fig, axes = plt.subplots(1, len(fams), figsize=(4.2 * len(fams), 3.8), sharey=True)
    axes = [axes] if len(fams) == 1 else axes
    width = 0.8 / max(1, len(models))
    for ax, fam in zip(axes, fams):
        for mi, m in enumerate(models):
            ys, errs = [], []
            for d in ORDER:
                sub = [r for r in rows if r["model"] == m and r["family"] == fam and r["difficulty"] == d]
                p, lo, hi = wilson(sum(r["correct"] for r in sub), len(sub))
                ys.append(p if sub else 0.0)
                errs.append((max(0.0, p - lo), max(0.0, hi - p)))
            xs = [i + (mi - (len(models) - 1) / 2) * width for i in range(len(ORDER))]
            ax.bar(xs, ys, width * 0.92, yerr=list(zip(*errs)), label=m, capsize=2)
        ax.set_xticks(range(len(ORDER)))
        ax.set_xticklabels(ORDER)
        ax.set_title(f"{fam} charts")
        ax.set_ylim(0, 1.05)
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("accuracy")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=len(l), fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_heatmap(rows, path, model):
    """Question-type x difficulty accuracy for ONE model."""
    rows = [r for r in rows if r["model"] == model]
    import numpy as np
    fams_q = sorted({(r["family"], r["qtype"]) for r in rows})
    mat = np.zeros((len(fams_q), len(ORDER)))
    for i, (f, q) in enumerate(fams_q):
        for j, d in enumerate(ORDER):
            sub = [r for r in rows if r["family"] == f and r["qtype"] == q and r["difficulty"] == d]
            mat[i, j] = sum(r["correct"] for r in sub) / max(1, len(sub))
    fig, ax = plt.subplots(figsize=(4.6, 0.38 * len(fams_q) + 1.4))
    im = ax.imshow(mat, vmin=0, vmax=1, cmap="viridis", aspect="auto")
    ax.set_xticks(range(len(ORDER)))
    ax.set_xticklabels(ORDER)
    ax.set_yticks(range(len(fams_q)))
    ax.set_yticklabels([f"{f}: {q}" for f, q in fams_q], fontsize=8)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.text(j, i, f"{mat[i, j]:.0%}", ha="center", va="center", fontsize=8,
                    color="white" if mat[i, j] < 0.6 else "black")
    fig.colorbar(im, ax=ax, fraction=0.04)
    ax.set_title(f"{model}\naccuracy by question type x difficulty", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def _acc(sub):
    return sum(r["correct"] for r in sub) / len(sub) if sub else None


def _headline_finding(model, m_rows, has_ablation=False):
    candidates = []
    t_yes = [r for r in m_rows if r.get("trunc") is True]
    t_no = [r for r in m_rows if r.get("trunc") is False]
    if t_yes and t_no:
        a1, a0 = _acc(t_yes), _acc(t_no)
        candidates.append(((a0 - a1) * 100, f"loses {(a0 - a1) * 100:.1f} percentage points when the y-axis is truncated ({a1:.1%} vs {a0:.1%})"))
    l_yes = [r for r in m_rows if r.get("log") is True]
    l_no = [r for r in m_rows if r.get("log") is False]
    if l_yes and l_no:
        a1, a0 = _acc(l_yes), _acc(l_no)
        note = "" if has_ablation else " (confounded with stress tier and bar/line family)"
        candidates.append(((a0 - a1) * 100, f"loses {(a0 - a1) * 100:.1f} percentage points on log-scale charts ({a1:.1%} vs {a0:.1%}){note}"))
    easy = [r for r in m_rows if r["difficulty"] == "easy"]
    hardest = [r for r in m_rows if r["difficulty"] == "stress"] or [r for r in m_rows if r["difficulty"] == "expert"]
    if easy and hardest:
        ae, ah = _acc(easy), _acc(hardest)
        tier_name = hardest[0]["difficulty"]
        candidates.append(((ae - ah) * 100, f"drops {(ae - ah) * 100:.1f} percentage points from easy to {tier_name} ({ae:.1%} to {ah:.1%})"))
    best = max(candidates, key=lambda x: x[0]) if candidates else None
    if best and best[0] >= 3.0:
        return f"- **{model}**: {best[1]}."
    acc = _acc(m_rows) or 0.0
    return f"- **{model}**: {acc:.1%} overall across {len(m_rows)} tasks with no major axis or tier drop."


def analyze(result_paths, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = load_results(result_paths)
    if not rows:
        raise SystemExit("no scored rows found")
    md = ["# Evaluation report", ""]
    overall = group(rows, ["model"])
    has_ablation = (out_dir.parent / "ablation" / "ablation_report.json").exists()
    md += ["### Headline findings", ""]
    for m in sorted({r["model"] for r in rows}):
        md.append(_headline_finding(m, [r for r in rows if r["model"] == m], has_ablation=has_ablation))
    md.append("")
    md += ["### Overall", "", "| model | n | accuracy (95% CI) |", "|---|---|---|"]
    for (m,), (c, n) in sorted(overall.items()):
        p, lo, hi = wilson(c, n)
        md.append(f"| {m} | {n} | {p:.1%} ({lo:.1%}-{hi:.1%}) |")
    md.append("")
    md += [md_table(rows, ["family"], "By chart family"), md_table(rows, ["difficulty"], "By difficulty"),
           md_table(rows, ["family", "qtype"], "By question type")]
    # graded signal: how far off are numeric answers, even when inside tolerance
    num = [r for r in rows if r.get("abs_err") is not None]
    if num:
        md += ["### Mean absolute error on numeric tasks", "", "| model | difficulty | n | MAE |", "|---|---|---|---|"]
        gm = defaultdict(list)
        for r in num:
            gm[(r["model"], r["difficulty"])].append(r["abs_err"])
        for k in sorted(gm, key=lambda k: (k[0], ORDER.index(k[1]) if k[1] in ORDER else 99)):
            md.append(f"| {k[0]} | {k[1]} | {len(gm[k])} | {sum(gm[k]) / len(gm[k]):.2f} |")
        md.append("")
    # error taxonomy breakdown
    err_types = ["runner_up", "wrong_label", "off_by_gt_10pct", "off_by_le_10pct", "unparseable"]
    wrong = [r for r in rows if not r["correct"] and r.get("error_type")]
    if wrong:
        md += ["### Error breakdown", "",
               "| model | wrong | " + " | ".join(err_types) + " |",
               "|---|---|" + "---|" * len(err_types)]
        for m in sorted({r["model"] for r in rows}):
            mw = [r for r in wrong if r["model"] == m]
            if not mw:
                continue
            counts = [str(sum(1 for r in mw if r.get("error_type") == et)) for et in err_types]
            md.append(f"| {m} | {len(mw)} | " + " | ".join(counts) + " |")
        md.append("")
    # biggest weaknesses
    g = group(rows, ["model", "family", "qtype", "difficulty"])
    worst = sorted(((c / n, n, k) for k, (c, n) in g.items() if n >= 5))[:8]
    md += ["### Weakest cells (n >= 5)", ""]
    md += [f"- {k[0]} | {k[1]} / {k[2]} / {k[3]}: {a:.0%} (n={n})" for a, n, k in worst]
    (out_dir / "report.md").write_text("\n".join(md) + "\n")
    plot_family_difficulty(rows, out_dir / "accuracy_by_family_difficulty.png")
    n_maps = 0
    for m in sorted({r["model"] for r in rows}):
        n = sum(1 for r in rows if r["model"] == m)
        if m != "oracle" and n >= 150:      # smaller runs leave most cells with 0-1 tasks
            plot_heatmap(rows, out_dir / f"heatmap_{m.replace(':', '_').replace('/', '_')}.png", m)
            n_maps += 1
    print(f"wrote {out_dir}/report.md, 1 chart and {n_maps} per-model heatmap(s)")


def failures_gallery(dataset_dir, model_name: str, n: int = 30):
    """Write a self-contained HTML gallery of wrong answers ordered by hardest tiers first."""
    import base64
    import html as _html

    dataset_dir = Path(dataset_dir)
    safe = model_name.replace(":", "_").replace("/", "_")
    res_path = dataset_dir / "results" / f"{safe}.jsonl"
    if not res_path.exists():
        res_path = dataset_dir / "results" / f"{model_name}.jsonl"
    rows = [json.loads(l) for l in open(res_path) if l.strip()]
    rows = [r for r in rows if not r.get("error") and not r.get("correct")]

    tier_rank = {d: i for i, d in enumerate(reversed(ORDER))}
    rows.sort(key=lambda r: (tier_rank.get(r.get("difficulty"), 99), r.get("id", "")))

    tasks_by_id = {}
    vpath = dataset_dir / "verified.jsonl"
    if vpath.exists():
        tasks_by_id = {t["id"]: t for t in map(json.loads, open(vpath)) if t}

    out_path = dataset_dir / "report" / f"failures_{safe}.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    style = ("<style>body{font:14px sans-serif;margin:20px}"
             ".grid{display:flex;flex-wrap:wrap;gap:14px}"
             ".card{width:460px;border:1px solid #ddd;border-radius:6px;padding:10px;background:#fafafa}"
             ".card img{width:100%;border:1px solid #eee}"
             ".meta{font-size:12px;color:#555;margin-bottom:6px}"
             ".err{display:inline-block;padding:2px 6px;border-radius:4px;background:#fde8e8;color:#9b1c1c;font-weight:bold}</style>")

    if not rows:
        out_path.write_text(f"<!doctype html><html><head><meta charset=utf-8>{style}</head><body>"
                            f"<h2>Failures gallery: {_html.escape(model_name)}</h2>"
                            f"<p>No wrong answers! All scored tasks were answered correctly.</p></body></html>")
        print(f"wrote {out_path} (0 failures)")
        return out_path

    cards = []
    for r in rows[:n]:
        t = tasks_by_id.get(r["id"], {})
        img_uri = ""
        if t.get("image") and (dataset_dir / t["image"]).exists():
            b64 = base64.b64encode((dataset_dir / t["image"]).read_bytes()).decode()
            img_uri = f"data:image/png;base64,{b64}"
        q = _html.escape(t.get("question", r["id"]))
        et = _html.escape(str(r.get("error_type") or "wrong"))
        cards.append(
            f"<div class=card>"
            f"<div class=meta><b>{_html.escape(r['id'])}</b> | tier: <b>{_html.escape(r['difficulty'])}</b> | "
            f"<span class=err>{et}</span></div>"
            + (f"<img src='{img_uri}'>" if img_uri else "")
            + f"<p><b>Q:</b> {q}<br>"
            f"<b>Ground truth:</b> {_html.escape(str(r['answer']))}<br>"
            f"<b>Model response:</b> {_html.escape(str(r.get('response', '')))}</p></div>"
        )
    out_path.write_text(
        f"<!doctype html><html><head><meta charset=utf-8>{style}</head><body>"
        f"<h2>Failures gallery: {_html.escape(model_name)} ({min(n, len(rows))} of {len(rows)} wrong)</h2>"
        f"<div class=grid>{''.join(cards)}</div></body></html>"
    )
    print(f"wrote {out_path} ({min(n, len(rows))} failures)")
    return out_path


def _load_model_map(dataset_dir: Path, model_name: str):
    safe = model_name.replace(":", "_").replace("/", "_")
    p = dataset_dir / "results" / f"{safe}.jsonl"
    if not p.exists():
        p = dataset_dir / "results" / f"{model_name}.jsonl"
    rows = [json.loads(l) for l in open(p) if l.strip()]
    return {r["id"]: r for r in rows if not r.get("error")}


def shared_failures(dataset_dir, model_a: str, model_b: str, sample: int = 400, seed: int = 0):
    """Compare two models on the same stratified subset and write shared_failures.html."""
    import base64
    import html as _html
    from .evaluate import stratified_sample
    from .tasks import derive, load_tasks
    from .verify import recover

    dataset_dir = Path(dataset_dir)
    tasks = load_tasks(dataset_dir / "verified.jsonl")
    if sample and sample > 0:
        tasks = stratified_sample(tasks, sample, seed=seed)
    tasks_by_id = {t["id"]: t for t in tasks}

    map_a = _load_model_map(dataset_dir, model_a)
    map_b = _load_model_map(dataset_dir, model_b)
    common = [tid for tid in tasks_by_id if tid in map_a and tid in map_b]

    both_right = only_a_wrong = only_b_wrong = 0
    both_wrong_ids = []
    for tid in common:
        ok_a = bool(map_a[tid]["correct"])
        ok_b = bool(map_b[tid]["correct"])
        if ok_a and ok_b:
            both_right += 1
        elif not ok_a and ok_b:
            only_a_wrong += 1
        elif ok_a and not ok_b:
            only_b_wrong += 1
        else:
            both_wrong_ids.append(tid)

    tier_rank = {d: i for i, d in enumerate(reversed(ORDER))}
    both_wrong_ids.sort(key=lambda tid: (tier_rank.get(tasks_by_id[tid]["difficulty"], 99), tid))

    print(f"shared-failures ({model_a} vs {model_b}, n={len(common)}):")
    print(f"  both-right:   {both_right}")
    print(f"  only-A-wrong: {only_a_wrong} ({model_a})")
    print(f"  only-B-wrong: {only_b_wrong} ({model_b})")
    print(f"  both-wrong:   {len(both_wrong_ids)}")

    out_path = dataset_dir / "report" / "shared_failures.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    style = ("<style>body{font:14px sans-serif;margin:20px}"
             ".bar{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:1px solid #ddd;margin-bottom:14px;z-index:9}"
             ".grid{display:flex;flex-wrap:wrap;gap:14px}"
             ".card{width:480px;border:1px solid #ddd;border-radius:6px;padding:10px;background:#fafafa}"
             ".card img{width:100%;border:1px solid #eee}"
             ".meta{font-size:12px;color:#555;margin-bottom:6px}"
             ".err{display:inline-block;padding:2px 6px;border-radius:4px;background:#fde8e8;color:#9b1c1c;font-weight:bold}</style>")

    def _fmt_model(mname, r, t):
        et = str(r.get("error_type") or "wrong")
        extra = ""
        if t["answer_type"] == "number":
            if r.get("abs_err") is not None and t.get("tol"):
                extra = f" ({r['abs_err'] / t['tol']:.1f}x tolerance)"
        elif et == "runner_up":
            extra = " (runner-up)"
        return (f"<b>{_html.escape(mname)}:</b> {_html.escape(str(r.get('response', '')))} "
                f"<span class=err>{_html.escape(et)}{_html.escape(extra)}</span>")

    cards = []
    for tid in both_wrong_ids:
        t = tasks_by_id[tid]
        ra, rb = map_a[tid], map_b[tid]
        img_uri = ""
        rec_str = "n/a"
        if t.get("image") and (dataset_dir / t["image"]).exists():
            b64 = base64.b64encode((dataset_dir / t["image"]).read_bytes()).decode()
            img_uri = f"data:image/png;base64,{b64}"
            rec_vals = recover(t, dataset_dir)
            rec_ans = derive(t["qtype"], t["data"]["labels"], rec_vals, t["data"]["params"])
            rec_str = str(rec_ans if isinstance(rec_ans, str) else round(float(rec_ans), 2))
        cards.append(
            f"<div class=card>"
            f"<div class=meta><b>{_html.escape(tid)}</b> | tier: <b>{_html.escape(t['difficulty'])}</b></div>"
            + (f"<img src='{img_uri}'>" if img_uri else "")
            + f"<p><b>Q:</b> {_html.escape(t['question'])}<br>"
            f"<b>Ground truth:</b> {_html.escape(str(t['answer']))} (tol {t['tol']}) | "
            f"<b>Pixel-recovered:</b> {_html.escape(rec_str)}<br>"
            f"{_fmt_model(model_a, ra, t)}<br>{_fmt_model(model_b, rb, t)}</p>"
            f"<label>Review: <select class=lbl data-id='{_html.escape(tid)}'>"
            f"<option value=''>-- unlabelled --</option>"
            f"<option value='genuine model error'>genuine model error</option>"
            f"<option value='tolerance borderline'>tolerance borderline</option>"
            f"<option value='task flaw'>task flaw</option>"
            f"</select></label></div>"
        )
    js = ("<script>const K='vtf_shared_labels';let S=JSON.parse(localStorage.getItem(K)||'{}');"
          "function upd(){const c={'genuine model error':0,'tolerance borderline':0,'task flaw':0,'':0};"
          "document.querySelectorAll('.lbl').forEach(e=>{c[e.value]=(c[e.value]||0)+1;});"
          "document.getElementById('cnt').textContent="
          "`genuine: ${c['genuine model error']} | borderline: ${c['tolerance borderline']} | flaw: ${c['task flaw']} | unlabelled: ${c['']}`;}"
          "document.querySelectorAll('.lbl').forEach(e=>{if(S[e.dataset.id])e.value=S[e.dataset.id];"
          "e.addEventListener('change',()=>{S[e.dataset.id]=e.value;localStorage.setItem(K,JSON.stringify(S));upd();});});"
          "function exp(){const b=new Blob([JSON.stringify(S,null,2)],{type:'application/json'});"
          "const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='labels.json';a.click();}"
          "upd();</script>")
    body = "".join(cards) if cards else "<p>No shared failures (both-wrong = 0).</p>"
    out_path.write_text(
        f"<!doctype html><html><head><meta charset=utf-8>{style}</head><body>"
        f"<div class=bar><b>Shared failures: {_html.escape(model_a)} vs {_html.escape(model_b)}</b> "
        f"(n={len(common)}; both-right={both_right}, only-A-wrong={only_a_wrong}, "
        f"only-B-wrong={only_b_wrong}, both-wrong={len(both_wrong_ids)})<br>"
        f"<span id=cnt></span> <button onclick='exp()'>Export labels</button></div>"
        f"<div class=grid>{body}</div>{js}</body></html>"
    )
    print(f"wrote {out_path} ({len(both_wrong_ids)} shared failures)")
    return {"n": len(common), "both_right": both_right, "only_a_wrong": only_a_wrong,
            "only_b_wrong": only_b_wrong, "both_wrong": len(both_wrong_ids), "path": out_path}


def audit_summary(dataset_dir, labels_path):
    """Join human audit_labels.json with tasks.jsonl and verification_details.json."""
    from .tasks import load_tasks

    dataset_dir = Path(dataset_dir)
    labels = json.loads(Path(labels_path).read_text())
    tasks_by_id = {t["id"]: t for t in load_tasks(dataset_dir / "tasks.jsonl")}
    vdet_path = dataset_dir / "verification_details.json"
    vdet = {r["id"]: r for r in json.loads(vdet_path.read_text())} if vdet_path.exists() else {}

    rows = []
    for tid, ok in labels.items():
        t = tasks_by_id.get(tid)
        if not t:
            continue
        vd = vdet.get(tid, {})
        rec_ans = vd.get("recovered_answer")
        stored = t["answer"]
        if t["answer_type"] == "label":
            rec_eq = (rec_ans == stored)
        else:
            rec_eq = (rec_ans is not None and abs(float(rec_ans) - float(stored)) <= t["tol"] / 2.0)
        rows.append({
            "id": tid, "agree": bool(ok), "family": t["family"], "tier": t["difficulty"],
            "qtype": t["qtype"], "question": t["question"], "stored": stored, "tol": t["tol"],
            "recovered": rec_ans, "stored_eq_recovered": rec_eq,
            "is_log": bool(t.get("meta", {}).get("log", False)),
        })

    n_agree = sum(r["agree"] for r in rows)
    n_tot = len(rows)
    disagree = [r for r in rows if not r["agree"]]

    md = ["# Human Audit Summary", "", f"- **Overall:** **{n_agree} / {n_tot} agree**", ""]
    if disagree:
        md += ["## Disagreeing Tasks", "",
               "| id | family | tier | qtype | question | stored | tol | recovered | stored == recovered |",
               "|---|---|---|---|---|---|---|---|---|"]
        for r in disagree:
            md.append(f"| {r['id']} | {r['family']} | {r['tier']} | {r['qtype']} | {r['question']} | "
                      f"{r['stored']} | {r['tol']} | {r['recovered']} | {r['stored_eq_recovered']} |")
        md.append("")

    def _cnt_tbl(title, key_fn):
        g = defaultdict(lambda: [0, 0])
        for r in rows:
            k = key_fn(r)
            g[k][0 if r["agree"] else 1] += 1
        lines = [f"## By {title}", "", f"| {title} | agree | disagree |", "|---|---|---|"]
        for k in sorted(g):
            a, d = g[k]
            lines.append(f"| {k} | {a} | {d} |")
        lines.append("")
        return lines

    md += _cnt_tbl("tier", lambda r: r["tier"])
    md += _cnt_tbl("family", lambda r: r["family"])
    md += _cnt_tbl("qtype", lambda r: f"{r['family']}:{r['qtype']}")
    md += _cnt_tbl("log_axis", lambda r: "log" if r["is_log"] else "non-log")

    out_dir = dataset_dir / "validation"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "audit_summary.md"
    out_path.write_text("\n".join(md))
    print("\n".join(md))
    return {"agree": n_agree, "total": n_tot, "disagree": disagree, "path": out_path}


def failure_labels_summary(dataset_dir, labels_path):
    """Summarize exported shared-failure labels.json and write failure_labels.md."""
    dataset_dir = Path(dataset_dir)
    labels = json.loads(Path(labels_path).read_text())
    cats = ["genuine model error", "tolerance borderline", "task flaw"]
    by_cat = {c: [] for c in cats}
    for tid in sorted(labels):
        v = labels[tid]
        if v in by_cat:
            by_cat[v].append(tid)

    md = ["# Shared-Failure Review Labels", "", "| category | count | ids |", "|---|---|---|"]
    for c in cats:
        ids = by_cat[c]
        md.append(f"| {c} | {len(ids)} | {', '.join(ids) if ids else '—'} |")
    out_dir = dataset_dir / "validation"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "failure_labels.md"
    out_path.write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return {"counts": {c: len(by_cat[c]) for c in cats}, "by_cat": by_cat, "path": out_path}


def _margin_pct(t: dict):
    qt = t["qtype"]
    if qt not in ("argmax", "argmin", "max_increase"):
        return None
    vals = t["data"]["values"]
    if t["family"] == "pie":
        span = 100.0
    else:
        meta = t.get("meta", {})
        span = float(meta["ymax"] - meta["ymin"])
    if span <= 0:
        return None
    if qt == "max_increase":
        inc = sorted([vals[i + 1] - vals[i] for i in range(len(vals) - 1)], reverse=True)
        diff = inc[0] - inc[1]
    else:
        s = sorted(vals, reverse=(qt == "argmax"))
        diff = abs(s[0] - s[1])
    return 100.0 * diff / span


def _margin_bin(pct: float) -> str:
    if pct < 2.0:
        return "<2%"
    if pct < 5.0:
        return "2-5%"
    if pct <= 10.0:
        return "5-10%"
    return ">10%"


def analyze_margins(dataset_dir="data", out_dir=None, exclude_models=("oracle", "random", "file:claude_in_session")):
    """Compute accuracy vs winner/runner-up margin (% of axis range) and abs_err/tol distribution."""
    from .tasks import load_tasks

    dataset_dir = Path(dataset_dir)
    out_dir = Path(out_dir or dataset_dir / "report")
    out_dir.mkdir(parents=True, exist_ok=True)
    tasks_by_id = {t["id"]: t for t in load_tasks(dataset_dir / "verified.jsonl")}

    result_paths = sorted((dataset_dir / "results").glob("*.jsonl"))
    rows = load_results(result_paths)
    models = sorted({r["model"] for r in rows if r["model"] not in exclude_models})
    if not models:
        models = sorted({r["model"] for r in rows})

    by_model = {m: {r["id"]: r for r in rows if r["model"] == m} for m in models}
    common_ids = set.intersection(*(set(by_model[m]) for m in models)) if models else set()

    bins = ["<2%", "2-5%", "5-10%", ">10%"]

    def _margin_table(title, model_ids_map):
        lines = [f"## {title}", "", "| model | margin bin | n | accuracy (95% CI) |", "|---|---|---|---|"]
        pdata = {}
        for m in models:
            if m not in model_ids_map:
                continue
            ids = model_ids_map[m]
            by_bin = {b: [] for b in bins}
            for tid in ids:
                r = by_model[m][tid]
                t = tasks_by_id.get(tid)
                if not t:
                    continue
                mp = _margin_pct(t)
                if mp is not None:
                    by_bin[_margin_bin(mp)].append(bool(r["correct"]))
            pdata[m] = {}
            for b in bins:
                sub = by_bin[b]
                p, lo, hi = wilson(sum(sub), len(sub))
                pdata[m][b] = (len(sub), p, lo, hi)
                acc_s = f"{p:.1%} ({lo:.1%}-{hi:.1%})" if sub else "—"
                lines.append(f"| {m} | {b} | {len(sub)} | {acc_s} |")
        lines.append("")
        return lines, pdata

    def _ratio_table(title, model_ids_map):
        lines = [f"## {title}", "", "| model | tier | n | <=1x (pass) | 1-2x | >2x | unparseable |", "|---|---|---|---|---|---|---|"]
        for m in models:
            if m not in model_ids_map:
                continue
            ids = model_ids_map[m]
            for d in ORDER:
                sub = [by_model[m][tid] for tid in ids
                       if by_model[m][tid]["difficulty"] == d
                       and tasks_by_id.get(tid, {}).get("answer_type") == "number"]
                if not sub:
                    continue
                c1 = c2 = c3 = cu = 0
                for r in sub:
                    t = tasks_by_id[r["id"]]
                    if r.get("abs_err") is None:
                        cu += 1
                    else:
                        ratio = r["abs_err"] / max(1e-9, t["tol"])
                        if ratio <= 1.0:
                            c1 += 1
                        elif ratio <= 2.0:
                            c2 += 1
                        else:
                            c3 += 1
                lines.append(f"| {m} | {d} | {len(sub)} | {c1} | {c2} | {c3} | {cu} |")
        lines.append("")
        return lines

    paired_map = {m: common_ids for m in models}
    md = ["# Margin and Tolerance-Ratio Analysis", ""]
    m_lines, plot_data = _margin_table(
        f"Winner-vs-Runner-Up Margin (% of axis range, shared n={len(common_ids)} tasks)", paired_map
    )
    md += m_lines
    md += _ratio_table(f"Numeric Error / Tolerance Ratio (shared n={len(common_ids)} tasks)", paired_map)

    for m in models:
        if len(by_model[m]) > len(common_ids):
            extra_map = {m: set(by_model[m])}
            em_lines, _ = _margin_table(f"Larger Scored Set for {m} Only (n={len(by_model[m])}, non-comparative)", extra_map)
            md += em_lines
            md += _ratio_table(f"Numeric Error / Tolerance Ratio for {m} Only (n={len(by_model[m])}, non-comparative)", extra_map)

    (out_dir / "margins.md").write_text("\n".join(md))

    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    width = 0.78 / max(1, len(models))
    for mi, m in enumerate(models):
        ys, errs = [], []
        for b in bins:
            n, p, lo, hi = plot_data[m][b]
            ys.append(p if n else 0.0)
            errs.append((max(0.0, p - lo), max(0.0, hi - p)) if n else (0.0, 0.0))
        xs = [i + (mi - (len(models) - 1) / 2) * width for i in range(len(bins))]
        ax.bar(xs, ys, width * 0.9, yerr=list(zip(*errs)), label=m, capsize=3)
    ax.set_xticks(range(len(bins)))
    ax.set_xticklabels(bins)
    ax.set_xlabel(f"Winner-vs-runner-up margin (% of axis range, shared n={len(common_ids)})")
    ax.set_ylabel("Accuracy")
    ax.set_ylim(0, 1.05)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(out_dir / "margins.png", dpi=140)
    plt.close(fig)
    print(f"wrote {out_dir}/margins.md and {out_dir}/margins.png")
    return plot_data

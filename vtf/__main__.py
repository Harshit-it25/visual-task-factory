"""CLI:  python -m vtf build|eval|analyze|audit"""
import argparse
import html
import json
import random
from pathlib import Path

from .tasks import build_dataset, load_tasks


def cmd_build(a):
    s = build_dataset(a.out, per_cell=a.per_cell, seed=a.seed)
    print(f"generated {len(s)} tasks in {a.out}")
    from .verify import verify_dataset
    v = verify_dataset(a.out)
    print(f"independent pixel verification: {v['accepted']}/{v['total']} accepted "
          f"(agreement {v['agreement']:.1%}); max value error {v['max_value_error']}")


def cmd_eval(a):
    from .evaluate import evaluate
    for spec in a.model:
        evaluate(a.data, spec, limit=a.limit, sample=a.sample, workers=a.workers, max_tokens=a.max_tokens)


def cmd_analyze(a):
    from .analyze import analyze
    paths = a.results or sorted(str(p) for p in (Path(a.data) / "results").glob("*.jsonl"))
    analyze(paths, a.out or Path(a.data) / "report")


def cmd_audit(a):
    """HTML sheet for a human spot-check: image + question; answer hidden until clicked."""
    import base64
    data_dir = Path(a.data)
    tasks = load_tasks(data_dir / "verified.jsonl")
    random.Random(a.seed).shuffle(tasks)
    chosen = tasks[: a.n]
    rows = []
    for t in chosen:
        img_path = data_dir / t["image"]
        src = (f"data:image/png;base64,{base64.b64encode(img_path.read_bytes()).decode()}"
               if img_path.exists() else html.escape(t["image"]))
        rows.append(f"<div class=c><img src='{src}'><p><b>{html.escape(t['id'])}</b><br>"
                    f"{html.escape(t['question'])}<br><details><summary>ground-truth answer</summary>"
                    f"{html.escape(str(t['answer']))} (tol {t['tol']})</details>"
                    f"<label><input type=checkbox class=chk data-id='{html.escape(t['id'])}'> answer looks right</label></p></div>")
    n_tot = len(chosen)
    js = ("<script>const K='vtf_audit_agree';let S=JSON.parse(localStorage.getItem(K)||'{}');"
          f"function upd(){{const n=document.querySelectorAll('.chk:checked').length;document.getElementById('tot').textContent=n+' / {n_tot} agree';}}"
          "document.querySelectorAll('.chk').forEach(e=>{e.checked=!!S[e.dataset.id];"
          "e.addEventListener('change',()=>{S[e.dataset.id]=e.checked;localStorage.setItem(K,JSON.stringify(S));upd();});});"
          "function exp(){const b=new Blob([JSON.stringify(S,null,2)],{type:'application/json'});"
          "const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='audit_labels.json';a.click();}"
          "upd();</script>")
    (data_dir / "audit.html").write_text(
        "<style>body{font:14px sans-serif}.bar{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ddd}"
        ".c{display:inline-block;width:46%;margin:8px;vertical-align:top}img{width:100%}</style>"
        f"<div class=bar><b>Human spot-check</b> &mdash; <span id=tot>0 / {n_tot} agree</span> "
        "<button onclick='exp()'>Export</button></div>" + "".join(rows) + js)
    print(f"wrote {a.data}/audit.html with {n_tot} tasks")


def cmd_mutate(a):
    from .verify import mutate_dataset
    rep = mutate_dataset(a.data, n=a.n, seed=a.seed)
    ac, ai = rep["answer_changing"], rep["answer_invariant"]
    print(f"mutation test: {rep['caught']}/{rep['total']} caught ({rep['caught_pct']}%) "
          f"| answer-changing: {ac['caught']}/{ac['n']} ({ac['caught_pct']}%) "
          f"| answer-invariant: {ai['caught']}/{ai['n']} ({ai['caught_pct']}%) "
          f"-> {a.data}/validation/mutation_report.json")
    print("| mutation type | answer-changing (n, caught %) | answer-invariant (n, caught %) | overall |")
    print("|---|---|---|---|")
    for k, v in rep["by_type"].items():
        c1, c0, al = v["answer_changing"], v["answer_invariant"], v["all"]
        s1 = f"{c1['caught']}/{c1['n']} ({c1['caught_pct']}%)" if c1["n"] else "0/0 (-)"
        s0 = f"{c0['caught']}/{c0['n']} ({c0['caught_pct']}%)" if c0["n"] else "0/0 (-)"
        sa = f"{al['caught']}/{al['n']} ({al['caught_pct']}%)"
        print(f"| {k} | {s1} | {s0} | {sa} |")


def cmd_failures(a):
    from .analyze import failures_gallery
    failures_gallery(a.data, a.model, n=a.n)


def cmd_ablate_log(a):
    from .ablate import build_ablation, eval_ablation
    if not a.eval_only:
        summary = build_ablation(a.data, a.out, n=a.n, seed=a.seed)
        if summary["agreement"] < 1.0:
            raise SystemExit(f"ablation verification failed: {summary['accepted']}/{summary['total']}")
    if a.model:
        eval_ablation(a.data, a.out, spec=a.model, workers=a.workers)


def cmd_shared_failures(a):
    from .analyze import shared_failures
    shared_failures(a.data, a.models[0], a.models[1], sample=a.sample, seed=a.seed)


def cmd_audit_summary(a):
    from .analyze import audit_summary
    audit_summary(a.data, a.labels)


def cmd_failure_labels(a):
    from .analyze import failure_labels_summary
    failure_labels_summary(a.data, a.labels)


def cmd_margins(a):
    from .analyze import analyze_margins
    analyze_margins(a.data, a.out)


def main():
    p = argparse.ArgumentParser(prog="vtf")
    sp = p.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build", help="generate tasks and verify them from pixels")
    b.add_argument("--out", default="data")
    b.add_argument("--per-cell", type=int, default=8, help="tasks per (family, difficulty, question type)")
    b.add_argument("--seed", type=int, default=0)
    b.set_defaults(f=cmd_build)
    e = sp.add_parser("eval", help="score model(s) on verified tasks")
    e.add_argument("--data", default="data")
    e.add_argument("--model", nargs="+", required=True)
    e.add_argument("--limit", type=int)
    e.add_argument("--sample", type=int, help="stratified sample of N tasks across all cells")
    e.add_argument("--workers", type=int, default=4)
    e.add_argument("--max-tokens", type=int, default=64)
    e.set_defaults(f=cmd_eval)
    n = sp.add_parser("analyze", help="accuracy tables, CIs, charts")
    n.add_argument("--data", default="data")
    n.add_argument("--results", nargs="*")
    n.add_argument("--out")
    n.set_defaults(f=cmd_analyze)
    u = sp.add_parser("audit", help="HTML sheet for manual spot-check")
    u.add_argument("--data", default="data")
    u.add_argument("--n", type=int, default=50)
    u.add_argument("--seed", type=int, default=0)
    u.set_defaults(f=cmd_audit)
    m = sp.add_parser("mutate", help="corrupt verified tasks and check verifier rejection rate")
    m.add_argument("--data", default="data")
    m.add_argument("--n", type=int, default=100)
    m.add_argument("--seed", type=int, default=0)
    m.set_defaults(f=cmd_mutate)
    fl = sp.add_parser("failures", help="self-contained HTML gallery of wrong answers")
    fl.add_argument("--data", default="data")
    fl.add_argument("--model", required=True)
    fl.add_argument("--n", type=int, default=30)
    fl.set_defaults(f=cmd_failures)
    ab = sp.add_parser("ablate-log", help="controlled log-vs-linear ablation on stress bar/line tasks")
    ab.add_argument("--data", default="data")
    ab.add_argument("--out", default="data/ablation")
    ab.add_argument("--n", type=int, default=60)
    ab.add_argument("--seed", type=int, default=0)
    ab.add_argument("--model", help="optional model spec to evaluate on log vs linear pairs")
    ab.add_argument("--workers", type=int, default=1)
    ab.add_argument("--eval-only", action="store_true", help="skip rebuilding data/ablation")
    ab.set_defaults(f=cmd_ablate_log)
    sf = sp.add_parser("shared-failures", help="compare two models and write shared_failures.html")
    sf.add_argument("--data", default="data")
    sf.add_argument("--models", nargs=2, required=True)
    sf.add_argument("--sample", type=int, default=400)
    sf.add_argument("--seed", type=int, default=0)
    sf.set_defaults(f=cmd_shared_failures)
    aus = sp.add_parser("audit-summary", help="summarize exported audit_labels.json")
    aus.add_argument("--data", default="data")
    aus.add_argument("--labels", default="audit_labels.json")
    aus.set_defaults(f=cmd_audit_summary)
    fls = sp.add_parser("failure-labels", help="summarize exported shared-failure labels.json")
    fls.add_argument("--data", default="data")
    fls.add_argument("--labels", default="labels.json")
    fls.set_defaults(f=cmd_failure_labels)
    mg = sp.add_parser("margins", help="accuracy by winner/runner-up margin and abs_err/tol distribution")
    mg.add_argument("--data", default="data")
    mg.add_argument("--out")
    mg.set_defaults(f=cmd_margins)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()

import itertools, json, random
from pathlib import Path

import pytest

from vtf.tasks import DIFFICULTIES, PALETTE, QTYPES, build_dataset, derive, load_tasks
from vtf.evaluate import classify_error, evaluate, parse_label, parse_number, score, stratified_sample
from vtf.analyze import analyze_margins, audit_summary, failure_labels_summary, failures_gallery, shared_failures
from vtf.ablate import build_ablation, eval_ablation
from vtf.verify import verify_dataset


def test_palette_is_distinguishable():
    cols = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in PALETTE]
    assert min(sum((x - y) ** 2 for x, y in zip(a, b)) ** .5 for a, b in itertools.combinations(cols, 2)) > 55


def test_derive_known_answers():
    L, V = ["a", "b", "c", "d"], [10, 40, 25, 5]
    assert derive("argmax", L, V, {}) == "b" and derive("argmin", L, V, {}) == "d"
    assert derive("diff", L, V, {"a": "b", "b": "c"}) == 15
    assert derive("percent", L, V, {"target": "c"}) == pytest.approx(31.25)
    assert derive("max_increase", L, V, {}) == "b"
    assert derive("net_change", L, V, {}) == -5


def test_parsers():
    assert parse_number("About -38.5 units") == -38.5
    assert parse_number("−38") == -38
    assert parse_number("1,200") == 1200
    assert parse_label("The answer is Q4 '19.", ["Q3 '19", "Q4 '19"]) == "Q4 '19"
    assert parse_label("Delhi or Pune", ["Delhi", "Pune"]) is None      # ambiguous -> wrong, not guessed


def test_dataset_is_reproducible_and_verified(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    sa = build_dataset(a, per_cell=2, seed=3)
    sb = build_dataset(b, per_cell=2, seed=3)
    assert [(s.id, s.question, s.answer) for s in sa] == [(s.id, s.question, s.answer) for s in sb]
    assert len(sa) == 2 * len(DIFFICULTIES) * sum(len(v) for v in QTYPES.values())
    assert (a / sa[0].image).read_bytes() == (b / sb[0].image).read_bytes()
    assert verify_dataset(a)["agreement"] == 1.0


def test_label_answers_are_unambiguous(tmp_path):
    for s in build_dataset(tmp_path, per_cell=3, seed=1):
        if s.answer_type == "label":
            vals = s.data["values"]
            assert s.answer in s.options
            if s.qtype in ("argmax", "argmin"):
                top = sorted(vals, reverse=(s.qtype == "argmax"))
                assert top[0] != top[1]


def test_verifier_rejects_a_tampered_answer(tmp_path):
    build_dataset(tmp_path, per_cell=1, seed=2, families=["bar"], difficulties=["easy"])
    rows = load_tasks(tmp_path)
    for r in rows:                      # corrupt the ground truth the verifier is checking
        if r["answer_type"] == "number":
            r["answer"] += 40
    (tmp_path / "tasks.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    assert verify_dataset(tmp_path)["agreement"] < 1.0


def test_scoring_tolerance():
    t = {"answer_type": "number", "answer": 50.0, "tol": 3.0, "options": []}
    assert score(t, "52")[0] and not score(t, "54")[0]


def test_new_derive_and_error_taxonomy():
    L, V = ["a", "b", "c", "d"], [10, 40, 25, 5]
    assert derive("mean3", L, V, {"targets": ["a", "b", "c"]}) == pytest.approx(25.0)
    S = [[10, 20], [30, 25], [5, 10]]
    assert derive("argmax_total", ["x", "y", "z"], S, {}) == "y"
    assert derive("argmin_total", ["x", "y", "z"], S, {}) == "z"
    assert derive("group_total", ["x", "y", "z"], S, {"target": "x"}) == 30
    assert derive("segment_value", ["x", "y", "z"], S, {"target": "y", "series_idx": 1}) == 25

    t_lbl = {"answer_type": "label", "qtype": "argmax", "answer": "b",
             "data": {"labels": L, "values": V}}
    assert classify_error(t_lbl, "c") == "runner_up"
    assert classify_error(t_lbl, "d") == "wrong_label"
    assert classify_error(t_lbl, None) == "unparseable"

    t_num = {"answer_type": "number", "qtype": "value", "answer": 100.0, "tol": 3.0}
    assert classify_error(t_num, 115.0) == "off_by_gt_10pct"
    assert classify_error(t_num, 105.0) == "off_by_le_10pct"


def test_stratified_sample():
    tasks = [
        {"id": f"{f}-{d}-{q}-{i}", "family": f, "difficulty": d, "qtype": q}
        for f in ("bar", "line")
        for d in ("easy", "hard")
        for q in ("argmax", "value")
        for i in range(5)
    ]
    s1 = stratified_sample(tasks, 16, seed=0)
    s2 = stratified_sample(tasks, 16, seed=0)
    assert [t["id"] for t in s1] == [t["id"] for t in s2]
    assert len(s1) == 16
    from collections import Counter
    counts = Counter((t["family"], t["difficulty"], t["qtype"]) for t in s1)
    assert len(counts) == 8 and all(c == 2 for c in counts.values())


def test_failures_gallery(tmp_path):
    build_dataset(tmp_path, per_cell=1, seed=4, families=["bar"], difficulties=["easy", "stress"])
    verify_dataset(tmp_path)
    evaluate(tmp_path, "oracle")
    evaluate(tmp_path, "random")
    p_ok = failures_gallery(tmp_path, "oracle", n=10)
    assert "No wrong answers" in p_ok.read_text()
    p_bad = failures_gallery(tmp_path, "random", n=5)
    html_text = p_bad.read_text()
    assert "data:image/png;base64," in html_text and "Failures gallery: random" in html_text


def test_ablate_log(tmp_path):
    d = tmp_path / "main"
    ab = tmp_path / "ablation"
    build_dataset(d, per_cell=1, seed=5, families=["bar", "line"], difficulties=["stress"])
    assert verify_dataset(d)["agreement"] == 1.0
    summary = build_ablation(d, ab, n=4, seed=0)
    assert summary["accepted"] == 4 and summary["agreement"] == 1.0
    rep = eval_ablation(d, ab, spec="oracle", workers=1)
    assert rep["log_acc"] == 1.0 and rep["linear_acc"] == 1.0 and rep["both_correct"] == 4


def test_shared_failures(tmp_path):
    build_dataset(tmp_path, per_cell=1, seed=6, families=["bar"], difficulties=["easy", "stress"])
    verify_dataset(tmp_path)
    evaluate(tmp_path, "oracle")
    evaluate(tmp_path, "random")
    res = shared_failures(tmp_path, "oracle", "random", sample=0)
    assert res["n"] == 10 and res["both_wrong"] == 0 and res["only_a_wrong"] == 0
    assert (tmp_path / "report" / "shared_failures.html").exists()
    res2 = shared_failures(tmp_path, "random", "random", sample=0)
    assert res2["both_wrong"] == res["only_b_wrong"]
    assert "Shared failures:" in (tmp_path / "report" / "shared_failures.html").read_text()


def test_docs_consistency():
    import re
    root = Path(__file__).resolve().parent.parent
    tasks = load_tasks(root / "data" / "verified.jsonl")
    s400 = {t["id"] for t in stratified_sample(tasks, 400, seed=0)}

    valid_pcts = set()
    for p in (root / "data" / "results").glob("*.jsonl"):
        rows = [r for r in map(json.loads, open(p)) if not r.get("error")]
        for subset in (rows, [r for r in rows if r["id"] in s400]):
            if not subset:
                continue
            valid_pcts.add(round(100.0 * sum(r["correct"] for r in subset) / len(subset), 1))
            for key in ("difficulty", "family"):
                for val in {r[key] for r in subset}:
                    sub = [r for r in subset if r[key] == val]
                    valid_pcts.add(round(100.0 * sum(r["correct"] for r in sub) / len(sub), 1))

    readme = (root / "README.md").read_text()
    r_sec = readme.split("## Results so far")[1].split("## Log-axis ablation")[0]
    tech = (root / "TECHNICAL.md").read_text()
    t_sec = tech.split("### Models evaluated")[1]

    for doc_name, sec in (("README.md", r_sec), ("TECHNICAL.md", t_sec)):
        for line in sec.splitlines():
            if not line.startswith("|") or line.startswith("|---"):
                continue
            # Strip 95% CI ranges like (90.4%-95.3%) or (90.4-95.3) before checking accuracy percentages
            cleaned = re.sub(r"\([^)]*%[^)]*\)", "", line)
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", cleaned):
                val = float(m.group(1))
                assert any(abs(val - vp) <= 0.1 for vp in valid_pcts), (
                    f"{doc_name} quotes {val}% which does not match any recomputed value from data/results/: {line}"
                )


def test_human_label_summaries(tmp_path):
    tasks = build_dataset(tmp_path, per_cell=1, seed=7, families=["bar"], difficulties=["easy", "stress"])
    verify_dataset(tmp_path)
    alabels = {t.id: (i != 0) for i, t in enumerate(tasks)}
    ap = tmp_path / "audit_labels.json"
    ap.write_text(json.dumps(alabels))
    ares = audit_summary(tmp_path, ap)
    assert ares["agree"] == len(tasks) - 1 and ares["total"] == len(tasks)
    assert (tmp_path / "validation" / "audit_summary.md").exists()

    flabels = {tasks[0].id: "genuine model error", tasks[1].id: "tolerance borderline"}
    fp = tmp_path / "labels.json"
    fp.write_text(json.dumps(flabels))
    fres = failure_labels_summary(tmp_path, fp)
    assert fres["counts"]["genuine model error"] == 1 and fres["counts"]["tolerance borderline"] == 1
    assert (tmp_path / "validation" / "failure_labels.md").exists()


def test_margins_analysis(tmp_path):
    build_dataset(tmp_path, per_cell=1, seed=8, families=["bar"], difficulties=["easy", "stress"])
    verify_dataset(tmp_path)
    evaluate(tmp_path, "oracle")
    analyze_margins(tmp_path, exclude_models=())
    assert (tmp_path / "report" / "margins.md").exists() and (tmp_path / "report" / "margins.png").exists()

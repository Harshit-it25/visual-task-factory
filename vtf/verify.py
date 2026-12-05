"""Independent verification.

The verifier never reads the data table. It re-opens each rendered PNG, recovers
the plotted values from pixels (bar tops, line markers, wedge areas) using only the
axis calibration recorded at render time, and re-derives the answer with the same
question logic. A task is accepted only if that answer matches the ground truth.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from .tasks import derive, load_tasks

STACK_GAP = 16      # px: max gap bridged inside one segment (centered value-label text)
COLOR_TOL = 55.0   # RGB distance for "this pixel belongs to the shape"


def _load(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def _px_to_val(row, cal, log=False):
    (v0, r0), (v1, r1) = cal
    v = v0 + (row - r0) * (v1 - v0) / (r1 - r0)
    return 10.0 ** v if log else v


def _match(img_rows, color):
    return np.linalg.norm(img_rows - np.array(color, dtype=np.float32), axis=-1) < COLOR_TOL


def recover_bar(img, meta):
    cal = meta["y_cal"]
    log = bool(meta.get("log", False))
    top, bottom = [int(round(r)) for r in meta["plot_rows"]]
    vals = []
    for x, color in zip(meta["x_px"], meta["colors"]):
        x = int(round(x))
        tops = []
        base = bottom - 2          # stay clear of the axis spine
        for dx in range(-3, 4):
            m = _match(img[top:base, x + dx, :], color)[::-1]
            if not m[0]:
                continue
            # Walk up from the axis while the pixel is bar-coloured: a bar is a solid run,
            # so stray anti-aliased text pixels above it cannot extend it.
            k = len(m) if m.all() else int(np.argmin(m))
            tops.append(base - k)
        if not tops:
            vals.append(float("nan"))
            continue
        vals.append(_px_to_val(float(np.median(tops)), cal, log=log))
    return vals


def recover_line(img, meta):
    cal = meta["y_cal"]
    log = bool(meta.get("log", False))
    top, bottom = [int(round(r)) for r in meta["plot_rows"]]
    color = meta["color"]
    vals = []
    for x in meta["x_px"]:
        x = int(round(x))
        centers = []
        for dx in (-1, 0, 1):
            col = img[top:bottom, x + dx, :]
            hit = np.where(_match(col, color))[0]
            if not len(hit):
                continue
            # split into contiguous runs, keep the longest (the marker, not the thin line)
            runs = np.split(hit, np.where(np.diff(hit) > 1)[0] + 1)
            run = max(runs, key=len)
            centers.append(top + (run[0] + run[-1] + 1) / 2.0)
        vals.append(_px_to_val(float(np.median(centers)), cal, log=log) if centers else float("nan"))
    return vals


def recover_stacked(img, meta):
    cal = meta["y_cal"]
    top, bottom = [int(round(r)) for r in meta["plot_rows"]]
    colors = meta["colors"]
    mat = []
    for x in meta["x_px"]:
        x = int(round(x))
        row_vals = []
        for color in colors:
            heights = []
            for dx in range(-3, 4):
                col = img[top:bottom, x + dx, :]
                hit = np.where(_match(col, color))[0]
                if not len(hit):
                    continue
                # Longest run of matching pixels. Runs separated by <= GAP px are joined (value-label text
                # inside a segment), but a stray same-coloured pixel elsewhere (e.g. a legend swatch drawn
                # inside the axes) is a separate run and is ignored.
                runs = np.split(hit, np.where(np.diff(hit) > STACK_GAP)[0] + 1)
                run = max(runs, key=lambda r: r[-1] - r[0])
                v_top = _px_to_val(top + run[0], cal)
                v_bot = _px_to_val(top + run[-1] + 1, cal)
                heights.append(v_top - v_bot)
            row_vals.append(float(np.median(heights)) if heights else float("nan"))
        mat.append(row_vals)
    return mat


def recover_pie(img, meta):
    cx, cy = meta["center_px"]
    r = meta["r_px"]
    h, w, _ = img.shape
    ys, xs = np.mgrid[0:h, 0:w]
    disc = (xs + 0.5 - cx) ** 2 + (ys + 0.5 - cy) ** 2 <= (r - 1.0) ** 2
    px = img[disc]
    colors = np.array(meta["colors"], dtype=np.float32)
    d = np.linalg.norm(px[:, None, :] - colors[None, :, :], axis=-1)
    nearest = d.argmin(axis=1)
    ok = d.min(axis=1) < COLOR_TOL
    counts = np.bincount(nearest[ok], minlength=len(colors)).astype(float)
    return list(counts / counts.sum() * 100.0)


def recover(sample, dataset_dir):
    img = _load(Path(dataset_dir) / sample["image"])
    fam = sample["family"]
    if fam == "bar":
        return recover_bar(img, sample["meta"])
    if fam == "line":
        return recover_line(img, sample["meta"])
    if fam == "stacked":
        return recover_stacked(img, sample["meta"])
    return recover_pie(img, sample["meta"])


def _flat(vals):
    if vals and isinstance(vals[0], list):
        return [x for row in vals for x in row]
    return list(vals)


def verify_sample(sample, dataset_dir):
    labels = sample["data"]["labels"]
    truth = _flat(sample["data"]["values"])
    rec = recover(sample, dataset_dir)
    rec_flat = _flat(rec)
    if any(v != v for v in rec_flat):
        return dict(id=sample["id"], ok=False, reason="shape not found in image", max_err=None)
    max_err = max(abs(a - b) for a, b in zip(rec_flat, truth))
    if sample["family"] == "pie":
        table_tol = 3.0
    else:
        meta = sample["meta"]
        table_tol = 0.03 * (meta["ymax"] - meta["ymin"])
    ans = derive(sample["qtype"], labels, rec, sample["data"]["params"])
    if sample["answer_type"] == "label":
        ans_ok = ans == sample["answer"]
    else:
        ans_ok = abs(ans - sample["answer"]) <= sample["tol"] / 2.0
    table_ok = max_err <= table_tol
    ok = bool(ans_ok and table_ok)
    reason = ""
    if not ans_ok:
        reason = "recovered answer disagrees"
    elif not table_ok:
        reason = f"max recovery error {max_err:.3f} exceeds 3% gate ({table_tol:.3f})"
    return dict(id=sample["id"], ok=ok, reason=reason,
                recovered_answer=ans if isinstance(ans, str) else round(float(ans), 2),
                max_err=round(float(max_err), 3))


def verify_dataset(dataset_dir):
    """Verify tasks.jsonl; write verified.jsonl, rejected.jsonl and verification.json."""
    dataset_dir = Path(dataset_dir)
    tasks = load_tasks(dataset_dir)
    results = [verify_sample(t, dataset_dir) for t in tasks]
    by_id = {r["id"]: r for r in results}
    with open(dataset_dir / "verified.jsonl", "w") as f_ok, open(dataset_dir / "rejected.jsonl", "w") as f_bad:
        for t in tasks:
            (f_ok if by_id[t["id"]]["ok"] else f_bad).write(json.dumps(t) + "\n")

    def rate(rows):
        return round(sum(r["ok"] for r in rows) / max(1, len(rows)), 4)

    summary = {"total": len(results), "accepted": sum(r["ok"] for r in results), "agreement": rate(results),
               "by_family": {}, "by_difficulty": {}, "max_value_error": {}}
    for key, name in (("family", "by_family"), ("difficulty", "by_difficulty")):
        for v in sorted({t[key] for t in tasks}):
            summary[name][v] = rate([by_id[t["id"]] for t in tasks if t[key] == v])
    for fam in sorted({t["family"] for t in tasks}):
        errs = [by_id[t["id"]]["max_err"] for t in tasks if t["family"] == fam and by_id[t["id"]]["max_err"] is not None]
        summary["max_value_error"][fam] = round(max(errs), 3) if errs else None
    summary["rejected_ids"] = [r["id"] for r in results if not r["ok"]]
    (dataset_dir / "verification.json").write_text(json.dumps(summary, indent=2))
    (dataset_dir / "verification_details.json").write_text(json.dumps(results, indent=1))
    return summary


def mutate_dataset(dataset_dir, n: int = 100, seed: int = 0):
    """Apply 4 mutation types across n random verified tasks and check if verify_sample rejects them."""
    import copy
    import random

    dataset_dir = Path(dataset_dir)
    tasks = load_tasks(dataset_dir / "verified.jsonl")
    rng = random.Random(seed)
    sample_tasks = rng.sample(tasks, min(n, len(tasks)))
    records = []

    for idx, orig in enumerate(sample_tasks):
        t = copy.deepcopy(orig)
        fam = t["family"]
        if fam == "pie":
            mtype = rng.choice(["swap_pie", "change_answer"])
        else:
            mtype = rng.choice(["shift_value", "change_answer", "shift_calibration"])

        if mtype == "shift_value":
            vals = t["data"]["values"]
            if fam == "stacked":
                i = rng.randrange(len(vals))
                j = rng.randrange(len(vals[i]))
                vals[i][j] += 50
            else:
                i = rng.randrange(len(vals))
                vals[i] += 50
            ans = derive(t["qtype"], t["data"]["labels"], vals, t["data"]["params"])
            t["answer"] = ans if t["answer_type"] == "label" else round(float(ans), 2)
            answer_changed = t["answer"] != orig["answer"]
        elif mtype == "swap_pie":
            vals = t["data"]["values"]
            i, j = rng.sample(range(len(vals)), 2)
            vals[i], vals[j] = vals[j], vals[i]
            ans = derive(t["qtype"], t["data"]["labels"], vals, t["data"]["params"])
            t["answer"] = ans if t["answer_type"] == "label" else round(float(ans), 2)
            answer_changed = t["answer"] != orig["answer"]
        elif mtype == "change_answer":
            if t["answer_type"] == "number":
                t["answer"] = round(float(t["answer"]) + max(20.0, t["tol"] * 4.0), 2)
            else:
                alts = [o for o in t["options"] if o != t["answer"]]
                t["answer"] = rng.choice(alts)
            answer_changed = True
        elif mtype == "shift_calibration":
            cal = t["meta"]["y_cal"]
            is_log = bool(t["meta"].get("log"))
            if fam == "stacked":
                # Stretch axis calibration by 15% because a uniform offset cancels out in v_top - v_bot.
                cal[1][0] = cal[0][0] + (cal[1][0] - cal[0][0]) * 1.15
                s_vals = [[v * 1.15 for v in row] for row in t["data"]["values"]]
            elif is_log:
                cal[0][0] += 0.3
                cal[1][0] += 0.3
                scale = 10.0 ** 0.3
                s_vals = [v * scale for v in t["data"]["values"]]
            else:
                cal[0][0] += 50.0
                cal[1][0] += 50.0
                s_vals = [v + 50.0 for v in t["data"]["values"]]
            s_ans = derive(t["qtype"], t["data"]["labels"], s_vals, t["data"]["params"])
            if t["answer_type"] == "label":
                answer_changed = s_ans != orig["answer"]
            else:
                answer_changed = abs(s_ans - orig["answer"]) > t["tol"] / 2.0

        res = verify_sample(t, dataset_dir)
        caught = not res["ok"]
        records.append({"id": t["id"], "family": fam, "qtype": t["qtype"],
                        "mutation_type": mtype, "answer_changed": bool(answer_changed), "caught": caught})

    def _summarize(sub):
        c = sum(r["caught"] for r in sub)
        return {"n": len(sub), "caught": c, "caught_pct": round(100.0 * c / len(sub), 1) if sub else None}

    by_type = {}
    for mtype in sorted({r["mutation_type"] for r in records}):
        sub = [r for r in records if r["mutation_type"] == mtype]
        by_type[mtype] = {
            "all": _summarize(sub),
            "answer_changing": _summarize([r for r in sub if r["answer_changed"]]),
            "answer_invariant": _summarize([r for r in sub if not r["answer_changed"]]),
        }

    ac_sub = [r for r in records if r["answer_changed"]]
    ai_sub = [r for r in records if not r["answer_changed"]]
    report = {
        "total": len(records),
        "caught": sum(r["caught"] for r in records),
        "caught_pct": round(100.0 * sum(r["caught"] for r in records) / max(1, len(records)), 1),
        "answer_changing": _summarize(ac_sub),
        "answer_invariant": _summarize(ai_sub),
        "by_type": by_type,
        "missed_cases": [r for r in records if not r["caught"]],
    }
    out_dir = dataset_dir / "validation"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "mutation_report.json").write_text(json.dumps(report, indent=2))
    return report

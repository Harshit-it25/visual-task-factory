# Demo Script (3–4 Minutes)

Target length: **3 minutes 30 seconds**. Run from inside `visual-task-factory/`.

---

## 0:00 – 0:45 | Problem & Docker Build / Run

**Command:**
```bash
docker build -t visual-task-factory .
docker run --rm visual-task-factory
```

**What to say:**
> "Visual Task Factory generates chart-reading benchmarks and verifies every answer independently from the rendered PNG pixels. Everything runs reproducibly in Docker with no API key required. When we run the container, it builds 1,020 tasks across four chart families and five difficulty tiers, verifies all 1,020 from pixels with a 3% table-level gate, evaluates the `oracle` and `random` baselines, and generates the report, heatmaps, and human audit sheet."

---

## 0:45 – 1:30 | Sample Images & the `stress` Tier

**Action:** Open 3–4 images in `data/images/`, including:
- `bar-easy-argmax-0000.png` (clean, labelled bars)
- `bar-stress-mean3-0000.png` (truncated log axis, single color, no labels, 3-bar mean)
- `line-stress-value-0000.png` (crossing distractor line on a log axis)
- `pie-stress-percent-0000.png` (3–6% target slice, legend-only)
- `stacked-stress-argmax_total-0000.png` (stacked bar chart)

**What to say:**
> "Here is how difficulty scales. Easy charts have value labels and wide gaps. By contrast, our `stress` tier introduces the exact failure triggers for vision models: truncated log axes, crossing distractor lines, 3 to 6 percent pie slices with only a legend, stacked bars, and multi-point arithmetic."

---

## 1:30 – 2:15 | Verification Summary & Mutation Testing

**Commands:**
```bash
cat data/verification.json
python -m vtf mutate --data data --n 100 --seed 0
```

**What to say:**
> "In `verification.json`, all 1,020 tasks are accepted with 100% agreement and max pixel recovery errors under 3.3 units even on log axes. To prove the verifier actually catches errors, `vtf mutate` corrupts 100 random verified tasks across four mutation types. It catches 99 out of 100 overall—and 100% of answer-changing mutations—because of the 3% table-level gate."

---

## 2:15 – 3:00 | Report, Heatmap, and Failures Gallery

**Action:** Open:
- `data/report/report.md`
- `data/report/heatmap_random.png`
- `data/report/failures_random.html`

**What to say:**
> "`report.md` summarizes headline drops, accuracy with 95% Wilson confidence intervals, numeric MAE by tier, and an error-type breakdown—distinguishing `runner_up` mistakes from `off_by_gt_10pct` numeric misreads. The heatmap shows where each model breaks down, and `failures_random.html` is a self-contained gallery of wrong answers ordered from the hardest tier down."

---

## 3:00 – 3:30 | Human Audit Sheet & Honest Limitations

**Action:** Open `data/audit.html` in a browser.

**What to say:**
> "Finally, `audit.html` provides a 50-task human spot-check sheet with hidden ground-truth answers. As honest limitations: all charts are synthetic matplotlib figures in one style, and the verifier shares the renderer's axis calibration so it checks plotted geometry rather than tick-label OCR. Everything is ready to evaluate any vision model with a single `run_models` command."

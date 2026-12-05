# Technical Explanation — Visual Task Factory (Chart-Reading Edition)

## 1. Problem and Practical Impact

Vision-language models (VLMs) are increasingly used to extract numbers, trends, and comparisons from charts in financial, operational, and scientific reports. Static public benchmarks quickly saturate or suffer from data contamination, and manual chart annotation is slow and error-prone. When a model misreads a truncated y-axis, confuses crossing series, or guesses a small legend-only pie slice, downstream business decisions inherit silent numeric errors.

**Visual Task Factory** (`vtf`) is a deterministic, self-verifying pipeline that generates fresh chart-reading tasks, verifies every answer independently from the rendered PNG pixels, evaluates any VLM via a unified CLI, and breaks down failures by chart family, question type, difficulty tier, and error mode.

## 2. Pipeline Architecture

```text
python -m vtf build   --> tasks.jsonl + images/*.png
                      --> verify.py (pixel recovery + 3% table gate)
                      --> verified.jsonl / rejected.jsonl / verification.json
python -m vtf eval    --> results/<model>.jsonl (oracle, random, openai:, anthropic:, file:)
python -m vtf analyze --> report/report.md + accuracy_by_family_difficulty.png + heatmap_<model>.png
python -m vtf failures--> report/failures_<model>.html (self-contained error gallery)
python -m vtf audit   --> audit.html (50-task human spot-check sheet)
python -m vtf mutate  --> validation/mutation_report.json (verifier sensitivity check)
```

All task generation is deterministically seeded (`<seed>|<family>-<difficulty>-<qtype>-<idx>`). Evaluation writes line-buffered/resumable JSONL keyed by task `id` and supports `--sample N` for cell-stratified subsampling (`stratified_sample`).

## 3. Task Variation Strategy

The factory covers **4 chart families**, **17 question types**, and **5 difficulty tiers** (1,020 tasks at `--per-cell 12`):

| Family | Question Types | Answer Type |
|---|---|---|
| `bar` | `argmax`, `argmin`, `value`, `diff`, `mean3` | label (`argmax`, `argmin`), number (`value`, `diff`, `mean3`) |
| `line` | `argmax`, `value`, `max_increase`, `net_change` | label (`argmax`, `max_increase`), number (`value`, `net_change`) |
| `pie` | `argmax`, `argmin`, `percent`, `combined` | label (`argmax`, `argmin`), number (`percent`, `combined`) |
| `stacked` | `argmax_total`, `argmin_total`, `group_total`, `segment_value` | label (`argmax_total`, `argmin_total`), number (`group_total`, `segment_value`) |

**Difficulty tiers (`easy` → `medium` → `hard` → `expert` → `stress`):**
- **`easy`**: 3–5 categories, large value gaps (`gap=0.15`), direct value/percentage labels, distinct colors, non-truncated linear axis.
- **`medium`**: 5–9 categories, smaller gaps (`gap=0.08`), gridlines, no bar/line value labels, category names on pie slices.
- **`hard`**: 7–12 categories, tight gaps (`gap=0.04`), single-color bars, truncated y-axis, non-crossing distractor line, legend-only pies.
- **`expert`**: 8–12 categories, `gap=0.017`, no gridlines, truncated y-axis, near-overlapping distractor line (`sep=0.04`), and roughly halved numeric tolerance (`tol_frac=0.02`, `tol_span=0.02`, `pie_tol=(2.0, 3.0)`).
- **`stress`**: `gap=0.012`, truncated **log-scale** y-axis on `bar`/`line`, **crossing** distractor lines (≥ 2 crossings), 3–6% legend-only pie slices targeted by `percent`/`combined` questions, and `tol_span=0.02`, `pie_tol=(1.5, 2.5)`.

Every ranking/extremum question enforces a minimum margin between the winner and runner-up so ground-truth answers are unambiguous by construction.

## 4. Independent Verification

`vtf/verify.py` never trusts the generator blindly; it re-opens each PNG and recovers values from pixels using only the render-time axis calibration (`y_cal`, `x_px`, `colors`, `center_px`, `r_px`):
- **Bar (`recover_bar`)**: scans upward from the axis base at each bar's x-column so anti-aliased text pixels above a bar cannot extend its height, then maps row → value (linear or `10**v` for log axes).
- **Line (`recover_line`)**: finds the longest contiguous run of the target series' RGB color at each tick x-coordinate (isolating the marker center from thin connecting segments).
- **Pie (`recover_pie`)**: counts pixels inside the rendered disc nearest to each wedge's RGB color and normalizes to 100%.
- **Stacked (`recover_stacked`)**: takes the longest contiguous run of each series' RGB colour in each bar column, bridging gaps of up to `STACK_GAP=16` px (so centered value-label text inside a segment is joined, while legend swatches drawn inside the axes remain separate runs and are ignored), and converts `v_top - v_bot` to segment height.

A task is accepted into `verified.jsonl` only if **both** gates pass:
1. **Answer gate**: `derive(qtype, labels, recovered, params)` matches `sample["answer"]` (exact for labels; within `tol / 2.0` for numbers).
2. **Table-level gate**: `max_err` between recovered values and the ground-truth table is `<= 0.03 * (ymax - ymin)` (or `<= 3.0` percentage points for `pie`).

Numeric scoring tolerances scale with answer magnitude and axis span (`max(tol_frac * |ans|, tol_span * span)`), tightened in `expert` and `stress`.

## 5. Validation Evidence

Full validation details are recorded in [VALIDATION.md](VALIDATION.md):
- **Pixel verification**: **1,020 / 1,020 accepted (100.0% agreement)**; max recovery error: `bar` 2.061, `line` 3.241, `pie` 0.520, `stacked` 1.169.
- **Mutation testing** (`python -m vtf mutate --data data --n 100 --seed 0`): **99 / 100 caught (99.0%)** — **51 / 51 (100.0%)** answer-changing mutations and **48 / 49 (98.0%)** answer-invariant mutations.
- **Automated tests** (`python -m pytest -q tests`): **15 passed**.

## 6. Failure Analysis

`vtf/evaluate.py` and `vtf/analyze.py` report:
- **Overall, per-family, per-difficulty, and per-question-type accuracy** with **95% Wilson score confidence intervals**.
- **Mean Absolute Error (MAE)** on numeric tasks per difficulty tier.
- **Error-type breakdown** on every wrong answer: `runner_up` (picked second-best/worst), `wrong_label`, `off_by_gt_10pct`, `off_by_le_10pct`, and `unparseable`.
- **Headline findings** summarizing the largest observed drop per model (truncated y-axis, log-scale axis, or `easy` → `stress` drop).
- **Visualizations**: `accuracy_by_family_difficulty.png`, per-model `heatmap_<model>.png`, self-contained `failures_<model>.html` and `shared_failures.html` galleries ordered hardest-tier-first, plus `margins.md` / `margins.png` (accuracy vs. winner/runner-up margin % of axis range and `abs_err / tol` counts).

### Margin analysis

On the shared 400-task stratified subset (`n=142` `argmax`/`argmin`/`max_increase` tasks), accuracy rises from about 85% (<2% margin) to about 96% (>10%), a modest trend with overlapping confidence intervals (and bins with `n < 20` are indicative only):
- `openai:gemini-3.1-flash-lite`: **42/51 (82.4%, 95% CI 69.7%–90.4%)** for `<5%` vs **87/91 (95.6%, 95% CI 89.2%–98.3%)** for `>=5%` (`<2%`: 85.7% `n=14`; `2-5%`: 81.1% `n=37`; `5-10%`: 94.7% `n=38`; `>10%`: 96.2% `n=53`).
- `openai:gemini-3.5-flash-lite`: **46/51 (90.2%, 95% CI 79.0%–95.7%)** for `<5%` vs **87/91 (95.6%, 95% CI 89.2%–98.3%)** for `>=5%` (`<2%`: 85.7% `n=14`; `2-5%`: 91.9% `n=37`; `5-10%`: 94.7% `n=38`; `>10%`: 96.2% `n=53`).

Numeric `abs_err / tol` counts on the shared 400-task subset (`n=212` numeric tasks): `openai:gemini-3.1-flash-lite` `<=1x`: 196, `1-2x`: 14, `>2x`: 2; `openai:gemini-3.5-flash-lite` `<=1x`: 194, `1-2x`: 10, `>2x`: 8.

## 7. Design Decisions and Assumptions

- **Zero-dependency HTTP adapters**: `OpenAICompat` and `Anthropic` use Python's standard `urllib.request` with exponential backoff, keeping `requirements.txt` minimal (`matplotlib`, `numpy`, `Pillow`, `pytest`).
- **Resumable evaluation & stratified sampling**: `evaluate()` resumes from existing JSONL rows without API errors, and `--sample N` distributes budget evenly across all `(family, difficulty, qtype)` cells.
- **Pixel-based verification over table-only checks**: catches renderer bugs (such as anti-aliased text extending bar scans or centered labels splitting stacked segments) before any model is evaluated.

## 8. Limitations

- **Synthetic charts only**: generated with `matplotlib` in one clean house style; does not cover scanned documents, hand-drawn plots, or photographic distortion.
- **One provider**: evaluated API models are both from `generativelanguage.googleapis.com/v1beta/openai`.
- **Partial coverage for `gemini-3.1-flash-lite`**: `openai:gemini-3.5-flash-lite` completed all 1,020 tasks (`0` API errors); `openai:gemini-3.1-flash-lite` scored the 400-task stratified subset.
- **Shared axis calibration**: `vtf/verify.py` uses render-time `y_cal` and `x_px`, so it verifies plotted geometry and answer logic rather than OCR of tick labels.
- **64-token cap on reasoning models**: reasoning-style models (`gemini-3.5-flash`, `gemma-4-31b-it`) could not be evaluated at the default 64-token cap because thinking/`<thought>` tokens consumed the budget before emitting a final answer (`--max-tokens` is available on `vtf eval`).
- **Tolerance-borderline & log-axis ambiguity**: numeric errors of `1-2x` tolerance on the shared 400-task subset occur (`14` for `gemini-3.1-flash-lite`, `10` for `gemini-3.5-flash-lite`; `22` across all `1,020` tasks for `gemini-3.5-flash-lite`), and "rises the most" on log axes has an absolute-vs-proportional visual ambiguity; `ablate-log` (`data/ablation/`, 60 pairs) is **built and verified (60/60), not evaluated** on a live model.
- **Human & reviewer checks**: `data/audit.html` (50 tasks, **50 / 50 agree**); 17 shared failures were reviewed by a second reviewer (Claude): none shows an incorrect stored answer; they split between genuine model errors and tolerance-borderline cases. Not human-labelled by the team.
- **Stacked family too easy**: both evaluated models score 100.0% (`n=92` each) on `stacked` bars, so the family is too easy to separate models.
- **Coarse per-cell sample sizes**: most `(family, difficulty, qtype)` cells have `n=12` (or `4-5` in the 400-task subset), so cell-level percentages are coarse.

## 9. Declared Models and Tools

- **Python & pinned libraries** (`requirements.txt`): Python 3.11+ (`python:3.11-slim` in Docker), `matplotlib==3.10.0`, `numpy==2.1.3`, `Pillow==12.3.0`, `pytest==9.1.1`.
- **Built-in baselines**: `oracle`, `random`.
- **API adapters**: `openai:<model-id>` (OpenAI-compatible vision chat completions), `anthropic:<model-id>` (Anthropic Messages API), `file:<answers.json>`.

### Models evaluated

**Coverage note:** `openai:gemini-3.5-flash-lite` completed all **1,020** tasks (`0` API errors). `openai:gemini-3.1-flash-lite` scored the **400**-task stratified subset (`seed=0`, `0` API errors); the shared 400-task subset is used for the two-model comparison below.

| Model ID | Endpoint | Sample | Date | Accuracy (95% CI) | By Tier (`easy` / `medium` / `hard` / `expert` / `stress`) | API Errors |
|---|---|---|---|---|---|---|
| `openai:gemini-3.1-flash-lite` | `https://generativelanguage.googleapis.com/v1beta/openai` | 400 (stratified, `seed=0`) | 2026-12-04 | 92.8% (89.8%–94.9%) | 100.0% (`n=78`) / 93.9% (`n=82`) / 95.1% (`n=81`) / 91.2% (`n=80`) / 83.5% (`n=79`) | 0 |
| `openai:gemini-3.5-flash-lite` (400-task paired) | `https://generativelanguage.googleapis.com/v1beta/openai` | 400 (stratified, `seed=0`) | 2026-12-04 | 93.2% (90.4%–95.3%) | 100.0% (`n=78`) / 95.1% (`n=82`) / 92.6% (`n=81`) / 92.5% (`n=80`) / 86.1% (`n=79`) | 0 |
| `openai:gemini-3.5-flash-lite` (full dataset) | `https://generativelanguage.googleapis.com/v1beta/openai` | 1,020 (full) | 2026-12-05 | 94.1% (92.5%–95.4%) | 100.0% / 96.6% / 94.6% / 93.1% / 86.3% (`n=204` each) | 0 |
| `oracle` | local | 1,020 (full) | 2026-12-04 | 100.0% (99.6%–100.0%) | 100.0% / 100.0% / 100.0% / 100.0% / 100.0% (`n=204` each) | 0 |
| `random` | local | 1,020 (full) | 2026-12-04 | 9.2% (7.6%–11.1%) | 13.2% / 10.3% / 12.3% / 6.4% / 3.9% (`n=204` each) | 0 |
| `file:claude_in_session` | non-API in-session sample, 48 tasks, not comparable | 48 (12/tier) | shipped | 100.0% (92.6%–100.0%) | 100.0% / 100.0% / 100.0% / 100.0% (`n=12` each) / — | 0 |

**Two-model comparison on the same 400 stratified tasks (`seed=0`, 0 API errors):**
- `openai:gemini-3.1-flash-lite` vs `openai:gemini-3.5-flash-lite`: overall 92.8% vs 93.2%; `bar` 95.8% vs 95.8% (`n=120`), `line` 87.0% vs 87.0% (`n=92`), `pie` 87.5% vs 89.6% (`n=96`), `stacked` 100.0% vs 100.0% (`n=92`); numeric MAE by tier: `easy` 0.00 vs 0.00 (`n=41`), `medium` 0.93 vs 0.94 (`n=43`), `hard` 0.77 vs 2.18 (`n=43`), `expert` 0.98 vs 0.86 (`n=43`), `stress` 4.52 vs 4.58 (`n=42`). All accuracy differences are within overlapping 95% confidence intervals.

**Per-cell evidence on 1,020 scored tasks (`openai:gemini-3.5-flash-lite`, 0 API errors):**
- By family: `bar` 94.7% (`n=300`), `line` 90.0% (`n=240`), `pie` 91.7% (`n=240`), `stacked` 100.0% (`n=240`).
- Numeric MAE by tier (`n=108` each): `easy` 0.01, `medium` 0.91, `hard` 1.54, `expert` 1.02, `stress` 5.98.
- Weakest cells (`n=12` each): `bar/diff/stress` 41.7% (`5/12`), `line/max_increase/expert` 41.7% (`5/12`), `line/max_increase/stress` 41.7% (`5/12`), `pie/combined/medium` 58.3% (`7/12`), `bar/mean3/stress` 66.7% (`8/12`), `line/net_change/stress` 66.7% (`8/12`), `line/value/hard` 75.0% (`9/12`), `pie/argmax/expert` 75.0% (`9/12`) (`pie/combined/stress` is 75.0%, `9/12`).

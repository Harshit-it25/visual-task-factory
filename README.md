# Visual Task Factory: chart-reading edition

A deterministic, self-verifying benchmark factory that **generates** chart-reading tasks (1,020 tasks across 4 families, 17 question types, and 5 difficulty tiers), **verifies every answer independently from rendered PNG pixels** with a 3% table-level gate, **scores** vision-language models, and **breaks failures down** by family, tier, question type, margin, and error mode.

- **Run in Docker (2 commands, no API key needed):**
  ```bash
  docker build -t visual-task-factory .
  docker run --rm visual-task-factory
  ```
- **Headline findings:** `openai:gemini-3.5-flash-lite` scores **94.1%** (95% CI 92.5%–95.4%) across all **1,020** verified tasks (`0` API errors); on the shared **400**-task stratified subset (`seed=0`), `openai:gemini-3.5-flash-lite` scores **93.2%** (90.4%–95.3%) and `openai:gemini-3.1-flash-lite` scores **92.8%** (89.8%–94.9%). Both score 100.0% on `easy` and `stacked`, and drop on `stress` (86.3% on 1,020 / 86.1% on 400, and 83.5% on 400).
- **Key limitations:** synthetic matplotlib charts in one style, models from one provider, partial coverage (400 of 1,020) for `openai:gemini-3.1-flash-lite`, 64-token cap excluded reasoning models (`gemini-3.5-flash`, `gemma-4-31b-it`), and `stacked` (100%) is too easy to separate models.

```bash
pip install -r requirements.txt
python -m vtf build   --out data --per-cell 12 --seed 2026     # generate + independently verify (1,020 tasks)
python -m vtf eval    --data data --model oracle random         # sanity baselines
python -m vtf eval    --data data --model anthropic:<model-id> openai:<model-id> --sample 400 --workers 2
python -m vtf analyze --data data                               # report.md + charts with 95% CIs
python -m vtf audit   --data data --n 50                        # HTML sheet for a human spot-check
python -m vtf mutate  --data data --n 100                       # mutation test on verified tasks
python -m pytest -q tests
```

Everything is seeded: the same `--seed` regenerates the same questions, answers and chart data. Pixels can differ slightly across machines (matplotlib version / fonts), so the verifier works on whatever was rendered rather than on stored pixels.

## What it generates

| family | question types |
|---|---|
| bar | highest, lowest, exact value, difference of two bars, mean of three bars |
| line | peak point, value at a point, largest rise between consecutive points, net change first -> last |
| pie | largest, smallest, percentage of a slice, combined percentage of two slices |
| stacked | group with largest / smallest total, total of one group, value of one segment |

5 difficulty tiers (`easy`, `medium`, `hard`, `expert`, `stress`; `stress` adds a labelled log axis, crossing lines, 3-6% legend-only pie slices, and a stacked-bar family with a 3-bar mean question) vary category count, gap between competing values, gridlines, value labels, truncated y-axis,
single-colour bars, a second distractor line, labelled vs legend-only pies, and numeric tolerance (`expert` is about half as tolerant).
Questions are built so the answer is **unambiguous by construction**: maximum / minimum / largest-rise winners must beat the runner-up
by a minimum margin that shrinks with difficulty. Numeric answers are scored with an absolute tolerance stored in each task.

## How answers are verified (two independent paths)

1. **By construction**: each chart is rendered from a known data table; the answer is derived from that table.
2. **From pixels**: `vtf/verify.py` never reads the table. It re-opens each PNG, recovers the plotted values using only the axis
   calibration recorded at render time (bar top edge, line-marker centre, wedge pixel area), re-derives the answer with the same question
   logic and requires agreement. Disagreements go to `rejected.jsonl`; only `verified.jsonl` is used for evaluation.

Result on the shipped build (`--seed 2026`, 1,020 tasks): **1,020 / 1,020 accepted** (with a 3% axis-range / 3 pp pie table-level gate). Max recovery error: bar 2.06 units, line 3.24 units (log axes, where pixels near the top cover larger value steps),
pie 0.52 percentage points, stacked 1.17 units. On `python -m vtf mutate --n 100`, the verifier catches **99 / 100 (99.0%)** mutations (**51 / 51 = 100.0%** answer-changing, **48 / 49 = 98.0%** answer-invariant); see [VALIDATION.md](VALIDATION.md). While building this, the verifier caught a real renderer-geometry/text-pixel bug (one bar read 3.4 units high),
which is why it exists. `tests/` also checks that a tampered ground truth is rejected.

## Results so far (be careful how you read these)

| model | tasks | accuracy | note |
|---|---|---|---|
| random | 1,020 | 9.2 % (95 % CI 7.6-11.1) | floor |
| oracle | 1,020 | 100 % (95 % CI 99.6-100.0) | checks the scoring path |
| `openai:gemini-3.1-flash-lite` | 400 (stratified, `seed=0`) | 92.8 % (95 % CI 89.8-94.9) | `generativelanguage.googleapis.com/v1beta/openai`, run 2026-12-04; 0 API errors |
| `openai:gemini-3.5-flash-lite` (400-task paired) | 400 (stratified, `seed=0`) | 93.2 % (95 % CI 90.4-95.3) | `generativelanguage.googleapis.com/v1beta/openai`, run 2026-12-04; 0 API errors |
| `openai:gemini-3.5-flash-lite` (full dataset) | 1,020 (full) | 94.1 % (95 % CI 92.5-95.4) | completed 2026-12-05; 0 API errors; `easy` 100.0%, `medium` 96.6%, `hard` 94.6%, `expert` 93.1%, `stress` 86.3% |
| `file:claude_in_session` | 48 (12 per tier, 1 per question type) | 100 % (CI 92.6-100) | non-API in-session sample, 48 tasks, not comparable |

### Two-model comparison (same 400 stratified tasks, `seed=0`, 0 API errors)

| slice | `openai:gemini-3.1-flash-lite` | `openai:gemini-3.5-flash-lite` |
|---|---|---|
| Overall (`n=400`) | 92.8% (89.8%-94.9%) | 93.2% (90.4%-95.3%) |
| `easy` (`n=78`, MAE `n=41`) | 100.0% (95.3%-100.0%), MAE 0.00 | 100.0% (95.3%-100.0%), MAE 0.00 |
| `medium` (`n=82`, MAE `n=43`) | 93.9% (86.5%-97.4%), MAE 0.93 | 95.1% (88.1%-98.1%), MAE 0.94 |
| `hard` (`n=81`, MAE `n=43`) | 95.1% (88.0%-98.1%), MAE 0.77 | 92.6% (84.8%-96.6%), MAE 2.18 |
| `expert` (`n=80`, MAE `n=43`) | 91.2% (83.0%-95.7%), MAE 0.98 | 92.5% (84.6%-96.5%), MAE 0.86 |
| `stress` (`n=79`, MAE `n=42`) | 83.5% (73.9%-90.1%), MAE 4.52 | 86.1% (76.8%-92.0%), MAE 4.58 |
| `bar` (`n=120`) | 95.8% (90.6%-98.2%) | 95.8% (90.6%-98.2%) |
| `line` (`n=92`) | 87.0% (78.6%-92.4%) | 87.0% (78.6%-92.4%) |
| `pie` (`n=96`) | 87.5% (79.4%-92.7%) | 89.6% (81.9%-94.2%) |
| `stacked` (`n=92`) | 100.0% (96.0%-100.0%) | 100.0% (96.0%-100.0%) |

All accuracy differences between the two models on this 400-task subset are within overlapping 95% confidence intervals. Both models score 100.0% on `easy` and `stacked` and drop on `stress` (83.5% and 86.1%) and on `line` (87.0%) and `pie` (87.5% and 89.6%); see [report.md](data/report/report.md), [failures_openai_gemini-3.1-flash-lite.html](data/report/failures_openai_gemini-3.1-flash-lite.html), and [failures_openai_gemini-3.5-flash-lite.html](data/report/failures_openai_gemini-3.5-flash-lite.html).

**Full 1,020-task evidence (`openai:gemini-3.5-flash-lite`, 0 API errors):** `bar` 94.7% (`n=300`), `line` 90.0% (`n=240`), `pie` 91.7% (`n=240`), `stacked` 100.0% (`n=240`); `easy` 100.0% (MAE 0.01), `medium` 96.6% (MAE 0.91), `hard` 94.6% (MAE 1.54), `expert` 93.1% (MAE 1.02), `stress` 86.3% (MAE 5.98), with `n=204` tasks (`n=108` numeric) per tier; see [report.md](data/report/report.md) and [failures_openai_gemini-3.5-flash-lite.html](data/report/failures_openai_gemini-3.5-flash-lite.html).

## Log-axis ablation

`python -m vtf ablate-log --n 60 --seed 0` builds a 60-pair controlled ablation in `data/ablation/` by taking 60 `stress`-tier `bar`/`line` tasks and re-rendering the exact same data and questions with a linear axis (`log=False`), keeping every other `stress` setting unchanged.

- **Status:** **built and verified, not evaluated** (**60 / 60 accepted, 100.0% agreement** in `data/ablation/verification.json`; live model evaluation was not run because the Gemini API key hit `HTTP 429` quota limits and no API key env vars are currently set).
- **Command to evaluate once a key is set:** `python -m vtf ablate-log --data data --n 60 --seed 0 --eval-only --model openai:gemini-3.1-flash-lite --workers 1`

## Findings

1. **Stress-tier drop:** On the 400-task stratified subset (`seed=0`), `openai:gemini-3.1-flash-lite` drops from 100.0% on `easy` (`n=78`) to 83.5% on `stress` (`n=79`), and `openai:gemini-3.5-flash-lite` drops from 100.0% (`easy`, `n=78`) to 86.1% (`stress`, `n=79`; and 86.3% across `n=204` `stress` tasks in the full 1,020-task set).
2. **Near-tie / margin pattern:** Accuracy rises from about 85% (<2% margin) to about 96% (>10%), a modest trend with overlapping confidence intervals; bins with `n < 20` are indicative only (see Margin analysis below).
3. **Log-axis reading (confounded):** `openai:gemini-3.5-flash-lite` scores lower on log-scale charts, but log axes occur only in `stress` `bar`/`line` tasks, so log-axis difficulty is confounded with tier and chart family until `ablate-log` is evaluated.
4. **What stacked bars show:** Both models score 100.0% (`n=92` each on the 400-task subset) on `stacked` bars, which use linear axes starting at 0; the `stacked` family is therefore too easy to separate models (a limitation).

## Margin analysis

Generated by `python -m vtf margins --data data` ([margins.md](data/report/margins.md), [margins.png](data/report/margins.png)). All two-model comparisons below are restricted to the shared **400-task stratified subset** (`n=142` `argmax`/`argmin`/`max_increase` tasks). On this shared subset, accuracy rises from about 85% (<2% margin) to about 96% (>10%), a modest trend with overlapping confidence intervals (and bins with `n < 20` are indicative only):
- `openai:gemini-3.1-flash-lite`: **42/51 (82.4%, 95% CI 69.7%–90.4%)** for margin `<5%` vs **87/91 (95.6%, 95% CI 89.2%–98.3%)** for margin `>=5%`.
- `openai:gemini-3.5-flash-lite`: **46/51 (90.2%, 95% CI 79.0%–95.7%)** for margin `<5%` vs **87/91 (95.6%, 95% CI 89.2%–98.3%)** for margin `>=5%`.

| model | margin bin | n | accuracy (95% CI) |
|---|---|---|---|
| `openai:gemini-3.1-flash-lite` | `<2%` | 14 | 85.7% (60.1%-96.0%) |
| `openai:gemini-3.1-flash-lite` | `2-5%` | 37 | 81.1% (65.8%-90.5%) |
| `openai:gemini-3.1-flash-lite` | `5-10%` | 38 | 94.7% (82.7%-98.5%) |
| `openai:gemini-3.1-flash-lite` | `>10%` | 53 | 96.2% (87.2%-99.0%) |
| `openai:gemini-3.5-flash-lite` | `<2%` | 14 | 85.7% (60.1%-96.0%) |
| `openai:gemini-3.5-flash-lite` | `2-5%` | 37 | 91.9% (78.7%-97.2%) |
| `openai:gemini-3.5-flash-lite` | `5-10%` | 38 | 94.7% (82.7%-98.5%) |
| `openai:gemini-3.5-flash-lite` | `>10%` | 53 | 96.2% (87.2%-99.0%) |

Numeric `abs_err / tol` counts on the shared 400-task subset (`n=212` numeric tasks): `openai:gemini-3.1-flash-lite` has `<=1x`: 196, `1-2x`: 14, `>2x`: 2 (`stress`); `openai:gemini-3.5-flash-lite` has `<=1x`: 194, `1-2x`: 10, `>2x`: 8.

In the full 1,020-task set for `openai:gemini-3.5-flash-lite` (`n=540` numeric tasks, `n=360` margin-binned label tasks, all bins `n >= 31`): `<2%` 83.9% (`n=31`), `2-5%` 89.8% (`n=88`), `5-10%` 95.4% (`n=108`), `>10%` 97.7% (`n=133`), and numeric `abs_err / tol` counts are `<=1x`: 502, `1-2x`: 22, `>2x`: 16 (see [margins.md](data/report/margins.md) for per-tier counts).

## How to run in Docker

```bash
docker build -t visual-task-factory .
docker run --rm visual-task-factory
```

The container's default command runs `sh run_all.sh` (`build` -> `verify` -> `eval oracle random` -> `analyze` -> `audit`) with no API key required, exiting non-zero if verification agreement or `oracle` accuracy is below 100%.

Outside Docker, use `./run_all.sh` (Linux/macOS), `.\run_all.ps1` (Windows PowerShell), or `make all`.

## Declared models and tools

- **Runtime & libraries** (`requirements.txt`): Python 3.11+ (`python:3.11-slim` in Docker), `matplotlib==3.10.0`, `numpy==2.1.3`, `Pillow==12.3.0`, `pytest==9.1.1`.
- **Included baselines** (offline): `oracle` (ground-truth check) and `random` (floor baseline).
- **Pre-recorded session file**: `file:claude_in_session` (`data/results/file_claude_in_session.jsonl`, non-API in-session sample, 48 tasks, not comparable).
- **Optional external VLM adapters** (not run without API keys): `openai:<model-id>` (`OPENAI_API_KEY`, optional `OPENAI_BASE_URL`) and `anthropic:<model-id>` (`ANTHROPIC_API_KEY`).

## Limits

- Synthetic charts only (matplotlib, one rendering style); no real-world chart photos or scanned figures.
- Evaluated API models are from one provider (`generativelanguage.googleapis.com/v1beta/openai`).
- Partial coverage of the full 1,020-task dataset for `openai:gemini-3.1-flash-lite` (`400` of `1,020` stratified); `openai:gemini-3.5-flash-lite` completed all `1,020` tasks (`0` API errors).
- 64-token cap excluded reasoning-style models (`gemini-3.5-flash`, `gemma-4-31b-it`) because thinking/`<thought>` tokens exhausted the budget before emitting a final answer (`--max-tokens` is available on `vtf eval`).
- Tolerance-borderline numeric tasks exist (`1-2x` tolerance errors on the shared 400-task subset: 14 for `gemini-3.1-flash-lite`, 10 for `gemini-3.5-flash-lite`; 22 across all 1,020 tasks for `gemini-3.5-flash-lite`).
- Absolute-vs-proportional ambiguity of "rises the most" on log-scale line charts.
- Human spot-check (`audit.html`) completed (**50 / 50 agree** in [audit_summary.md](data/validation/audit_summary.md)); 17 shared failures were reviewed by a second reviewer (Claude): none shows an incorrect stored answer; they split between genuine model errors and tolerance-borderline cases. Not human-labelled by the team. Verifier shares the renderer's axis calibration, so it checks values and answer logic rather than tick-label OCR (see [VALIDATION.md](VALIDATION.md)).
- The `stacked` family scores 100.0% for both models and is therefore too easy to separate models.
- Most `(family, difficulty, qtype)` cells have `n=12` (or `4-5` in the 400-task subset), so cell-level percentages are coarse.

## Layout

```
vtf/tasks.py     generators, difficulty config, question logic (derive)
vtf/verify.py    pixel-based independent verifier and mutation checker
vtf/evaluate.py  prompting, parsing, scoring, stratified --sample, error taxonomy
vtf/analyze.py   headline findings, tables with Wilson CIs, MAE, error breakdown, charts
tests/           9 tests
data/            shipped 1,020-task build, verification.json, baseline results, report/, validation/
Dockerfile       reproducible python:3.11-slim offline pipeline image
run_all.sh       offline pipeline runner (Linux/macOS/Docker)
run_all.ps1      offline pipeline runner (Windows PowerShell)
Makefile         targets: test, build, eval, report, all
VALIDATION.md    verification agreement, mutation results, verifier bug fixes, test log
```

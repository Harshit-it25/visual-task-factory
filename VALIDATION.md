# Validation Evidence

## 1. Independent Pixel Verification (with 3% Table-Level Gate)

Result on the shipped dataset (`data/verification.json`, `--per-cell 12 --seed 2026`):

- **Total tasks:** 1,020
- **Accepted:** 1,020 / 1,020 (**100.0% agreement**)
- **Table-level gate:** Tasks are rejected if the recovered answer disagrees OR if `max_err` exceeds 3% of the axis range (`0.03 * (ymax - ymin)`, or 3.0 percentage points for `pie`). All 1,020 clean tasks pass both gates.
- **Agreement by family:** `bar`: 100.0%, `line`: 100.0%, `pie`: 100.0%, `stacked`: 100.0%
- **Agreement by difficulty:** `easy`: 100.0%, `medium`: 100.0%, `hard`: 100.0%, `expert`: 100.0%, `stress`: 100.0%
- **Max recovery error:**
  - `bar`: 2.061 units
  - `line`: 3.241 units (log axes, where top-end pixels span larger value steps)
  - `pie`: 0.520 percentage points
  - `stacked`: 1.169 units

## 2. Mutation Testing (`python -m vtf mutate`)

Command: `python -m vtf mutate --data data --n 100 --seed 0`
Output: `data/validation/mutation_report.json`

- **Overall:** **99 / 100 caught (99.0%)**
- **Answer-changing mutations** (change `derive()` output): **51 / 51 caught (100.0%)**
- **Answer-invariant mutations** (leave `derive()` output unchanged): **48 / 49 caught (98.0%)**

| mutation type | answer-changing (caught / n) | answer-invariant (caught / n) | overall |
|---|---|---|---|
| `change_answer` | 34/34 (100.0%) | 0/0 (-) | 34/34 (100.0%) |
| `shift_calibration` | 9/9 (100.0%) | 21/21 (100.0%) | 30/30 (100.0%) |
| `shift_value` | 4/4 (100.0%) | 20/20 (100.0%) | 24/24 (100.0%) |
| `swap_pie` | 4/4 (100.0%) | 7/8 (87.5%) | 11/12 (91.7%) |

**Why stacked-bar `shift_calibration` uses a 15% scale stretch and why 1 case is missed:**
- `recover_stacked()` measures segment heights as `v_top - v_bot`, so a uniform y-axis offset shift cancels out mathematically and cannot alter segment heights. Stretching the stacked-bar calibration by 15% tests scale sensitivity and is caught **30 / 30 (100.0%)**.
- `swap_pie` (1 missed out of 12, answer-invariant): the two swapped slices differed by ≤ 3 percentage points, within the 3 pp table-level gate.

## 3. Verifier Bugs Found and Fixed

1. **Bar text-pixel bug:** Anti-aliased value-label text pixels above a bar could extend a naive top-to-bottom pixel scan, causing a bar to read 3.4 units too high. Fixed in `recover_bar()` by walking upward from the axis base and stopping at the first non-bar-colored pixel.
2. **Stacked-bar legend-swatch / centered-label bug:** Centered white value labels inside `easy` stacked-bar segments split a segment's vertical color run into two pieces, causing `max(runs, key=len)` to measure only half the segment height (15–17 units off). Fixed in `recover_stacked()` by spanning `(hit[0], hit[-1] + 1)` across the full segment bounds, while keeping legend swatches outside the plot area so they cannot pollute plot-column scans.

## 4. Test Log

```text
$ python -m pytest -q tests
.........                                                                [100%]
9 passed, 14 warnings in 51.01s
```

## 5. Human Spot-Check

- Definition of "agree": the human read the chart and compared with the stored answer within the task's tolerance.
- **50 / 50 agree** from `data/audit.html` (0 disagree across all tiers: `easy` 11, `medium` 12, `hard` 10, `expert` 4, `stress` 13; `log` 6, `non-log` 44) -> [audit_summary.md](data/validation/audit_summary.md)
- Regenerate command: `python -m vtf audit --data data --n 50`
- Summarize exported labels: `python -m vtf audit-summary --data data --labels audit_labels.json`

## 6. Review of Shared Failures

- Review file: `data/report/shared_failures.html` (17 shared failures between `openai:gemini-3.5-flash-lite` and `openai:gemini-3.1-flash-lite` on the 400-task stratified subset, `seed=0`)
- 17 shared failures were reviewed by a second reviewer (Claude): none shows an incorrect stored answer; they split between genuine model errors and tolerance-borderline cases. Not human-labelled by the team.
- Regenerate command: `python -m vtf shared-failures --data data --models openai:gemini-3.5-flash-lite openai:gemini-3.1-flash-lite`

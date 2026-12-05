# Track 2 Submission Checklist

| Deliverable | Status | Repo File / Command |
|---|---|---|
| Runnable code (Python package + CLI) | [x] | `vtf/` (`python -m vtf build|eval|analyze|audit|mutate|failures|shared-failures|ablate-log|margins|audit-summary|failure-labels`) |
| Reproducible Docker environment | [x] | `Dockerfile`, `requirements.txt`, `run_all.sh` (`docker build -t visual-task-factory . && docker run --rm visual-task-factory`) |
| Local runners & Makefile | [x] | `run_all.ps1`, `run_all.sh`, `run_models.ps1`, `run_models.sh`, `Makefile` |
| Automated unit & docs-consistency tests | [x] | `tests/test_vtf.py` (`python -m pytest -q tests`) |
| Shipped verified dataset (1,020 tasks) | [x] | `data/verified.jsonl`, `data/images/`, `data/verification.json` |
| Controlled log-axis ablation (60 pairs, built & verified) | [x] | `data/ablation/tasks.jsonl`, `data/ablation/verification.json` (`60/60`, not yet model-evaluated) |
| Sample model outputs & evaluation report | [x] | `data/results/*.jsonl`, `data/report/report.md`, `data/report/margins.md`, `data/report/margins.png`, `data/report/accuracy_by_family_difficulty.png`, `data/report/heatmap_*.png` |
| Failure & shared-failure galleries | [x] | `data/report/failures_*.html`, `data/report/shared_failures.html` |
| Validation & mutation evidence | [x] | `VALIDATION.md`, `data/validation/mutation_report.json` |
| Technical explanation document | [x] | `TECHNICAL.md` |
| 50-task human spot-check | [x] | `audit_labels.json`, `data/validation/audit_summary.md` (**50 / 50 agree** in `VALIDATION.md`) |
| Shared-failures human review | [ ] | 17 shared failures were reviewed by a second reviewer (Claude): none shows an incorrect stored answer; they split between genuine model errors and tolerance-borderline cases. Not human-labelled by the team. |
| Walkthrough video (3–4 min) | [ ] | Follow `DEMO_SCRIPT.md` |
| Submission archive | [x] | `.\make_submission.ps1` -> `visual-task-factory-submission.zip` |

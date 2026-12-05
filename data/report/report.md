# Evaluation report

### Headline findings

- **file:claude_in_session**: 100.0% overall across 48 tasks with no major axis or tier drop.
- **openai:gemini-3.1-flash-lite**: drops 16.5 percentage points from easy to stress (100.0% to 83.5%).
- **openai:gemini-3.5-flash-lite**: loses 19.3 percentage points on log-scale charts (76.9% vs 96.2%) (confounded with stress tier and bar/line family).
- **oracle**: 100.0% overall across 1020 tasks with no major axis or tier drop.
- **random**: drops 9.3 percentage points from easy to stress (13.2% to 3.9%).

### Overall

| model | n | accuracy (95% CI) |
|---|---|---|
| file:claude_in_session | 48 | 100.0% (92.6%-100.0%) |
| openai:gemini-3.1-flash-lite | 400 | 92.8% (89.8%-94.9%) |
| openai:gemini-3.5-flash-lite | 1020 | 94.1% (92.5%-95.4%) |
| oracle | 1020 | 100.0% (99.6%-100.0%) |
| random | 1020 | 9.2% (7.6%-11.1%) |

### By chart family

| model | family | n | accuracy (95% CI) |
|---|---|---|---|
| file:claude_in_session | bar | 16 | 100.0% (80.6%-100.0%) |
| file:claude_in_session | line | 16 | 100.0% (80.6%-100.0%) |
| file:claude_in_session | pie | 16 | 100.0% (80.6%-100.0%) |
| openai:gemini-3.1-flash-lite | bar | 120 | 95.8% (90.6%-98.2%) |
| openai:gemini-3.1-flash-lite | line | 92 | 87.0% (78.6%-92.4%) |
| openai:gemini-3.1-flash-lite | pie | 96 | 87.5% (79.4%-92.7%) |
| openai:gemini-3.1-flash-lite | stacked | 92 | 100.0% (96.0%-100.0%) |
| openai:gemini-3.5-flash-lite | bar | 300 | 94.7% (91.5%-96.7%) |
| openai:gemini-3.5-flash-lite | line | 240 | 90.0% (85.6%-93.2%) |
| openai:gemini-3.5-flash-lite | pie | 240 | 91.7% (87.5%-94.5%) |
| openai:gemini-3.5-flash-lite | stacked | 240 | 100.0% (98.4%-100.0%) |
| oracle | bar | 300 | 100.0% (98.7%-100.0%) |
| oracle | line | 240 | 100.0% (98.4%-100.0%) |
| oracle | pie | 240 | 100.0% (98.4%-100.0%) |
| oracle | stacked | 240 | 100.0% (98.4%-100.0%) |
| random | bar | 300 | 8.0% (5.4%-11.6%) |
| random | line | 240 | 7.1% (4.5%-11.0%) |
| random | pie | 240 | 11.7% (8.2%-16.3%) |
| random | stacked | 240 | 10.4% (7.2%-14.9%) |

### By difficulty

| model | difficulty | n | accuracy (95% CI) |
|---|---|---|---|
| file:claude_in_session | easy | 12 | 100.0% (75.7%-100.0%) |
| file:claude_in_session | expert | 12 | 100.0% (75.7%-100.0%) |
| file:claude_in_session | hard | 12 | 100.0% (75.7%-100.0%) |
| file:claude_in_session | medium | 12 | 100.0% (75.7%-100.0%) |
| openai:gemini-3.1-flash-lite | easy | 78 | 100.0% (95.3%-100.0%) |
| openai:gemini-3.1-flash-lite | expert | 80 | 91.2% (83.0%-95.7%) |
| openai:gemini-3.1-flash-lite | hard | 81 | 95.1% (88.0%-98.1%) |
| openai:gemini-3.1-flash-lite | medium | 82 | 93.9% (86.5%-97.4%) |
| openai:gemini-3.1-flash-lite | stress | 79 | 83.5% (73.9%-90.1%) |
| openai:gemini-3.5-flash-lite | easy | 204 | 100.0% (98.2%-100.0%) |
| openai:gemini-3.5-flash-lite | expert | 204 | 93.1% (88.8%-95.9%) |
| openai:gemini-3.5-flash-lite | hard | 204 | 94.6% (90.6%-97.0%) |
| openai:gemini-3.5-flash-lite | medium | 204 | 96.6% (93.1%-98.3%) |
| openai:gemini-3.5-flash-lite | stress | 204 | 86.3% (80.9%-90.3%) |
| oracle | easy | 204 | 100.0% (98.2%-100.0%) |
| oracle | expert | 204 | 100.0% (98.2%-100.0%) |
| oracle | hard | 204 | 100.0% (98.2%-100.0%) |
| oracle | medium | 204 | 100.0% (98.2%-100.0%) |
| oracle | stress | 204 | 100.0% (98.2%-100.0%) |
| random | easy | 204 | 13.2% (9.3%-18.6%) |
| random | expert | 204 | 6.4% (3.8%-10.6%) |
| random | hard | 204 | 12.3% (8.4%-17.5%) |
| random | medium | 204 | 10.3% (6.8%-15.2%) |
| random | stress | 204 | 3.9% (2.0%-7.5%) |

### By question type

| model | family | qtype | n | accuracy (95% CI) |
|---|---|---|---|---|
| file:claude_in_session | bar | argmax | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | bar | argmin | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | bar | diff | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | bar | value | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | line | argmax | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | line | max_increase | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | line | net_change | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | line | value | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | pie | argmax | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | pie | argmin | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | pie | combined | 4 | 100.0% (51.0%-100.0%) |
| file:claude_in_session | pie | percent | 4 | 100.0% (51.0%-100.0%) |
| openai:gemini-3.1-flash-lite | bar | argmax | 23 | 100.0% (85.7%-100.0%) |
| openai:gemini-3.1-flash-lite | bar | argmin | 25 | 100.0% (86.7%-100.0%) |
| openai:gemini-3.1-flash-lite | bar | diff | 25 | 88.0% (70.0%-95.8%) |
| openai:gemini-3.1-flash-lite | bar | mean3 | 24 | 91.7% (74.2%-97.7%) |
| openai:gemini-3.1-flash-lite | bar | value | 23 | 100.0% (85.7%-100.0%) |
| openai:gemini-3.1-flash-lite | line | argmax | 24 | 100.0% (86.2%-100.0%) |
| openai:gemini-3.1-flash-lite | line | max_increase | 22 | 54.5% (34.7%-73.1%) |
| openai:gemini-3.1-flash-lite | line | net_change | 23 | 95.7% (79.0%-99.2%) |
| openai:gemini-3.1-flash-lite | line | value | 23 | 95.7% (79.0%-99.2%) |
| openai:gemini-3.1-flash-lite | pie | argmax | 23 | 91.3% (73.2%-97.6%) |
| openai:gemini-3.1-flash-lite | pie | argmin | 25 | 96.0% (80.5%-99.3%) |
| openai:gemini-3.1-flash-lite | pie | combined | 23 | 73.9% (53.5%-87.5%) |
| openai:gemini-3.1-flash-lite | pie | percent | 25 | 88.0% (70.0%-95.8%) |
| openai:gemini-3.1-flash-lite | stacked | argmax_total | 23 | 100.0% (85.7%-100.0%) |
| openai:gemini-3.1-flash-lite | stacked | argmin_total | 23 | 100.0% (85.7%-100.0%) |
| openai:gemini-3.1-flash-lite | stacked | group_total | 22 | 100.0% (85.1%-100.0%) |
| openai:gemini-3.1-flash-lite | stacked | segment_value | 24 | 100.0% (86.2%-100.0%) |
| openai:gemini-3.5-flash-lite | bar | argmax | 60 | 100.0% (94.0%-100.0%) |
| openai:gemini-3.5-flash-lite | bar | argmin | 60 | 96.7% (88.6%-99.1%) |
| openai:gemini-3.5-flash-lite | bar | diff | 60 | 88.3% (77.8%-94.2%) |
| openai:gemini-3.5-flash-lite | bar | mean3 | 60 | 88.3% (77.8%-94.2%) |
| openai:gemini-3.5-flash-lite | bar | value | 60 | 100.0% (94.0%-100.0%) |
| openai:gemini-3.5-flash-lite | line | argmax | 60 | 100.0% (94.0%-100.0%) |
| openai:gemini-3.5-flash-lite | line | max_increase | 60 | 75.0% (62.8%-84.2%) |
| openai:gemini-3.5-flash-lite | line | net_change | 60 | 93.3% (84.1%-97.4%) |
| openai:gemini-3.5-flash-lite | line | value | 60 | 91.7% (81.9%-96.4%) |
| openai:gemini-3.5-flash-lite | pie | argmax | 60 | 91.7% (81.9%-96.4%) |
| openai:gemini-3.5-flash-lite | pie | argmin | 60 | 100.0% (94.0%-100.0%) |
| openai:gemini-3.5-flash-lite | pie | combined | 60 | 81.7% (70.1%-89.4%) |
| openai:gemini-3.5-flash-lite | pie | percent | 60 | 93.3% (84.1%-97.4%) |
| openai:gemini-3.5-flash-lite | stacked | argmax_total | 60 | 100.0% (94.0%-100.0%) |
| openai:gemini-3.5-flash-lite | stacked | argmin_total | 60 | 100.0% (94.0%-100.0%) |
| openai:gemini-3.5-flash-lite | stacked | group_total | 60 | 100.0% (94.0%-100.0%) |
| openai:gemini-3.5-flash-lite | stacked | segment_value | 60 | 100.0% (94.0%-100.0%) |
| oracle | bar | argmax | 60 | 100.0% (94.0%-100.0%) |
| oracle | bar | argmin | 60 | 100.0% (94.0%-100.0%) |
| oracle | bar | diff | 60 | 100.0% (94.0%-100.0%) |
| oracle | bar | mean3 | 60 | 100.0% (94.0%-100.0%) |
| oracle | bar | value | 60 | 100.0% (94.0%-100.0%) |
| oracle | line | argmax | 60 | 100.0% (94.0%-100.0%) |
| oracle | line | max_increase | 60 | 100.0% (94.0%-100.0%) |
| oracle | line | net_change | 60 | 100.0% (94.0%-100.0%) |
| oracle | line | value | 60 | 100.0% (94.0%-100.0%) |
| oracle | pie | argmax | 60 | 100.0% (94.0%-100.0%) |
| oracle | pie | argmin | 60 | 100.0% (94.0%-100.0%) |
| oracle | pie | combined | 60 | 100.0% (94.0%-100.0%) |
| oracle | pie | percent | 60 | 100.0% (94.0%-100.0%) |
| oracle | stacked | argmax_total | 60 | 100.0% (94.0%-100.0%) |
| oracle | stacked | argmin_total | 60 | 100.0% (94.0%-100.0%) |
| oracle | stacked | group_total | 60 | 100.0% (94.0%-100.0%) |
| oracle | stacked | segment_value | 60 | 100.0% (94.0%-100.0%) |
| random | bar | argmax | 60 | 10.0% (4.7%-20.1%) |
| random | bar | argmin | 60 | 11.7% (5.8%-22.2%) |
| random | bar | diff | 60 | 6.7% (2.6%-15.9%) |
| random | bar | mean3 | 60 | 3.3% (0.9%-11.4%) |
| random | bar | value | 60 | 8.3% (3.6%-18.1%) |
| random | line | argmax | 60 | 11.7% (5.8%-22.2%) |
| random | line | max_increase | 60 | 13.3% (6.9%-24.2%) |
| random | line | net_change | 60 | 1.7% (0.3%-8.9%) |
| random | line | value | 60 | 1.7% (0.3%-8.9%) |
| random | pie | argmax | 60 | 16.7% (9.3%-28.0%) |
| random | pie | argmin | 60 | 16.7% (9.3%-28.0%) |
| random | pie | combined | 60 | 6.7% (2.6%-15.9%) |
| random | pie | percent | 60 | 6.7% (2.6%-15.9%) |
| random | stacked | argmax_total | 60 | 23.3% (14.4%-35.4%) |
| random | stacked | argmin_total | 60 | 16.7% (9.3%-28.0%) |
| random | stacked | group_total | 60 | 1.7% (0.3%-8.9%) |
| random | stacked | segment_value | 60 | 0.0% (0.0%-6.0%) |

### Mean absolute error on numeric tasks

| model | difficulty | n | MAE |
|---|---|---|---|
| file:claude_in_session | easy | 6 | 0.00 |
| file:claude_in_session | medium | 6 | 0.50 |
| file:claude_in_session | hard | 6 | 0.17 |
| file:claude_in_session | expert | 6 | 0.50 |
| openai:gemini-3.1-flash-lite | easy | 41 | 0.00 |
| openai:gemini-3.1-flash-lite | medium | 43 | 0.93 |
| openai:gemini-3.1-flash-lite | hard | 43 | 0.77 |
| openai:gemini-3.1-flash-lite | expert | 43 | 0.98 |
| openai:gemini-3.1-flash-lite | stress | 42 | 4.52 |
| openai:gemini-3.5-flash-lite | easy | 108 | 0.01 |
| openai:gemini-3.5-flash-lite | medium | 108 | 0.91 |
| openai:gemini-3.5-flash-lite | hard | 108 | 1.54 |
| openai:gemini-3.5-flash-lite | expert | 108 | 1.02 |
| openai:gemini-3.5-flash-lite | stress | 108 | 5.98 |
| oracle | easy | 108 | 0.00 |
| oracle | medium | 108 | 0.00 |
| oracle | hard | 108 | 0.00 |
| oracle | expert | 108 | 0.00 |
| oracle | stress | 108 | 0.00 |
| random | easy | 108 | 32.58 |
| random | medium | 108 | 56.51 |
| random | hard | 108 | 57.32 |
| random | expert | 108 | 60.81 |
| random | stress | 108 | 109.40 |

### Error breakdown

| model | wrong | runner_up | wrong_label | off_by_gt_10pct | off_by_le_10pct | unparseable |
|---|---|---|---|---|---|---|
| openai:gemini-3.1-flash-lite | 29 | 10 | 3 | 12 | 4 | 0 |
| openai:gemini-3.5-flash-lite | 60 | 16 | 6 | 27 | 11 | 0 |
| random | 926 | 87 | 321 | 511 | 7 | 0 |

### Weakest cells (n >= 5)

- random | bar / argmax / expert: 0% (n=12)
- random | bar / argmax / stress: 0% (n=12)
- random | bar / diff / easy: 0% (n=12)
- random | bar / diff / expert: 0% (n=12)
- random | bar / diff / stress: 0% (n=12)
- random | bar / mean3 / easy: 0% (n=12)
- random | bar / mean3 / expert: 0% (n=12)
- random | bar / mean3 / stress: 0% (n=12)

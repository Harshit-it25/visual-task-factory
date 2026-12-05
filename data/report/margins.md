# Margin and Tolerance-Ratio Analysis

## Winner-vs-Runner-Up Margin (% of axis range, shared n=400 tasks)

| model | margin bin | n | accuracy (95% CI) |
|---|---|---|---|
| openai:gemini-3.1-flash-lite | <2% | 14 | 85.7% (60.1%-96.0%) |
| openai:gemini-3.1-flash-lite | 2-5% | 37 | 81.1% (65.8%-90.5%) |
| openai:gemini-3.1-flash-lite | 5-10% | 38 | 94.7% (82.7%-98.5%) |
| openai:gemini-3.1-flash-lite | >10% | 53 | 96.2% (87.2%-99.0%) |
| openai:gemini-3.5-flash-lite | <2% | 14 | 85.7% (60.1%-96.0%) |
| openai:gemini-3.5-flash-lite | 2-5% | 37 | 91.9% (78.7%-97.2%) |
| openai:gemini-3.5-flash-lite | 5-10% | 38 | 94.7% (82.7%-98.5%) |
| openai:gemini-3.5-flash-lite | >10% | 53 | 96.2% (87.2%-99.0%) |

## Numeric Error / Tolerance Ratio (shared n=400 tasks)

| model | tier | n | <=1x (pass) | 1-2x | >2x | unparseable |
|---|---|---|---|---|---|---|
| openai:gemini-3.1-flash-lite | easy | 41 | 41 | 0 | 0 | 0 |
| openai:gemini-3.1-flash-lite | medium | 43 | 39 | 4 | 0 | 0 |
| openai:gemini-3.1-flash-lite | hard | 43 | 41 | 2 | 0 | 0 |
| openai:gemini-3.1-flash-lite | expert | 43 | 41 | 2 | 0 | 0 |
| openai:gemini-3.1-flash-lite | stress | 42 | 34 | 6 | 2 | 0 |
| openai:gemini-3.5-flash-lite | easy | 41 | 41 | 0 | 0 | 0 |
| openai:gemini-3.5-flash-lite | medium | 43 | 39 | 3 | 1 | 0 |
| openai:gemini-3.5-flash-lite | hard | 43 | 38 | 2 | 3 | 0 |
| openai:gemini-3.5-flash-lite | expert | 43 | 42 | 0 | 1 | 0 |
| openai:gemini-3.5-flash-lite | stress | 42 | 34 | 5 | 3 | 0 |

## Larger Scored Set for openai:gemini-3.5-flash-lite Only (n=1020, non-comparative)

| model | margin bin | n | accuracy (95% CI) |
|---|---|---|---|
| openai:gemini-3.5-flash-lite | <2% | 31 | 83.9% (67.4%-92.9%) |
| openai:gemini-3.5-flash-lite | 2-5% | 88 | 89.8% (81.7%-94.5%) |
| openai:gemini-3.5-flash-lite | 5-10% | 108 | 95.4% (89.6%-98.0%) |
| openai:gemini-3.5-flash-lite | >10% | 133 | 97.7% (93.6%-99.2%) |

## Numeric Error / Tolerance Ratio for openai:gemini-3.5-flash-lite Only (n=1020, non-comparative)

| model | tier | n | <=1x (pass) | 1-2x | >2x | unparseable |
|---|---|---|---|---|---|---|
| openai:gemini-3.5-flash-lite | easy | 108 | 108 | 0 | 0 | 0 |
| openai:gemini-3.5-flash-lite | medium | 108 | 101 | 6 | 1 | 0 |
| openai:gemini-3.5-flash-lite | hard | 108 | 101 | 3 | 4 | 0 |
| openai:gemini-3.5-flash-lite | expert | 108 | 104 | 1 | 3 | 0 |
| openai:gemini-3.5-flash-lite | stress | 108 | 88 | 12 | 8 | 0 |

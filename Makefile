PYTHON ?= python
DATA ?= data

.PHONY: test build eval report all

test:
	$(PYTHON) -m pytest -q tests

build:
	$(PYTHON) -m vtf build --out $(DATA) --per-cell 12 --seed 2026
	$(PYTHON) -c "import json,sys; d=json.load(open('$(DATA)/verification.json')); sys.exit(0 if d['agreement']==1.0 else 1)"

eval:
	$(PYTHON) -m vtf eval --data $(DATA) --model oracle random
	$(PYTHON) -c "import json,sys; rows=[json.loads(l) for l in open('$(DATA)/results/oracle.jsonl')]; sys.exit(0 if rows and all(r['correct'] for r in rows) else 1)"

report:
	$(PYTHON) -m vtf analyze --data $(DATA)
	$(PYTHON) -m vtf audit --data $(DATA) --n 50

all: test build eval report

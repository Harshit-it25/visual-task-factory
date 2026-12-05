#!/usr/bin/env sh
set -eu

OUT="${1:-data}"

python -m vtf build --out "$OUT" --per-cell 12 --seed 2026
python -c "import json,sys; d=json.load(open('$OUT/verification.json')); sys.exit(0 if d['agreement']==1.0 else 1)"

rm -f "$OUT/results/oracle.jsonl" "$OUT/results/random.jsonl"
python -m vtf eval --data "$OUT" --model oracle random
python -c "import json,sys; rows=[json.loads(l) for l in open('$OUT/results/oracle.jsonl')]; sys.exit(0 if rows and all(r['correct'] for r in rows) else 1)"

python -m vtf analyze --data "$OUT"
python -m vtf audit --data "$OUT" --n 50

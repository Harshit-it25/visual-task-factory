param([string]$Out = "data")
$ErrorActionPreference = "Stop"

python -m vtf build --out $Out --per-cell 12 --seed 2026
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -c "import json,sys; d=json.load(open(sys.argv[1]+'/verification.json')); sys.exit(0 if d['agreement']==1.0 else 1)" "$Out"
if ($LASTEXITCODE -ne 0) { Write-Error "Verification agreement < 100%"; exit 1 }

Remove-Item -Force "$Out/results/oracle.jsonl", "$Out/results/random.jsonl" -ErrorAction SilentlyContinue
python -m vtf eval --data $Out --model oracle random
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -c "import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]+'/results/oracle.jsonl')]; sys.exit(0 if rows and all(r['correct'] for r in rows) else 1)" "$Out"
if ($LASTEXITCODE -ne 0) { Write-Error "Oracle accuracy < 100%"; exit 1 }

python -m vtf analyze --data $Out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m vtf audit --data $Out --n 50
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

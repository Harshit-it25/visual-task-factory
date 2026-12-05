$ErrorActionPreference = "Stop"
$OutZip = "visual-task-factory-submission.zip"

python -c @"
import re, sys, zipfile
from pathlib import Path

root = Path('.')
out = Path('$OutZip')
exclude_dirs = {'__pycache__', '.pytest_cache', '.git', 'venv', '.venv'}
key_re = re.compile(r'(AQ\.[A-Za-z0-9_-]{10,}|hf_[A-Za-z0-9]{10,}|sk-ant-[A-Za-z0-9_-]{10,}|sk-proj-[A-Za-z0-9_-]{10,})')

files = []
for p in sorted(root.rglob('*')):
    if not p.is_file():
        continue
    if p.name == out.name or any(part in exclude_dirs for part in p.parts):
        continue
    if p.suffix in ('.key', '.env') or p.name.startswith('.env'):
        continue
    if p.suffix not in ('.png', '.pyc', '.zip'):
        txt = p.read_text(errors='ignore')
        m = key_re.search(txt)
        if m:
            print(f'ERROR: key-like string found in {p}', file=sys.stderr)
            sys.exit(1)
    files.append(p)

with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
    for p in files:
        zf.write(p, arcname=str(Path('visual-task-factory') / p))

size_mb = out.stat().st_size / (1024 * 1024)
print(f'wrote {out}: {len(files)} files, {out.stat().st_size} bytes ({size_mb:.2f} MB)')
"@
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

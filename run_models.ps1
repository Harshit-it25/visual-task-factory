param(
    [Parameter(ValueFromRemainingArguments=$true)]
    [string[]]$Models
)
$ErrorActionPreference = "Stop"

if (-not $Models -or $Models.Count -eq 0) {
    Write-Error "Usage: .\run_models.ps1 <model-spec> [<model-spec> ...]  (e.g. openai:gemini-2.5-flash)"
    exit 1
}

foreach ($m in $Models) {
    if ($m.StartsWith("openai:") -and -not $env:OPENAI_API_KEY) {
        Write-Error "OPENAI_API_KEY is not set (required for $m). Set it in your environment and retry."
        exit 1
    }
    if ($m.StartsWith("anthropic:") -and -not $env:ANTHROPIC_API_KEY) {
        Write-Error "ANTHROPIC_API_KEY is not set (required for $m). Set it in your environment and retry."
        exit 1
    }
}

foreach ($m in $Models) {
    python -m vtf eval --data data --model $m --sample 400 --workers 2
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

python -m vtf analyze --data data
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

foreach ($m in $Models) {
    python -m vtf failures --data data --model $m --n 30
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

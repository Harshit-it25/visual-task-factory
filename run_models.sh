#!/usr/bin/env sh
set -eu

if [ "$#" -eq 0 ]; then
    echo "Usage: ./run_models.sh <model-spec> [<model-spec> ...]  (e.g. openai:gemini-2.5-flash)" >&2
    exit 1
fi

for m in "$@"; do
    case "$m" in
        openai:*)
            if [ -z "${OPENAI_API_KEY:-}" ]; then
                echo "Error: OPENAI_API_KEY is not set (required for $m)." >&2
                exit 1
            fi
            ;;
        anthropic:*)
            if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
                echo "Error: ANTHROPIC_API_KEY is not set (required for $m)." >&2
                exit 1
            fi
            ;;
    esac
done

for m in "$@"; do
    python -m vtf eval --data data --model "$m" --sample 400 --workers 2
done

python -m vtf analyze --data data

for m in "$@"; do
    python -m vtf failures --data data --model "$m" --n 30
done

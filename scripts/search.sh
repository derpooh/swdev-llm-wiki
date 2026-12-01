#!/usr/bin/env bash
set -euo pipefail

# Usage: ./scripts/search.sh <query> [wiki-path]

if [ "${1:-}" = "" ]; then
  echo "Usage: $0 <query> [wiki-path]" >&2
  exit 2
fi

QUERY="$1"
WIKI="${2:-wiki}"

if [ ! -d "$WIKI" ]; then
  echo "[ERROR] wiki path not found: $WIKI" >&2
  exit 1
fi

if ! command -v rg >/dev/null 2>&1; then
  echo "[ERROR] Install ripgrep and make sure rg is on PATH." >&2
  exit 127
fi

rg --type md -l "$QUERY" "$WIKI" | while IFS= read -r file; do
  echo "=== $file ==="
  rg -n --context 2 "$QUERY" "$file"
  echo
done

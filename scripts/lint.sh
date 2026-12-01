#!/usr/bin/env bash
set -eu

if ! command -v rg >/dev/null 2>&1; then
  echo "[ERROR] Install ripgrep and make sure rg is on PATH." >&2
  exit 127
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] Install Python 3.8 or later and make sure python3 is on PATH." >&2
  exit 127
fi
exec python3 -B "$(dirname "$0")/wiki_lint.py" "$@"

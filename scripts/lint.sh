#!/usr/bin/env bash
set -u

# Usage:
#   ./scripts/lint.sh
#   ./scripts/lint.sh <wiki-path>

WIKI="${1:-wiki}"
STATUS=0

ok() { echo "[OK] $*"; }
warn() { echo "[WARN] $*"; }
error() { echo "[ERROR] $*"; STATUS=1; }

if [ ! -d "$WIKI" ]; then
  error "wiki path not found: $WIKI"
  exit "$STATUS"
fi

if ! command -v rg >/dev/null 2>&1; then
  echo "[ERROR] Install ripgrep and make sure rg is on PATH." >&2
  exit 127
fi

INDEX="$WIKI/index.md"

if [ ! -f "$INDEX" ]; then
  error "missing index: $INDEX"
else
  ok "index exists: $INDEX"
fi

check_wikilinks() {
  local matches scan_status=0
  matches="$(rg -n -o --glob '*.md' '\[\[[^]]+\]\]' -- "$WIKI")" || scan_status=$?
  case "$scan_status" in
    0) ;;
    1) ok "no wikilinks found"; return ;;
    *) error "could not scan wikilinks in $WIKI (rg exited with $scan_status)"; return ;;
  esac

  while IFS= read -r match; do
    local file="${match%%:*}"
    local rest="${match#*:}"
    local link="${rest#*[[}"
    link="${link%%]]*}"

    if [ "$link" = "" ]; then
      continue
    fi

    case "$link" in
      http://*|https://*|mailto:*) continue ;;
    esac

    local target="$WIKI/$link.md"
    if [ ! -f "$target" ]; then
      error "broken wikilink in $file: [[$link]] -> $target"
    fi
  done <<< "$matches"
  ok "wikilinks checked"
}

check_index_entries() {
  if [ ! -f "$INDEX" ]; then
    return
  fi

  local checked=0
  while IFS= read -r file; do
    case "$file" in
      "$WIKI/index.md"|"$WIKI/log.md"|"$WIKI/schema.md"|"$WIKI"/.*.md) continue ;;
    esac

    checked=$((checked + 1))
    local rel="${file#"$WIKI"/}"
    if ! grep -Fq "$rel" "$INDEX"; then
      error "page missing from index: $rel"
    fi
  done < <(find "$WIKI" -type f -name '*.md' | sort)

  ok "index entries checked: $checked pages"
}

check_trailing_newline() {
  local checked=0
  while IFS= read -r file; do
    checked=$((checked + 1))
    if [ -s "$file" ] && [ "$(tail -c 1 "$file" | wc -l | tr -d ' ')" -eq 0 ]; then
      error "missing trailing newline: $file"
    fi
  done < <(find "$WIKI" -type f -name '*.md' | sort)

  ok "trailing newlines checked: $checked files"
}

check_empty_pages() {
  while IFS= read -r file; do
    local bytes
    bytes="$(wc -c < "$file" | tr -d ' ')"
    if [ "$bytes" -lt 50 ]; then
      warn "suspiciously small page: $file ($bytes bytes)"
    fi
  done < <(find "$WIKI" -type f -name '*.md' | sort)
}

check_required_dirs() {
  local dirs=(architecture issues components quirks decisions synthesis)
  local name
  for name in "${dirs[@]}"; do
    if [ ! -d "$WIKI/$name" ]; then
      warn "missing standard wiki directory: $WIKI/$name"
    fi
  done
}

check_required_dirs
check_wikilinks
check_index_entries
check_trailing_newline
check_empty_pages

if [ "$STATUS" -eq 0 ]; then
  ok "wiki lint passed"
else
  error "wiki lint failed"
fi

exit "$STATUS"

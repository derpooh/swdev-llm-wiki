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

INDEX="$WIKI/index.md"

if [ ! -f "$INDEX" ]; then
  error "missing index: $INDEX"
else
  ok "index exists: $INDEX"
fi

check_wikilinks() {
  local found=0
  while IFS= read -r match; do
    found=1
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
  done < <(rg -n -o '\[\[[^]]+\]\]' "$WIKI" --glob '*.md' 2>/dev/null)

  if [ "$found" -eq 0 ]; then
    ok "no wikilinks found"
  else
    ok "wikilinks checked"
  fi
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

#!/usr/bin/env bash
set -euo pipefail

MODE=""
WIKI="wiki"
TICKET_PREFIX="[PROJ-NNN]"
TARGET="."
CREATE_AGENTS="ask"

usage() {
  cat <<USAGE
Usage: ./scripts/init.sh [options]

Options:
  --mode <initial-fill|template|minimal|adopt-docs>
  --wiki-path <path>          Default: wiki
  --ticket-prefix <prefix>    Default: [PROJ-NNN]
  --target <path>             Default: current directory
  --agents <yes|no|ask>       Default: ask
  -h, --help
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --mode) MODE="${2:-}"; shift 2 ;;
    --wiki-path) WIKI="${2:-}"; shift 2 ;;
    --ticket-prefix) TICKET_PREFIX="${2:-}"; shift 2 ;;
    --target) TARGET="${2:-}"; shift 2 ;;
    --agents) CREATE_AGENTS="${2:-}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage; exit 2 ;;
  esac
done

case "$MODE" in
  "") ;;
  initial-fill|template|minimal|adopt-docs) ;;
  *) echo "Invalid mode: $MODE" >&2; exit 2 ;;
esac

if [ "$MODE" = "" ]; then
  cat <<MENU
Choose initialization mode:

1. Initial fill (recommended)
   Create wiki structure and ask the LLM to seed starter pages from repo docs/code.

2. Template only
   Create empty wiki structure, schema, AGENTS.md, and scripts.

3. Minimal project map
   Create structure plus project-overview, tech-stack, repository-map request.

4. Adopt existing docs
   Create wiki and ask the LLM to ingest selected docs/plans into durable pages.

MENU
  printf "Mode [1]: "
  read -r choice
  case "${choice:-1}" in
    1) MODE="initial-fill" ;;
    2) MODE="template" ;;
    3) MODE="minimal" ;;
    4) MODE="adopt-docs" ;;
    *) echo "Invalid choice: $choice" >&2; exit 2 ;;
  esac
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$(cd "$TARGET" && pwd)"
DATE="$(date +%F)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] Install Python 3.8 or later and make sure python3 is on PATH." >&2
  exit 127
fi

mkdir -p "$DEST/$WIKI" "$DEST/$WIKI/architecture" "$DEST/$WIKI/issues" "$DEST/$WIKI/components" "$DEST/$WIKI/quirks" "$DEST/$WIKI/decisions" "$DEST/$WIKI/synthesis" "$DEST/scripts"

touch "$DEST/$WIKI/architecture/.gitkeep" "$DEST/$WIKI/issues/.gitkeep" "$DEST/$WIKI/components/.gitkeep" "$DEST/$WIKI/quirks/.gitkeep" "$DEST/$WIKI/decisions/.gitkeep" "$DEST/$WIKI/synthesis/.gitkeep"

python3 - "$DEST/.gitignore" <<'PYTHON'
from pathlib import Path
import sys

path = Path(sys.argv[1])
if path.is_symlink():
    print("[WARN] Add .obsidian/ to the repository's managed ignore rules.")
else:
    existing = path.read_bytes() if path.exists() else b""
    if b".obsidian/" not in existing.splitlines():
        newline = b"\r\n" if b"\r\n" in existing else b"\n"
        with path.open("ab") as rules:
            if existing and not existing.endswith(b"\n"):
                rules.write(newline)
            rules.write(b".obsidian/" + newline)
PYTHON

copy_if_missing() {
  local src="$1"
  local dst="$2"
  if [ -e "$dst" ]; then
    echo "[SKIP] exists: $dst"
  else
    cp "$src" "$dst"
    echo "[OK] created: $dst"
  fi
}

render_template() {
  python3 - "$1" "$WIKI" "$TICKET_PREFIX" <<'PYTHON'
import re
import shlex
import sys
from pathlib import Path

source, wiki, ticket = sys.argv[1:]
text = Path(source).read_text(encoding="utf-8").replace("[PROJ-NNN]", ticket)
text = re.sub(r"(?<![\w./-])wiki/", lambda _: wiki + "/", text)
text = re.sub(r"(scripts/(?:lint\.sh|rotate_log\.py)(?: --add \S+)? )wiki\b",
              lambda match: match[1] + shlex.quote(wiki), text)
sys.stdout.write(text)
PYTHON
}

copy_if_missing "$ROOT/.mailmap" "$DEST/.mailmap"
copy_if_missing "$ROOT/wiki/index.md" "$DEST/$WIKI/index.md"
copy_if_missing "$ROOT/prompts/lint.md" "$DEST/$WIKI/.lint-request.md"
if [ -e "$DEST/$WIKI/log.md" ]; then
  echo "[SKIP] exists: $DEST/$WIKI/log.md"
else
  {
    cat "$ROOT/wiki/log.md"
    printf '\n## [%s] init | Initial setup\n\nCreated the wiki catalog and journal.\n' "$DATE"
  } > "$DEST/$WIKI/log.md"
  echo "[OK] created: $DEST/$WIKI/log.md"
fi
if [ -e "$DEST/$WIKI/schema.md" ]; then
  echo "[SKIP] exists: $DEST/$WIKI/schema.md"
else
  render_template "$ROOT/WIKI_SCHEMA.md" > "$DEST/$WIKI/schema.md"
  echo "[OK] created: $DEST/$WIKI/schema.md"
fi
for script in lint.sh search.sh wiki_lint.py wiki_markdown.py rotate_log.py merge_wiki.py; do
  copy_if_missing "$ROOT/scripts/$script" "$DEST/scripts/$script"
done
chmod +x "$DEST/scripts/lint.sh" "$DEST/scripts/search.sh"

if [ "$CREATE_AGENTS" = "ask" ]; then
  if [ -f "$DEST/AGENTS.md" ]; then
    CREATE_AGENTS="snippet"
  else
    CREATE_AGENTS="yes"
  fi
fi

AGENTS_SNIPPET="$DEST/AGENTS.md.swdev-llm-wiki.patch.md"
if [ "$CREATE_AGENTS" = "yes" ]; then
  if [ -f "$DEST/AGENTS.md" ]; then
    render_template "$ROOT/AGENTS.md" > "$AGENTS_SNIPPET"
    echo "[WARN] AGENTS.md exists; wrote snippet: $AGENTS_SNIPPET"
  else
    render_template "$ROOT/AGENTS.md" > "$DEST/AGENTS.md"
    echo "[OK] created: $DEST/AGENTS.md"
  fi
elif [ "$CREATE_AGENTS" = "snippet" ]; then
  render_template "$ROOT/AGENTS.md" > "$AGENTS_SNIPPET"
  echo "[OK] wrote AGENTS snippet: $AGENTS_SNIPPET"
fi

PROMPT_SRC="$ROOT/prompts/initial-fill.md"
case "$MODE" in
  template) PROMPT_SRC="$ROOT/prompts/ongoing-ingest.md" ;;
  minimal) PROMPT_SRC="$ROOT/prompts/minimal-project-map.md" ;;
  adopt-docs) PROMPT_SRC="$ROOT/prompts/adopt-existing-docs.md" ;;
esac

{
  echo "# LLM Wiki Init Request"
  echo
  echo "Mode: $MODE"
  echo "Wiki path: $WIKI"
  echo "Ticket prefix: $TICKET_PREFIX"
  echo "Date: $DATE"
  echo
  render_template "$PROMPT_SRC"
} > "$DEST/$WIKI/.init-request.md"

echo "[OK] wrote: $DEST/$WIKI/.init-request.md"

if [ -x "$DEST/scripts/lint.sh" ]; then
  (cd "$DEST" && ./scripts/lint.sh "$WIKI")
fi

cat <<NEXT

Next steps:
1. Ask your LLM agent to execute: $WIKI/.init-request.md
2. Review generated wiki pages.
3. Run: ./scripts/lint.sh $WIKI
NEXT

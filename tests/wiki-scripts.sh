#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
fixture="$(mktemp -d)"
trap 'rm -rf "$fixture"' EXIT
wiki="$fixture/wiki"
mkdir -p "$wiki/components" "$fixture/empty-path" "$fixture/failing-rg"
echo '[Example](components/example.md)' > "$wiki/index.md"
echo '# Wiki Log' > "$wiki/log.md"
page="$wiki/components/example.md"

expect_status() {
  local expected="$1" actual=0
  shift
  "$@" > "$fixture/stdout" 2> "$fixture/stderr" || actual=$?
  if [ "$actual" -ne "$expected" ]; then
    cat "$fixture/stdout" "$fixture/stderr" >&2
    echo "Expected exit $expected, got $actual from $*" >&2
    exit 1
  fi
}

echo 'Searchable example' > "$page"
expect_status 0 scripts/lint.sh "$wiki"
expect_status 0 scripts/search.sh Searchable "$wiki"
grep -Fq '1:Searchable example' "$fixture/stdout"
expect_status 1 scripts/search.sh absent "$wiki"

echo '[[components/example]]' >> "$page"
expect_status 0 scripts/lint.sh "$wiki"
echo '[[components/missing]]' >> "$page"
expect_status 1 scripts/lint.sh "$wiki"
grep -Fq 'broken wikilink' "$fixture/stdout"

expect_status 127 env PATH="$fixture/empty-path" "$BASH" scripts/lint.sh "$wiki"
grep -Fq 'ripgrep' "$fixture/stderr"
expect_status 127 env PATH="$fixture/empty-path" "$BASH" scripts/search.sh example "$wiki"
grep -Fq 'ripgrep' "$fixture/stderr"

printf '#!/bin/sh\nexit 2\n' > "$fixture/failing-rg/rg"
chmod +x "$fixture/failing-rg/rg"
expect_status 1 env PATH="$fixture/failing-rg:$PATH" scripts/lint.sh "$wiki"
grep -Fq 'could not scan wikilinks' "$fixture/stdout"

echo 'Wiki script checks passed.'

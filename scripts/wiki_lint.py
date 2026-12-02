"""Check wiki navigation, Markdown links and journal consistency."""
import argparse
import os
import re
import shlex
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from rotate_log import ARCHIVE, LIMIT, journal
from wiki_markdown import links, local_path, prose_lines, target_for


def lint(root, review, *, repository=None, report=print, stale_days=365, strict=False):
    failed = False

    def error(message):
        nonlocal failed
        failed = True
        report(f"[ERROR] {message}")

    scan = subprocess.run(["rg", "--files", "--no-ignore", "-0", "-g", "*.md", "-g", "!.*", "-g", "!**/.*/**", "--", str(root)],
                          stdout=subprocess.PIPE)
    if scan.returncode not in (0, 1):
        error(f"could not scan wikilinks in {root} (rg exited with {scan.returncode})")
        return 1
    files = sorted(Path(os.fsdecode(name)) for name in scan.stdout.split(b"\0") if name)
    index, log = root / "index.md", root / "log.md"
    for path in (index, log):
        if path not in files:
            error(f"missing file: {path}")
    for name in ("architecture", "issues", "components", "quirks", "decisions", "synthesis"):
        if not (root / name).is_dir():
            report(f"[WARN] missing standard wiki directory: {root / name}")

    catalogs = {path for path in files if path.name == "index.md"}
    archives = {path for path in files if path.parent == root and ARCHIVE.fullmatch(path.name)}
    topics = set(files) - catalogs - archives - {log, root / "schema.md"}
    entries = defaultdict(list)
    cited = set()
    events = {}
    for path in files:
        if path.parent == root and path.match("log-archive-*.md") and path not in archives:
            error(f"{path}: expected log-archive-YYYY-MM.md")
        raw = path.read_bytes()
        if raw and not raw.endswith(b"\n"):
            error(f"{path}: missing trailing newline")
        if path in catalogs and len(raw) > 30_000:
            report(f"[WARN] {path}: catalog exceeds 30 KB, consider section indexes")
        try:
            text = raw.decode()
            nonspace_chars = sum(not char.isspace() for char in text)
            if path in topics and nonspace_chars == 0:
                error(f"empty topic page: {path}")
            elif nonspace_chars < 50:
                message = f"suspiciously small page: {path} ({nonspace_chars} non-whitespace characters)"
                if strict and path in topics:
                    error(message)
                else:
                    report(f"[WARN] {message}")
            for number, line in prose_lines(text, path):
                for link in links(line):
                    target = target_for(link, path, root)
                    if target is None:
                        continue
                    if repository is not None and target != repository and repository not in target.parents:
                        error(f"{path}:{number}: local link leaves the repository: {link.destination}")
                        continue
                    if not target.exists() or (link.wiki and (root not in target.parents or not target.is_file())):
                        kind = "wikilink" if link.wiki else "Markdown link"
                        error(f"{path}:{number}: broken {kind}: {link.destination}")
                    elif link.wiki and any(part in (".", "..", "") for part in local_path(link.destination).split("/")):
                        error(f"{path}:{number}: use a wiki-root-relative path: {link.destination}")
                    if path in catalogs and link.entry:
                        entries[target].append((path, number))
                    if path in topics and target != path:
                        cited.add(target)
                if review and path in topics:
                    updated = re.match(r"^\*?(?:Updated|Date): (\d{4}-\d\d-\d\d)\b", line)
                    if updated:
                        try:
                            age = date.today() - date.fromisoformat(updated[1])
                            if age.days > stale_days:
                                report(f"[WARN] {path}:{number}: recorded date is over {stale_days} days old")
                        except ValueError:
                            report(f"[WARN] {path}:{number}: invalid review date {updated[1]}")
            if path == log or path in archives:
                month = ARCHIVE.fullmatch(path.name)[1] if path in archives else None
                _, items = journal(text, path, month)
                events[path] = items
                if path == log and len(items) > LIMIT:
                    error(f"{path}: {len(items)} recent events, run python3 -B scripts/rotate_log.py {shlex.quote(str(root))}")
        except (UnicodeError, ValueError) as exc:
            error(f"{path}: {exc}" if isinstance(exc, UnicodeError) else str(exc))

    # The nearest ancestor index owns each entry. Section indexes are listed one level up.
    for page in sorted(topics | archives | (catalogs - {index})):
        owner = index
        start = page.parent.parent if page in catalogs else page.parent
        for directory in (start, *start.parents):
            if directory / "index.md" in catalogs:
                owner = directory / "index.md"
                break
            if directory == root:
                break
        rows = entries[page]
        if not rows:
            error(f"{owner}: missing catalog entry for {page.relative_to(root)}")
        for source, line in rows:
            if source != owner:
                error(f"{source}:{line}: entry for {page.name} belongs in {owner}")
        if len(rows) > 1:
            locations = ", ".join(f"{source}:{line}" for source, line in rows)
            error(f"duplicate catalog entry for {page.relative_to(root)}: {locations}")
        if review and page in topics and page not in cited:
            report(f"[WARN] {page}: no incoming link from another topic page")

    recent = events.get(log, [])
    recent_keys = {event.key for event in recent}
    for path in sorted(archives):
        for event in events.get(path, []):
            if event.key in recent_keys:
                error(f"{path}:{event.line}: event also present in {log}")
            if recent and event.day > recent[-1].day:
                error(f"{path}:{event.line}: archived event is newer than the oldest recent event")
    report("Wiki lint failed." if failed else "[OK] wiki lint passed")
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wiki", type=Path, nargs="?", default=Path("wiki"))
    parser.add_argument("--review", action="store_true", help="flag older pages and uncited topics")
    parser.add_argument("--strict", action="store_true",
                        help="fail on topic pages with fewer than 50 non-whitespace characters")
    parser.add_argument("--stale-days", type=int, help="enable review with this age threshold in days (default 365)")
    args = parser.parse_args()
    if args.stale_days is not None and args.stale_days < 0:
        parser.error("--stale-days must be nonnegative")
    if not args.wiki.is_dir():
        parser.exit(1, f"[ERROR] wiki path not found: {args.wiki}\n")
    try:
        return lint(args.wiki.resolve(), args.review or args.stale_days is not None,
                    stale_days=365 if args.stale_days is None else args.stale_days, strict=args.strict)
    except OSError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

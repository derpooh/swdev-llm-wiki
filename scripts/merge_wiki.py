"""Git merge driver for independent catalog additions and complete journal events."""
import argparse
import difflib
import subprocess
import sys
from pathlib import Path

from rotate_log import ARCHIVE, LIMIT, journal
from wiki_markdown import links, prose_lines, target_for


def row_target(line, path):
    for link in links(line):
        if link.entry:
            return target_for(link, path, path.parent)
    return None


def merge_catalog(base, ours, theirs, path):
    original = base.splitlines(keepends=True)
    added = {}
    for text in (ours, theirs):
        lines = text.splitlines(keepends=True)
        for op, start, _, first, end in difflib.SequenceMatcher(None, original, lines, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            if op != "insert":
                raise ValueError("Review competing edits to existing catalog text")
            block = lines[first:end]
            blocks = added.setdefault(start, [])
            if block not in blocks:
                blocks.append(block)
    for position in sorted(added, reverse=True):
        blocks = added[position]
        merged = blocks[0]
        if len(blocks) == 2:
            left, right = blocks
            merged = []
            for op, i, j, k, end in difflib.SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
                if op == "equal":
                    merged.extend(left[i:j])
                    continue
                rows = left[i:j] + right[k:end]
                if any(line.strip() and row_target(line, path) is None for line in rows):
                    raise ValueError("Review the new catalog structure")
                merged.extend(rows)
        original[position:position] = merged
    return "".join(original)


def check_catalog(combined, path):
    seen = set()
    for _, line in prose_lines(combined, path):
        target = row_target(line, path)
        if target is not None:
            if target in seen:
                raise ValueError("Review duplicate catalog entries")
            seen.add(target)


def merge_journal(base, ours, theirs, path):
    archive = ARCHIVE.fullmatch(path.name)
    month = archive[1] if archive else None
    prefix, original = journal(base, path, month)
    old_keys = [entry.key for entry in original]
    old_set = set(old_keys)
    by_heading = {}
    for text in (ours, theirs):
        intro, events = journal(text, path, month)
        if intro.strip() != prefix.strip() and base:
            raise ValueError("Review changes to the journal introduction")
        if not base and by_heading and intro.strip() != prefix.strip():
            raise ValueError("Review competing archive introductions")
        prefix = intro
        retained = [entry.key for entry in events if entry.key in old_set]
        if retained != old_keys and (archive or len(events) != LIMIT or retained != old_keys[:len(retained)]):
            raise ValueError("Review changes to existing journal events")
        for entry in events:
            title = entry.key.splitlines()[0]
            if title in by_heading and by_heading[title].key != entry.key:
                raise ValueError("Review different bodies for the same journal heading")
            by_heading[title] = entry
    for entry in original:
        heading = entry.key.splitlines()[0]
        if heading in by_heading and by_heading[heading].key != entry.key:
            raise ValueError("Review edited journal events")
        by_heading[heading] = entry
    newline = "\r\n" if "\r\n" in ours else "\n"
    parts = [prefix.rstrip("\r\n")] if prefix.strip() else []
    ordered = sorted(by_heading.values(), key=lambda e: (e.day, e.key not in old_set), reverse=True)
    parts.extend(e.key.replace("\n", newline) for e in ordered)
    return (newline * 2).join(parts) + newline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "ours", "theirs", "path"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        base, ours, theirs = (p.read_bytes().decode() for p in (args.base, args.ours, args.theirs))
        if args.path.name == "index.md":
            # Preserve ordinary clean text merges, including unrelated description edits.
            native = subprocess.run(["git", "merge-file", "-p", str(args.ours), str(args.base), str(args.theirs)],
                                    stdout=subprocess.PIPE)
            if native.returncode == 0:
                merged = native.stdout.decode()
            else:
                merged = merge_catalog(base, ours, theirs, args.path)
            check_catalog(merged, args.path)
        elif args.path.name == "log.md" or ARCHIVE.fullmatch(args.path.name):
            merged = merge_journal(base, ours, theirs, args.path)
        else:
            raise ValueError("Configure this driver only for wiki catalogs and journals")
        args.ours.write_bytes(merged.encode())
        return 0
    except (ValueError, OSError) as exc:
        print(f"{args.path}: {exc}", file=sys.stderr)
        subprocess.run(["git", "merge-file", str(args.ours), str(args.base), str(args.theirs)])
        return 1


if __name__ == "__main__":
    sys.exit(main())

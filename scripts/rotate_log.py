"""Keep recent events in log.md and publish older entries in monthly archives."""
import argparse
import os
import re
import sys
from collections import defaultdict
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple

from wiki_markdown import links, prose_lines, target_for


LIMIT = 20
ARCHIVE = re.compile(r"log-archive-(\d{4}-(?:0[1-9]|1[0-2]))\.md")
HEADER = re.compile(r"## \[(\d{4}-\d\d-\d\d)\]\s+[^|\s]+\s*\|\s*\S.*")


class Event(NamedTuple):
    day: date
    body: str
    line: int

    @property
    def key(self):
        return self.body.rstrip("\r\n").replace("\r\n", "\n")


def journal(text, path, month=None):
    lines = text.splitlines(keepends=True)
    starts = []
    for number, line in prose_lines(text, path):
        if not re.match(r"^##\s+\[(?:\d|YYYY)", line):
            continue
        match = HEADER.fullmatch(line)
        if not match:
            raise ValueError(f"{path}:{number}: expected ## [YYYY-MM-DD] type | title with a real date")
        try:
            day = date.fromisoformat(match[1])
        except ValueError:
            raise ValueError(f"{path}:{number}: invalid event date {match[1]}") from None
        if starts and day > starts[-1][1]:
            raise ValueError(f"{path}:{number}: move newer events above older ones")
        if month and not match[1].startswith(month):
            raise ValueError(f"{path}:{number}: event belongs in the archive for {match[1][:7]}")
        starts.append((number, day))

    end = len(lines) + 1
    preamble = "".join(lines[:starts[0][0] - 1]) if starts else text
    events = []
    seen = set()
    for i, (line, day) in enumerate(starts):
        stop = starts[i + 1][0] if i + 1 < len(starts) else end
        event = Event(day, "".join(lines[line - 1:stop - 1]), line)
        if event.key in seen:
            raise ValueError(f"{path}:{line}: duplicate log event")
        events.append(event)
        seen.add(event.key)
    return preamble, events


def archive_index(text, index, archives):
    listed = {target_for(link, index, index.parent)
              for _, line in prose_lines(text, index) for link in links(line) if link.entry}
    missing = sorted(set(archives) - listed, reverse=True)
    if not missing:
        return text
    newline = "\r\n" if "\r\n" in text else "\n"
    rows = "".join(f"- [{ARCHIVE.fullmatch(path.name)[1]}]({path.name}){newline}" for path in missing)
    for number, line in prose_lines(text, index):
        if line.strip() == "## Log archives":
            lines = text.splitlines(keepends=True)
            prefix = "".join(lines[:number]).rstrip("\r\n") + newline * 2
            return prefix + rows + "".join(lines[number:])
    return text.rstrip("\r\n") + newline * 2 + "## Log archives" + newline * 2 + rows


def rotation(root, addition=None, *, historical=False, require_new=False):
    log, index = root / "log.md", root / "index.md"
    original = {p: p.read_bytes().decode() for p in (log, index)}
    preamble, events = journal(original[log], log)
    newline = "\r\n" if "\r\n" in original[log] else "\n"
    archives = {}
    for path in sorted(root.glob("log-archive-*.md")):
        match = ARCHIVE.fullmatch(path.name)
        if not match:
            raise ValueError(f"{path}: expected log-archive-YYYY-MM.md")
        original[path] = path.read_bytes().decode()
        archives[match[1]] = journal(original[path], path, match[1])

    added = False
    if addition is not None:
        prefix, batch = journal(addition, "new entry")
        if prefix.strip() or len(batch) != 1:
            raise ValueError("submit one dated event beginning with ## [YYYY-MM-DD] type | title")
        event = batch[0]
        month = event.day.isoformat()[:7]
        if all(e.key != event.key for e in events + archives.get(month, ("", []))[1]):
            if not historical and events and event.day < events[0].day:
                raise ValueError("the new event predates the most recent log entry")
            if preamble:
                preamble = preamble.rstrip("\r\n") + newline * 2
            body = event.key.replace("\n", newline) + newline * 2
            events.insert(0, Event(event.day, body, event.line))
            if historical:
                events.sort(key=lambda item: item.day, reverse=True)
            added = True
        elif require_new:
            raise ValueError("This journal event already exists. Give a new proposal a distinct event.")

    by_month = defaultdict(list)
    for event in events[LIMIT:]:
        by_month[event.day.isoformat()[:7]].append(event)
    changes = {}
    recent = {event.key for event in events[:LIMIT]}
    archive_paths = []
    for month in sorted(set(by_month) | set(archives)):
        path = root / f"log-archive-{month}.md"
        archive_paths.append(path)
        original.setdefault(path, None)
        title, archived = archives.get(month, (f"# Wiki log for {month}", []))
        if any(event.key in recent for event in archived):
            raise ValueError(f"{path}: an archived event also appears in the recent log")
        if archived and events and archived[0].day > events[:LIMIT][-1].day:
            raise ValueError(f"{path}: an archived event is newer than the oldest recent event")
        if by_month[month]:
            # An interrupted run may already have published these overflow events.
            existing = {event.key for event in archived}
            combined = [event for event in by_month[month] if event.key not in existing] + archived
            combined.sort(key=lambda event: event.day, reverse=True)
            body = (newline * 2).join(event.body.rstrip("\r\n") for event in combined) + newline
            changes[path] = title.rstrip("\r\n") + newline * 2 + body

    # Publish archives and their navigation before shortening the active log.
    changes[index] = archive_index(original[index], index, archive_paths)
    if added or len(events) > LIMIT:
        changes[log] = preamble + "".join(event.body for event in events[:LIMIT])
    return publish(root, original, changes)


def publish(root, original, changes):
    staged = {}
    try:
        for path, content in changes.items():
            if content == original[path]:
                continue
            if path.is_symlink():
                raise ValueError(f"{path}: cannot replace a symbolic link")
            with NamedTemporaryFile(dir=root, delete=False) as tmp:
                staged[path] = Path(tmp.name)
                tmp.write(content.encode())
            mode_source = path if original[path] is not None else root / "log.md"
            staged[path].chmod(mode_source.stat().st_mode & 0o777)
        for path in original:
            current = path.read_bytes().decode() if path.exists() else None
            if current != original[path]:
                raise ValueError(f"{path}: file changed during rotation, retry")
        for path, tmp in staged.items():
            os.replace(tmp, path)
    finally:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)
    return len(staged)


@contextmanager
def writer_lock(root):
    """Serialize journal writers, including when an OS releases a crashed writer's lock."""
    if os.name == "nt":
        import hashlib
        import msvcrt
        from tempfile import gettempdir

        key = hashlib.sha256(os.fsencode(os.path.normcase(root))).hexdigest()
        with (Path(gettempdir()) / f"wiki-journal-{key}.lock").open("a+b") as guard:
            guard.seek(0)
            msvcrt.locking(guard.fileno(), msvcrt.LK_LOCK, 1)
            yield
    else:
        import fcntl

        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wiki", type=Path, nargs="?", default=Path("wiki"))
    parser.add_argument("--add", metavar="FILE", help="prepend one event from FILE or - for stdin")
    args = parser.parse_args()
    try:
        root = args.wiki.resolve()
        addition = None
        if args.add:
            addition = sys.stdin.read() if args.add == "-" else Path(args.add).read_text(encoding="utf-8")
        with writer_lock(root):
            count = rotation(root, addition)
        print(f"Log rotation updated {count} files.")
    except (ValueError, OSError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

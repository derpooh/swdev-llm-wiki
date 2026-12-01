"""Prepare wiki changes against one immutable target revision."""
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid5

import httpx
from pydantic import BaseModel, field_validator

# Both forms load rules shipped with the adapter, including during a remote wiki scan.
if __package__:
    from .gitlab import relative
    rules = Path(__file__).with_name("rules")
else:
    from gitlab import relative
    rules = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(rules))
from rotate_log import ARCHIVE, journal, rotation
from wiki_lint import lint
from wiki_markdown import links, prose_lines, target_for


class PageEdit(BaseModel, validate_assignment=True):
    path: str
    revision: str
    content: str
    catalog_row: str | None = None

    @field_validator("content")
    @classmethod
    def require_page_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Page deletion is not supported. Supply nonblank Markdown content.")
        return value


def visible_pages(root):
    return sorted(path for path in root.rglob("*.md") if path.is_file()
                  and all(not part.startswith(".") for part in path.relative_to(root).parts))


def page_path(root, name, *, editing=False):
    rel = relative(name)
    if rel.suffix != ".md" or any(part.startswith(".") for part in rel.parts):
        raise ValueError("Choose a visible Markdown page relative to the wiki root")
    if editing and (rel.name.casefold() == "index.md" or name.casefold() in {"log.md", "schema.md"}
                    or ARCHIVE.fullmatch(name.casefold())):
        raise ValueError(f"{name} is maintained separately from topic pages")
    return root / rel


def is_row(line, index, root, page):
    return any(link.entry and target_for(link, index, root) == page for link in links(line))


def catalog_entry(root, page):
    ancestors = page.parents
    if page.name == "index.md" and page.parent != root:
        ancestors = page.parent.parents
    for directory in ancestors:
        index = directory / "index.md"
        if index.is_file():
            break
        if directory == root:
            raise ValueError("Missing root catalog")
    lines = index.read_bytes().decode().splitlines(keepends=True)
    rows = [number - 1 for number, line in prose_lines("".join(lines), index)
            if is_row(line, index, root, page)]
    if len(rows) > 1:
        raise ValueError(f"Resolve duplicate catalog entries for {page.relative_to(root)} first")
    return index, lines, rows[0] if rows else None


def page_info(root, name):
    page = page_path(root, name)
    index, lines, row = catalog_entry(root, page)
    content = page.read_bytes().decode() if page.is_file() else None
    details = {"path": name, "content": content, "catalog": index.relative_to(root).as_posix(),
               "catalog_row": None if row is None else lines[row].rstrip("\r\n")}
    details["revision"] = digest(details)
    return details


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def insert_row(lines, index, page, row, newline):
    """Keep named sections and their existing Markdown tables intact."""
    visible = dict(prose_lines("".join(lines), index))
    section = page.relative_to(index.parent).parts[0].replace("-", " ").casefold()
    first, last = 0, len(lines)
    for number, line in visible.items():
        if line.strip().casefold() == "## " + section:
            first = number
            last = next((n - 1 for n, text in visible.items()
                         if n > number and re.match(r"^#{1,2} ", text)), last)
            break
    if row.lstrip().startswith("|"):
        tables = [n for n, line in visible.items() if first < n <= last
                  and re.fullmatch(r"\s*\|(?:\s*:?-+:?\s*\|)+\s*", line)]
        if len(tables) != 1:
            raise ValueError(f"Use a list entry for {page.name}, or provide a single table in its catalog section")
        end = tables[0]
        while end < last and visible.get(end + 1, "").lstrip().startswith("|"):
            end += 1
        lines.insert(end, row + newline)
    else:
        # Keep a template footer after the new row.
        if last == len(lines) and any(line.startswith("*Last updated:") for line in lines[first:last]):
            last = next((n - 1 for n, line in visible.items()
                         if first < n <= last and line.strip() == "---" and
                         any(text.startswith("*Last updated:") for text in lines[n:n + 2])), last)
        lines.insert(last, newline + row + newline + newline)


def apply_page(root, edit):
    page = page_path(root, edit.path, editing=True)
    index, lines, row = catalog_entry(root, page)
    if edit.catalog_row is not None:
        replacement = edit.catalog_row
        if replacement.splitlines() != [replacement] or not is_row(replacement, index, root, page):
            raise ValueError(f"Supply one catalog row linking to {edit.path} relative to {index.relative_to(root)}")
        newline = "\r\n" if any(line.endswith("\r\n") for line in lines) else "\n"
        if row is None:
            insert_row(lines, index, page, replacement, newline)
        else:
            lines[row] = replacement + newline
        index.write_bytes("".join(lines).encode())
    elif row is None:
        raise ValueError(f"Supply a catalog_row for {edit.path}")
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_bytes(edit.content.encode())


class Wiki:
    def __init__(self, backend):
        self.backend = backend
        self.read_revisions = {}

    def target(self):
        meta = self.backend.project()
        return meta["id"], self.backend.target or meta["default_branch"]

    def inspect(self, operation):
        _, target = self.target()
        head = self.backend.branch(target)["commit"]["id"]
        with TemporaryDirectory() as temp:
            root = self.backend.snapshot(head, Path(temp).resolve())
            return operation(root)

    def read(self, path):
        info = self.inspect(lambda root: page_info(root, path))
        self.read_revisions[path] = info["revision"]
        return info

    def rebuild(self, iid, expected_sha, pages=None, event=None):
        api = self.backend
        old = api.checked_proposal(iid, expected_sha)
        project, target = self.target()
        original_id = UUID(old["source_branch"].split("/")[-1])
        replacement_id = uuid5(original_id, expected_sha)
        replacement_branch = f"wiki-mcp/{replacement_id.hex}"
        if old["state"] == "closed":
            replacement = api.find_mr(project, replacement_branch, target)
            if replacement:
                return api.status(replacement["iid"])
        if old["state"] != "opened" or old["auto_merge_enabled"] or old["merge_when_pipeline_succeeds"]:
            raise ValueError("Rebuild an open proposal after cancelling any queued merge")
        commit = api.api("GET", "repository/commits/" + expected_sha)
        lines = commit["message"].splitlines()
        if pages is None and event is None:
            trailer = next((line for line in reversed(lines) if line.startswith("Wiki-Replay: ")), None)
            if trailer is None:
                raise ValueError("Supply the original pages and event to rebuild this older proposal")
            replay = json.loads(trailer[len("Wiki-Replay: "):])
            event = replay["event"]
            with TemporaryDirectory() as temp:
                root = api.snapshot(expected_sha, Path(temp).resolve())
                pages = [PageEdit(**edit, content=page_path(root, edit["path"], editing=True).read_bytes().decode())
                         for edit in replay["pages"]]
        if not pages or event is None:
            raise ValueError("Supply both the original pages and event")
        marker = self.request_marker(pages, event, target)
        original = api.find_mr(project, old["source_branch"], target)
        if marker not in lines or not original or marker not in original["description"].splitlines():
            raise ValueError("The commit or payload differs from the original proposal")

        # The immutable request records the revisions the author actually read.
        # prepare() checks them again against the latest target before publishing.
        replay_wiki = Wiki(api)
        replay_wiki.read_revisions = {edit.path: edit.revision for edit in pages}
        replacement = replay_wiki.propose(str(replacement_id), pages, event, historical=True)
        if replacement["state"] == "closed":
            raise ValueError("The replacement was closed. The original proposal remains available.")
        latest = api.checked_proposal(iid, expected_sha)
        if latest["state"] == "opened":
            if latest["auto_merge_enabled"] or latest["merge_when_pipeline_succeeds"]:
                raise ValueError(f"Merge queued during rebuild. Inspect replacement !{replacement['iid']}.")
            api.api("PUT", f"merge_requests/{iid}", json={"state_event": "close"})
            observed = api.status(iid)
            if observed["state"] == "closed" and observed["sha"] != expected_sha:
                api.api("PUT", f"merge_requests/{iid}", json={"state_event": "reopen"})
                raise ValueError(f"Original proposal gained edits during rebuild. Inspect replacement !{replacement['iid']}.")
        else:
            observed = latest
        if observed["state"] != "closed":
            raise ValueError(f"Original proposal changed during rebuild. Inspect replacement !{replacement['iid']}.")
        return replacement

    def request_marker(self, pages, event, target):
        return "Wiki-Request: " + digest({"pages": [p.model_dump() for p in pages], "event": event,
                                          "wiki": str(self.backend.directory), "target": target})

    def prepare(self, base, pages, event, *, historical=False):
        with TemporaryDirectory() as temp:
            repository = Path(temp).resolve()
            root = self.backend.snapshot(base, repository)
            before = {p: p.read_bytes() for p in visible_pages(root)}
            for edit in pages:
                if (self.read_revisions.get(edit.path) != edit.revision
                        or page_info(root, edit.path)["revision"] != edit.revision):
                    raise ValueError(f"Read {edit.path} again with wiki_read and reconcile your changes")
            for edit in pages:
                apply_page(root, edit)
            rotation(root, event, historical=historical, require_new=True)
            messages = []
            if lint(root, False, repository=repository, report=messages.append):
                raise ValueError("\n".join(m.replace(str(repository) + "/", "") for m in messages if "[ERROR]" in m))
            actions = []
            for path in visible_pages(root):
                data = path.read_bytes()
                if data != before.get(path):
                    actions.append({"action": "update" if path in before else "create",
                                    "file_path": path.relative_to(repository).as_posix(), "content": data.decode()})
        return actions

    def propose(self, request_id, pages, event, *, auto_merge=False, historical=False):
        branch = f"wiki-mcp/{UUID(request_id).hex}"
        prefix, entries = journal(event, "event")
        if prefix.strip() or len(entries) != 1:
            raise ValueError("Supply one dated journal event")
        unique_paths = {unicodedata.normalize("NFC", p.path).casefold() for p in pages}
        if not pages or len(unique_paths) != len(pages):
            raise ValueError("Supply at least one edit and include each page once")
        title = entries[0].body.splitlines()[0].split("|", 1)[1].strip()
        project, target = self.target()
        marker = self.request_marker(pages, event, target)
        api = self.backend

        def finish(mr):
            state = api.status(mr["iid"])
            if not auto_merge or state["state"] != "opened":
                return state
            if state.get("auto_merge_enabled") or state.get("merge_when_pipeline_succeeds"):
                return state
            if not state.get("sha"):
                return state
            if not (mr.get("description") or "").endswith("\nWiki-Head: " + state["sha"]):
                raise ValueError("Auto-merge needs the original proposal head. Review this MR explicitly.")
            return api.merge(mr["iid"], state["sha"], when_ready=True)

        def existing_mr():
            mr = api.find_mr(project, branch, target)
            if mr is None:
                return None
            if marker not in (mr.get("description") or "").splitlines():
                raise ValueError("This request ID already belongs to a different proposal")
            return finish(mr)

        existing = existing_mr()
        if existing:
            return existing
        saved = api.branch(branch, optional=True)
        if saved is None:
            base = api.branch(target)["commit"]["id"]
            actions = self.prepare(base, pages, event, historical=historical)
            if api.branch(target)["commit"]["id"] != base:
                raise ValueError("The target branch advanced during preparation. Retry this request.")
            # Keep the replay instructions in the original commit. Page bodies already live in its tree.
            replay = {"event": event, "pages": [p.model_dump(exclude={"content"}) for p in pages]}
            message = title + "\n\n" + marker + "\nWiki-Replay: " + json.dumps(replay, ensure_ascii=True)
            try:
                commit = api.api("POST", "repository/commits", json={"branch": branch, "start_sha": base,
                        "commit_message": message, "actions": actions})
            except httpx.HTTPError:
                # Another attempt may already have published this exact commit.
                saved = api.branch(branch, optional=True)
                if saved is None:
                    raise
        if saved and marker not in saved["commit"]["message"].splitlines():
            raise ValueError("The proposal branch has different changes. Use a new request ID.")
        head = saved["commit"]["id"] if saved else commit["id"]
        paths = "\n".join(f"- `{api.directory / p.path}`" for p in pages)
        description = f"{event.strip()}\n\n## Pages\n\n{paths}\n\n{marker}\nWiki-Head: {head}"
        try:
            mr = api.api("POST", "merge_requests", json={"source_branch": branch, "target_branch": target,
                        "title": title, "description": description, "remove_source_branch": True})
        except httpx.HTTPError:
            existing = existing_mr()
            if existing:
                return existing
            raise
        return finish(mr)

"""Exercise the GitLab API contract with a disposable Git repository and real MCP clients."""
import asyncio
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

import httpx
from mcp import Client, StdioServerParameters

from gitlab import GitLab
from proposals import PageEdit, Wiki
from server import doctor, server


TEMPLATE = Path(__file__).resolve().parents[2]
EVENT = "## [2026-08-02] ingest | Worker behavior\n\n[Worker](components/worker.md) records the result.\n"


class GitLabFixture:
    """Model the endpoints used by the adapter. Commits, archives and merges use Git."""
    def __init__(self, repo):
        self.repo = repo
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.hooksPath", str(repo / "no-hooks"))
        self.root = repo / "knowledge"
        shutil.copytree(TEMPLATE / "wiki", self.root)
        (self.root / "index.md").write_text("- [Components](components/index.md)\n")
        (self.root / "components/index.md").write_text("# Components\n\n| Page | Purpose |\n|---|---|\n")
        (self.root / "log.md").write_text("# History\n\n" + "".join(
            f"## [2026-07-31] update | Existing {i}\n\nRecorded findings.\n\n" for i in range(20)))
        self.git("add", ".")
        self.git("commit", "-qm", "Initial wiki")
        self.mrs = {}
        self.actions = []
        self.fail_open_once = False
        self.writable = True
        self.backend = GitLab("https://git.example.invalid", "group/wiki", "test-only", "knowledge",
                              transport=httpx.MockTransport(self.handle))

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo)

    def handle(self, request):
        assert request.headers["PRIVATE-TOKEN"] == "test-only"
        if request.url.path == "/api/v4/personal_access_tokens/self":
            scopes = ["api"] if self.writable else ["read_api"]
            return httpx.Response(200, json={"scopes": scopes})
        prefix = "/api/v4/projects/group/wiki"
        assert request.url.path.startswith(prefix)
        path = request.url.path[len(prefix):].strip("/")
        result = lambda item, code=200: httpx.Response(code, json=item)
        if request.method == "GET":
            if not path:
                return result({"id": 7, "path_with_namespace": "group/wiki", "default_branch": "main",
                               "permissions": {"project_access": {"access_level": 30}}})
            if path.startswith("repository/branches/"):
                branch = path.removeprefix("repository/branches/")
                row = self.git("for-each-ref", "--format=%(objectname)", "refs/heads/" + branch).decode().strip()
                return result({"commit": {"id": row, "message": self.git("log", "-1", "--format=%B", row).decode()}}) if row else result({}, 404)
            if path.startswith("repository/commits/"):
                return result({"message": self.git("log", "-1", "--format=%B", path.split("/")[-1]).decode()})
            if path == "repository/archive.tar.gz":
                return httpx.Response(200, content=self.git("archive", "--format=tar.gz", "--prefix=wiki-snapshot/",
                                                           request.url.params["sha"]))
            if path == "merge_requests":
                return result([mr for mr in self.mrs.values() if mr["source_branch"] == request.url.params["source_branch"]])
            if path.startswith("merge_requests/"):
                return result(self.mrs[int(path.split("/")[1])])
        body = json.loads(request.content)
        if not self.writable:
            return result({}, 403)
        if path == "repository/commits":
            self.git("switch", "-q", "-c", body["branch"], body["start_sha"])
            for change in body["actions"]:
                file = self.repo / change["file_path"]
                assert file.exists() == (change["action"] == "update")
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(change["content"].encode())
            self.git("add", ".")
            self.git("commit", "-qm", body["commit_message"])
            sha = self.git("rev-parse", "HEAD").decode().strip()
            self.actions.append(body["actions"])
            self.git("switch", "-q", "main")
            return result({"id": sha}, 201)
        if path == "merge_requests":
            if self.fail_open_once:
                self.fail_open_once = False
                return result({}, 503)
            iid = len(self.mrs) + 1
            sha = self.git("rev-parse", body["source_branch"]).decode().strip()
            self.mrs[iid] = dict(body, iid=iid, sha=sha, state="opened", source_project_id=7,
                                 target_project_id=7, web_url=f"https://git.example.invalid/mr/{iid}")
            return result(self.mrs[iid], 201)
        if path.endswith("/merge"):
            mr = self.mrs[int(path.split("/")[1])]
            assert body["sha"] == mr["sha"]
            if body.get("auto_merge"):
                mr["merge_when_pipeline_succeeds"] = True
                return result({"state": "merged"})  # Deliberately misleading acknowledgement.
            self.git("merge", "--ff-only", mr["source_branch"])
            mr["state"] = "merged"
            return result({"state": "opened"})
        if request.method == "PUT" and body == {"state_event": "close"}:
            mr = self.mrs[int(path.split("/")[-1])]
            mr["state"] = "closed"
            return result(mr)
        raise AssertionError((request.method, path))


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fixture = GitLabFixture(Path(tmp.name))
        self.wiki = Wiki(self.fixture.backend)
        self.name = "components/worker.md"

    def edit(self):
        read = self.wiki.read(self.name)
        return PageEdit(path=self.name, revision=read["revision"], content="# Worker\n\nRetry policy.\n",
                        catalog_row="| [Worker](worker.md) | Retry policy |")

    def test_atomic_rotation_retry_and_merge_observation(self):
        key, edit = str(uuid4()), self.edit()
        mr = self.wiki.propose(key, [edit], EVENT)
        self.assertEqual(self.wiki.propose(key, [edit], EVENT), mr)
        self.assertEqual(len(self.fixture.actions), 1)
        self.assertEqual({r["file_path"] for r in self.fixture.actions[0]}, {
            "knowledge/components/worker.md", "knowledge/components/index.md", "knowledge/index.md",
            "knowledge/log.md", "knowledge/log-archive-2026-07.md"})
        self.assertFalse((self.fixture.root / self.name).exists())
        with self.assertRaisesRegex(ValueError, "head changed"):
            self.fixture.backend.merge(mr["iid"], "wrong-head")
        queued = self.fixture.backend.merge(mr["iid"], mr["sha"], True)
        self.assertEqual(queued["state"], "opened")
        self.assertTrue(queued["merge_when_pipeline_succeeds"])
        self.assertEqual(self.fixture.backend.merge(mr["iid"], mr["sha"])["state"], "merged")
        self.assertEqual((self.fixture.root / self.name).read_text(), edit.content)
        self.assertEqual(self.wiki.propose(key, [edit], EVENT)["state"], "merged")
        with self.assertRaisesRegex(ValueError, "different proposal"):
            self.wiki.propose(key, [edit], EVENT.replace("result", "change"))

    def test_proposal_can_request_auto_merge(self):
        key, edit = str(uuid4()), self.edit()
        queued = self.wiki.propose(key, [edit], EVENT, auto_merge=True)
        self.assertEqual(queued["state"], "opened")
        self.assertTrue(queued["merge_when_pipeline_succeeds"])
        self.assertEqual(self.wiki.propose(key, [edit], EVENT, auto_merge=True), queued)
        self.assertEqual(len(self.fixture.actions), 1)
        mr = self.fixture.mrs[queued["iid"]]
        mr.update(merge_when_pipeline_succeeds=False, sha="manually-updated")
        with self.assertRaisesRegex(ValueError, "original proposal head"):
            self.wiki.propose(key, [edit], EVENT, auto_merge=True)

    def test_stale_create_update_and_unread_revision(self):
        edit = self.edit()
        other = Wiki(self.fixture.backend)
        with self.assertRaisesRegex(ValueError, "wiki_read"):
            other.propose(str(uuid4()), [edit], EVENT)
        mr = self.wiki.propose(str(uuid4()), [edit], EVENT)
        self.fixture.backend.merge(mr["iid"], mr["sha"])
        with self.assertRaisesRegex(ValueError, "Read components/worker.md again"):
            self.wiki.propose(str(uuid4()), [edit], EVENT)
        edit = self.edit()
        path = self.fixture.root / self.name
        path.write_text("# Independent change\n")
        self.fixture.git("commit", "-qam", "Concurrent update")
        with self.assertRaisesRegex(ValueError, "Read components/worker.md again"):
            self.wiki.propose(str(uuid4()), [edit], EVENT)
        self.assertEqual(len(self.fixture.actions), 1)
        self.assertIn("Independent change", self.wiki.read(self.name)["content"])

    def test_recovery_after_commit_before_mr(self):
        key, edit = str(uuid4()), self.edit()
        self.fixture.fail_open_once = True
        with self.assertRaises(httpx.HTTPStatusError):
            self.wiki.propose(key, [edit], EVENT)
        recovered = Wiki(self.fixture.backend).propose(key, [edit], EVENT)
        self.assertEqual(recovered["state"], "opened")
        self.assertEqual(len(self.fixture.actions), 1)

    def test_rebuild_after_concurrent_merge(self):
        old = self.wiki.propose(str(uuid4()), [self.edit()], EVENT)
        path = "components/queue.md"
        page = PageEdit(path=path, revision=self.wiki.read(path)["revision"], content="# Queue\n",
                        catalog_row="| [Queue](queue.md) | Queue behavior |")
        later = EVENT.replace("08-02", "08-03").replace("Worker behavior", "Queue behavior").replace(
            "[Worker](components/worker.md)", "[Queue](components/queue.md)")
        other = self.wiki.propose(str(uuid4()), [page], later)
        self.fixture.backend.merge(other["iid"], other["sha"])
        restarted = Wiki(self.fixture.backend)
        replacement = restarted.rebuild(old["iid"], old["sha"])
        self.assertEqual(self.fixture.backend.status(old["iid"])["state"], "closed")
        self.assertEqual(restarted.rebuild(old["iid"], old["sha"]), replacement)
        self.fixture.backend.merge(replacement["iid"], replacement["sha"])
        log = (self.fixture.root / "log.md").read_text()
        self.assertLess(log.index("Queue behavior"), log.index("Worker behavior"))
        self.assertEqual(log.count("Worker behavior"), 1)
        index = (self.fixture.root / "components/index.md").read_text()
        for name in ("Queue", "Worker"):
            self.assertEqual(index.count(f"[{name}]"), 1)

    def test_rebuild_preserves_competing_edits(self):
        old = self.wiki.propose(str(uuid4()), [self.edit()], EVENT)
        edit = self.edit()
        edit.content = "# Worker\n\nOther outcome.\n"
        other = self.wiki.propose(str(uuid4()), [edit], EVENT.replace("behavior", "experiment"))
        self.fixture.backend.merge(other["iid"], other["sha"])
        with self.assertRaisesRegex(ValueError, "Read components/worker.md again"):
            self.wiki.rebuild(old["iid"], old["sha"])
        self.assertEqual(self.fixture.backend.status(old["iid"])["state"], "opened")
        self.assertEqual(len(self.fixture.mrs), 2)

    def test_multi_page_edit_uses_fresh_catalog(self):
        edit = self.edit()
        second = self.wiki.read("components/queue.md")
        queue = PageEdit(path=second["path"], revision=second["revision"], content="# Queue\n\nSee [[components/worker]].\n",
                         catalog_row="| [Queue](queue.md) | Message delivery |")
        index = self.fixture.root / "components/index.md"
        index.write_text(index.read_text() + "\nMaintainer notes.\n")
        self.fixture.git("commit", "-qam", "Update catalog introduction")
        mr = self.wiki.propose(str(uuid4()), [edit, queue], EVENT)
        self.fixture.backend.merge(mr["iid"], mr["sha"])
        self.assertIn("Maintainer notes.", index.read_text())
        self.assertIn("[Queue](queue.md)", index.read_text())
        updated = self.edit()
        updated.content += "\nA second check.\n"
        updated.catalog_row = "| [Worker](worker.md) | Retry and replay |"
        mr = self.wiki.propose(str(uuid4()), [updated], EVENT.replace("Worker behavior", "Replay"))
        self.fixture.backend.merge(mr["iid"], mr["sha"])
        self.assertEqual(index.read_text().count("[Worker]"), 1)
        self.assertIn("Retry and replay", index.read_text())

    def test_blank_page_content_is_rejected_before_gitlab(self):
        edit = self.edit()
        mr = self.wiki.propose(str(uuid4()), [edit], EVENT)
        self.fixture.backend.merge(mr["iid"], mr["sha"])
        edit = self.edit().model_dump()
        get_wiki = Mock(return_value=self.wiki)

        async def exercise():
            async with Client(server(get_wiki)) as client:
                for blank in ("", "   ", "\t\r\n\u00a0"):
                    with self.subTest(content=repr(blank)):
                        result = await client.call_tool("wiki_propose", {
                            "request_id": str(uuid4()), "pages": [dict(edit, content=blank)],
                            "event": EVENT.replace("Worker behavior", "Update worker"), "auto_merge": True})
                        self.assertTrue(result.is_error)
                        self.assertIn("Page deletion is not supported", result.content[0].text)
                get_wiki.assert_not_called()

        asyncio.run(exercise())
        self.assertEqual((self.fixture.root / self.name).read_bytes(), edit["content"].encode())
        body = "    indented Markdown  \r\n\r\n"
        update = PageEdit(**dict(edit, content=body))
        with self.assertRaisesRegex(ValueError, "Page deletion is not supported"):
            update.content = " "
        self.wiki.propose(str(uuid4()), [update], EVENT.replace("Worker behavior", "Indentation"))
        self.assertIn({"action": "update", "file_path": f"knowledge/{self.name}", "content": body},
                      self.fixture.actions[-1])

    def test_invalid_changes_and_permissions(self):
        edit = self.edit()
        for path in ("../outside.md", "/abs.md", ".secret.md"):
            with self.assertRaises(ValueError):
                self.wiki.read(path)
        schema = self.wiki.read("schema.md")
        with self.assertRaisesRegex(ValueError, "separately"):
            self.wiki.propose(str(uuid4()), [PageEdit(path="schema.md", revision=schema["revision"],
                              content="replacement\n")], EVENT)
        edit.content = "# Broken\n\n[Missing](missing.md)\n"
        with self.assertRaisesRegex(ValueError, "broken Markdown link"):
            self.wiki.propose(str(uuid4()), [edit], EVENT)
        edit.content = "# Outside\n\n[Outside](../../../outside.md)\n"
        with self.assertRaisesRegex(ValueError, "leaves the repository"):
            self.wiki.propose(str(uuid4()), [edit], EVENT)
        self.fixture.writable = False
        with self.assertRaises(httpx.HTTPStatusError) as denied:
            self.wiki.propose(str(uuid4()), [self.edit()], EVENT)
        self.assertEqual(denied.exception.response.status_code, 403)
        self.assertEqual(self.fixture.actions, [])

    def test_flat_catalog_and_denied_merge(self):
        index = self.fixture.root / "index.md"
        shutil.copyfile(TEMPLATE / "wiki/index.md", index)
        (self.fixture.root / "components/index.md").unlink()
        self.fixture.git("commit", "-qam", "Use a flat catalog")
        edit = self.edit()
        edit.catalog_row = "| [Worker](components/worker.md) | Retry policy |"
        mr = self.wiki.propose(str(uuid4()), [edit], EVENT)
        self.fixture.writable = False
        pending = self.fixture.backend.merge(mr["iid"], mr["sha"])
        self.assertEqual(pending["state"], "opened")
        self.assertIn("403", pending["merge_request_error"])
        self.fixture.writable = True
        self.fixture.backend.merge(mr["iid"], mr["sha"])
        section = index.read_text().split("## Components", 1)[1].split("## Quirks", 1)[0]
        self.assertIn("|---|---|\n" + edit.catalog_row, section)
        edit = self.edit()
        edit.catalog_row = None
        edit.content += "Another finding.\n"
        with self.assertRaisesRegex(ValueError, "journal event already exists"):
            self.wiki.propose(str(uuid4()), [edit], EVENT)

    def test_read_and_write_diagnostics(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            doctor(self.wiki, True)
            self.fixture.writable = False
            doctor(self.wiki)
            with self.assertRaisesRegex(ValueError, "api token scope"):
                doctor(self.wiki, True)
        self.assertIn("Repository and wiki readable", output.getvalue())
        self.assertIn("Write preflight passed", output.getvalue())
        self.assertEqual(self.fixture.actions, [])

    def test_scoped_credential_lookup(self):
        with patch("gitlab.subprocess.run") as fill:
            fill.return_value = subprocess.CompletedProcess([], 0, "username=author\npassword=test-only\n", "")
            client = GitLab("https://git.example.invalid/sub", "group/wiki", "provided")
            fill.assert_not_called()
            self.assertEqual(client.http.headers["PRIVATE-TOKEN"], "provided")
            client = GitLab("https://git.example.invalid/sub", "group/wiki", "")
            self.assertEqual(client.http.headers["PRIVATE-TOKEN"], "test-only")
            self.assertEqual(fill.call_args.kwargs["input"],
                             "protocol=https\nhost=git.example.invalid\npath=sub/group/wiki.git\n\n")
            fill.return_value = subprocess.CompletedProcess([], 1, "", "private diagnostic")
            with self.assertRaisesRegex(ValueError, "Set WIKI_GITLAB_TOKEN"):
                GitLab("https://git.example.invalid", "group/wiki", "")
            calls = fill.call_count
            for project in ("42", "group/wiki\nother=value"):
                with self.assertRaises(ValueError):
                    GitLab("https://git.example.invalid", project, "")
            self.assertEqual(fill.call_count, calls)

    def test_stdio_workflow(self):
        async def exercise():
            params = StdioServerParameters(command=sys.executable,
                     args=["-B", str(Path(__file__).resolve()), "fixture-server"])
            async with Client(params, raise_exceptions=True, read_timeout_seconds=20) as client:
                read = await client.call_tool("wiki_read", {"path": self.name})
                revision = json.loads(read.content[0].text)["revision"]
                edit = {"path": self.name, "revision": revision, "content": "# Worker\n\nRetry evidence.\n",
                        "catalog_row": "- [Worker](worker.md) — Retry evidence"}
                proposed = await client.call_tool("wiki_propose", {"request_id": str(uuid4()),
                                                  "pages": [edit], "event": EVENT})
                mr = json.loads(proposed.content[0].text)
                await client.call_tool("wiki_merge", {"iid": mr["iid"], "expected_sha": mr["sha"]})
                actual = await client.call_tool("wiki_status", {"iid": mr["iid"]})
                self.assertEqual(json.loads(actual.content[0].text)["state"], "merged")
                hits = await client.call_tool("wiki_search", {"query": "Retry evidence"})
                self.assertIn("worker.md", str(hits.content))
        asyncio.run(asyncio.wait_for(exercise(), 30))


if __name__ == "__main__":
    if sys.argv[1:] == ["fixture-server"]:
        with tempfile.TemporaryDirectory() as tmp:
            wiki = Wiki(GitLabFixture(Path(tmp)).backend)
            server(lambda: wiki).run("stdio")
    else:
        unittest.main()

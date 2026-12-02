import concurrent.futures
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WikiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.wiki = self.project / "team notes"
        self.command(ROOT / "scripts/init.sh", "--target", self.project, "--wiki-path",
                     self.wiki.name, "--mode", "template", "--agents", "yes")
        self.index = self.wiki / "index.md"
        self.log = self.wiki / "log.md"
        self.page = self.wiki / "components/queue.md"

    def command(self, *args, status=0, stdin=None):
        result = subprocess.run(args, cwd=self.project, input=stdin, text=True, capture_output=True)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, status, output)
        return output

    def lint(self, *options, status=0):
        return self.command("scripts/lint.sh", self.wiki, *options, status=status)

    def rotate(self, *options, status=0, stdin=None):
        return self.command(sys.executable, "-B", "scripts/rotate_log.py", self.wiki, *options,
                            status=status, stdin=stdin)

    def snapshot(self):
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.wiki.rglob("*.md")}

    def test_installed_thematic_prompt(self):
        prompt = self.wiki / ".lint-request.md"
        self.assertEqual(prompt.read_bytes(), (ROOT / "prompts/lint.md").read_bytes())
        self.assertIn(f"`{self.wiki.name}/.lint-request.md`", (self.wiki / "schema.md").read_text())
        prompt.write_text("Review the local release configuration.\n")
        self.command(ROOT / "scripts/init.sh", "--target", self.project, "--wiki-path",
                     self.wiki.name, "--mode", "minimal", "--agents", "no")
        self.assertEqual(prompt.read_text(), "Review the local release configuration.\n")
        self.lint()

    def test_mailmap_preserves_local_authors(self):
        mapping = self.project / ".mailmap"
        self.assertEqual(mapping.read_bytes(), (ROOT / ".mailmap").read_bytes())
        mapping.write_text("Author <current@example.org> <old@example.org>\n")
        self.command(ROOT / "scripts/init.sh", "--target", self.project, "--wiki-path",
                     self.wiki.name, "--mode", "template", "--agents", "no")
        self.assertEqual(mapping.read_text(), "Author <current@example.org> <old@example.org>\n")

    def test_fresh_install_and_flat_catalog(self):
        self.lint()
        self.assertRegex(self.log.read_text(), r"## \[\d{4}-\d\d-\d\d\] init \| Initial setup")
        for file in (self.project / "AGENTS.md", self.wiki / ".init-request.md", self.wiki / "schema.md"):
            self.assertIn("ENTRY_FILE 'team notes'" if file.name != "schema.md" else "entry.md 'team notes'",
                          file.read_text())
        self.page.write_text("# Queue\n\n[[components/queue#retry|retry policy]]\n")
        self.index.write_text("| [Queue](components/queue.md) | Retry policy |\n")
        self.lint()
        self.page.write_text(self.page.read_text() + "\nA revised policy.\n")
        self.log.write_text("# Log\n\n## [2026-02-01] update | Retry\n[Queue](components/queue.md)\n")
        self.lint()
        self.index.write_text(self.index.read_text() + "- [Queue](./components/queue.md#retry) — Other text\n")
        message = self.lint(status=1)
        self.assertIn("duplicate catalog entry", message)
        self.assertIn("index.md:2", message)
        self.index.write_text("See [Queue](components/queue.md) for context.\n")
        self.assertIn("missing catalog entry", self.lint(status=1))

    def test_personal_vault_ignore_rule(self):
        ignore = self.project / ".gitignore"
        self.assertEqual(ignore.read_bytes(), b".obsidian/\n")
        ignore.write_bytes(b"build/\r\n*.local")
        for _ in range(2):
            self.command(ROOT / "scripts/init.sh", "--target", self.project, "--wiki-path",
                         self.wiki.name, "--mode", "template", "--agents", "no")
        self.assertEqual(ignore.read_bytes(), b"build/\r\n*.local\r\n.obsidian/\r\n")

    def test_section_indexes_and_supporting_links(self):
        self.page.write_text("# Queue\n")
        nested = self.page.parent / "workers"
        nested.mkdir()
        (nested / "index.md").write_text("- [Worker](worker.md)\n")
        (nested / "worker.md").write_text("See [[components/queue]].\n")
        section = self.page.parent / "index.md"
        section.write_text("| [Queue](queue.md) | See [worker](workers/worker.md) |\n- [Workers](workers/index.md)\n")
        self.index.write_text("- [Components](components/index.md)\n")
        self.lint()
        self.index.write_text(self.index.read_text() + "- [Queue](components/queue.md)\n")
        message = self.lint(status=1)
        self.assertIn("belongs in", message)
        self.assertIn("duplicate catalog entry", message)
        self.index.write_text("# Contents\n")
        self.assertIn("missing catalog entry for components/index.md", self.lint(status=1))

    def test_link_targets_examples_and_fences(self):
        self.index.write_text("- [Queue](components/queue.md)\n")
        (self.project / "source.py").touch()
        result = self.project / "test result(1).json"
        result.touch()
        self.page.write_text(
            "[source](../../source.py#L1) and [result](<../../test result(1).json> \"data\")\n"
            "[encoded](../../test%20result(1).json) and [[components/queue#Retry|retry]]\n"
            "`[example](missing)` and [site](https://example.invalid/page)\n"
            "~~~~md\n~~~\n[example](missing) [[missing]]\n~~~~\n"
            "<!-- old examples\n[[missing]] [missing](missing)\n-->\n")
        self.lint()
        result.rename(result.with_suffix(".old"))
        message = self.lint(status=1)
        self.assertIn("queue.md:1: broken Markdown link", message)
        self.assertIn("queue.md:2: broken Markdown link", message)
        self.assertNotIn("queue.md:3:", message)
        self.page.write_text("# Example\n```\n[[missing]]\n")
        self.assertIn("queue.md:2: unclosed code fence", self.lint(status=1))

    def test_wikilink_followed_by_colon_is_not_a_definition(self):
        self.index.write_text("- [Queue](components/queue.md)\n")
        (self.project / "source.py").touch()
        self.page.write_text("# Queue\n\n[[components/queue]]: retries are capped at three attempts.\n"
                             "[[components/queue|Queue]]: the worker owns retries.\n"
                             "[source]: ../../source.py\n")
        self.lint()
        self.page.write_text(self.page.read_text() + "[gone]: missing.md\n")
        message = self.lint(status=1)
        self.assertIn("queue.md:6: broken Markdown link: missing.md", message)
        self.assertNotIn("queue.md:3:", message)
        self.assertNotIn("queue.md:4:", message)

    def test_empty_topic_pages_fail_lint(self):
        self.index.write_text("- [Queue](components/queue.md)\n")
        for body in ("", "\n" * 60, " \t\u00a0\r\n"):
            self.page.write_text(body)
            for options in ((), ("--strict",)):
                with self.subTest(body=body, options=options):
                    output = self.lint(*options, status=1)
                    self.assertIn(f"[ERROR] empty topic page: {self.page.resolve()}", output)

    def test_short_topic_pages_count_non_whitespace_characters(self):
        self.index.write_text("- [Queue](components/queue.md)\n")
        self.page.write_text("é \t\u00a0\n" * 49)
        finding = f"suspiciously small page: {self.page.resolve()} (49 non-whitespace characters)"
        self.assertIn(f"[WARN] {finding}", self.lint())
        self.assertIn(f"[ERROR] {finding}", self.lint("--strict", status=1))

        self.page.write_text("é \t\u00a0\n" * 50)
        output = self.lint("--strict", "--review")
        self.assertNotIn(f"suspiciously small page: {self.page.resolve()}", output)
        self.assertIn(f"[WARN] suspiciously small page: {self.index.resolve()}", output)
        self.assertIn("no incoming link", output)

    def test_custom_review_threshold_and_wikilink_paths(self):
        self.index.write_text("- [Queue](components/queue.md)\n")
        day = date.today() - timedelta(days=30)
        self.page.write_text(f"# Queue\n*Updated: {day} | source: test*\n[[components/queue#Retry|policy]]\n")
        self.assertIn("over 29 days old", self.lint("--stale-days", "29"))
        self.assertNotIn("days old", self.lint("--stale-days", "30"))
        self.assertIn("nonnegative", self.lint("--stale-days", "-1", status=2))
        with self.page.open("a") as page:
            page.write("[[components/../components/queue]] and [Queue](../components/queue.md)\n")
        self.assertIn("queue.md:4: use a wiki-root-relative path", self.lint(status=1))

    def test_rotation_threshold_archives_and_retry(self):
        day = date(2026, 3, 15)
        entries = [f"## [{day - timedelta(days=i)}] ingest | Event {i}\n\nBody {i}.\n" for i in range(21)]
        archive = self.wiki / "log-archive-2026-02.md"
        old = "## [2026-02-01] init | Earlier event\n\nThe original body.\n"
        archive.write_text("# Local archive introduction\n\n" + old)
        self.index.write_text("# Contents\n")
        self.log.write_text("# Local log introduction\n\n" + "\n".join(entries[1:]))
        self.rotate("--add", "-", stdin=entries[0])
        recent = self.log.read_text()
        self.assertTrue(recent.startswith("# Local log introduction\n\n" + entries[0]))
        self.assertEqual(recent.count("## ["), 20)
        self.assertNotIn("Event 20", recent)
        self.assertIn(entries[20], archive.read_text())
        self.assertIn(old, archive.read_text())
        self.assertTrue(archive.read_text().startswith("# Local archive introduction"))
        self.assertEqual(self.index.read_text().count(archive.name), 1)
        snapshot = self.snapshot()
        self.rotate()
        self.rotate("--add", "-", stdin=entries[0])
        self.rotate("--add", "-", stdin=entries[20])
        self.assertEqual(self.snapshot(), snapshot)
        self.assertIn(archive.name, self.command("scripts/search.sh", "Earlier event", self.wiki))
        self.lint()

    def test_bulk_rotation_recovers_after_archive_publication(self):
        active = "".join(f"## [2026-03-01] update | Entry {i}\n\n" for i in range(20))
        feb = "## [2026-02-10] update | February\n\n```md\n## [2026-04-01] init | Example\n```\n"
        jan = "## [2026-01-09] update | January\n\nTwo\nlines.\n"
        self.log.write_text("# Log\n\n" + active + feb + "\n" + jan)
        # Reproduce an interruption between publishing an archive and shortening log.md.
        (self.wiki / "log-archive-2026-02.md").write_text("# February\n\n" + feb)
        self.assertIn("22 recent events", self.lint(status=1))
        self.rotate()
        self.lint()
        self.assertEqual(self.log.read_text(), "# Log\n\n" + active)
        for month, event in (("01", jan), ("02", feb)):
            path = self.wiki / f"log-archive-2026-{month}.md"
            self.assertEqual(path.read_text().count(event), 1)
            self.assertIn(path.name, self.index.read_text())

    def test_line_endings_and_review_warnings(self):
        event = "## [2026-02-01] update | Check\n\nShort summary.\n"
        self.log.write_bytes(("# Log\n\n" + event).replace("\n", "\r\n").encode())
        snapshot = self.snapshot()
        self.rotate("--add", "-", stdin=event)
        self.assertEqual(self.snapshot(), snapshot)
        self.index.write_text("[Queue](components/queue.md)\n")
        self.page.write_text("# Queue\n\n*Updated: 2000-01-01 | source: test*\n")
        review = self.lint("--review")
        self.assertIn("recorded date is over 365 days old", review)
        self.assertIn("no incoming link", review)

    def test_invalid_log_preserves_files(self):
        for bad in ("## [YYYY-MM-DD] init | Example", "## [2026-02-30] init | Example",
                    "## [2026-03-01] init | Newer"):
            self.log.write_text("## [2026-02-01] init | Start\n\n" + bad + "\n")
            snapshot = self.snapshot()
            self.rotate(status=1)
            self.lint(status=1)
            self.assertEqual(self.snapshot(), snapshot)
        self.log.write_text("# Log\n")
        (self.wiki / "log-archive-2026-02.md").write_text("## [2026-01-01] init | Wrong month\n")
        self.assertIn("archive for 2026-01", self.lint(status=1))

    def test_concurrent_writers(self):
        self.log.write_text("# Log\n")
        events = [f"## [2026-02-01] update | Event {i}\n\nBody.\n" for i in range(22)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda event: self.rotate("--add", "-", stdin=event), events))
        self.lint()
        text = self.log.read_text() + (self.wiki / "log-archive-2026-02.md").read_text()
        for event in events:
            self.assertEqual(text.count(event), 1)

    def test_git_merge_driver_rotates_two_parallel_ingests(self):
        self.command("git", "init", "-q", "-b", "main")
        self.command("git", "config", "user.name", "Test")
        self.command("git", "config", "user.email", "test@example.invalid")
        self.command("git", "config", "core.hooksPath", "no-hooks")
        self.command("git", "config", "merge.wiki-pages.driver",
                     "python3 -B scripts/merge_wiki.py %O %A %B %P")
        (self.project / ".gitattributes").write_text(
            '"team notes/**/index.md" merge=wiki-pages\n"team notes/log*.md" merge=wiki-pages\n')
        self.index.write_text("# Catalog\n")
        self.log.write_text("# Log\n\n" + "".join(
            f"## [2026-03-01] update | Earlier {i}\n\nObservation {i}.\n\n" for i in range(20)))
        self.command("git", "add", ".")
        self.command("git", "commit", "-qm", "Base")
        for branch in ("left", "right"):
            self.command("git", "switch", "-qc", branch, "main")
            (self.wiki / f"components/{branch}.md").write_text(f"# {branch}\n")
            self.index.write_text(self.index.read_text() + f"- [{branch}](components/{branch}.md)\n")
            self.rotate("--add", "-", stdin=f"## [2026-03-02] ingest | {branch}\n\nShared line.\n{branch} body.\n")
            self.command("git", "add", ".")
            self.command("git", "commit", "-qm", branch)
        self.command("git", "merge", "--no-commit", "left")
        self.rotate()
        self.lint()
        archive = self.wiki / "log-archive-2026-03.md"
        self.assertEqual(archive.read_text().count("## ["), 2)
        self.assertEqual(self.log.read_text().count("## ["), 20)
        for branch in ("left", "right"):
            self.assertIn(f"| {branch}\n\nShared line.\n{branch} body.", self.log.read_text())
            self.assertEqual(self.index.read_text().count(f"](components/{branch}.md)"), 1)

    def test_merge_driver_requires_review_for_competing_descriptions(self):
        files = [self.project / stage for stage in ("base", "ours", "theirs")]
        for path, text in zip(files, ["# Catalog\n",
                                      "# Catalog\n- [Queue](components/queue.md) — Order\n",
                                      "# Catalog\n- [Queue](components/queue.md) — Retries\n"]):
            path.write_text(text)
        command = [sys.executable, "-B", self.project / "scripts/merge_wiki.py", *files]
        self.assertIn("duplicate catalog", self.command(*command, self.index, status=1))
        heading = "## [2026-03-02] ingest | Queue"
        for path, text in zip(files, ["# Log\n", "# Log\n\n" + heading + "\n\nThree retries.\n",
                                      "# Log\n\n" + heading + "\n\nFive retries.\n"]):
            path.write_text(text)
        self.assertIn("different bodies", self.command(*command, self.log, status=1))


if __name__ == "__main__":
    unittest.main()

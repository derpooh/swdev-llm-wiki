"""Serve the shared wiki over MCP stdio, or run a connection diagnostic."""
import argparse
import asyncio
import sys
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.server import MCPServer

if __package__:
    from .gitlab import GitLab
    from .proposals import PageEdit, Wiki, visible_pages
else:
    from gitlab import GitLab
    from proposals import PageEdit, Wiki, visible_pages


@lru_cache(maxsize=1)
def configured_wiki():
    return Wiki(GitLab.configured())


def server(get_wiki=configured_wiki):
    app = MCPServer("shared-wiki")

    @app.tool()
    def wiki_list(offset: int = 0, limit: int = 100) -> list[str]:
        """List wiki-relative Markdown paths in alphabetical order, including indexes and archives."""
        if offset < 0 or not 1 <= limit <= 200:
            raise ValueError("Use a nonnegative offset and a limit from 1 to 200")
        return get_wiki().inspect(lambda root: [p.relative_to(root).as_posix()
                                  for p in visible_pages(root)][offset:offset + limit])

    @app.tool()
    def wiki_search(query: str, limit: int = 20) -> list[dict]:
        """Find literal text in wiki pages and return paths, line numbers and matching excerpts."""
        if not query.strip() or not 1 <= limit <= 100:
            raise ValueError("Supply a search term and a limit from 1 to 100")

        def search(root):
            hits = []
            for path in visible_pages(root):
                for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    hit = line.casefold().find(query.casefold())
                    if hit >= 0:
                        hits.append({"path": path.relative_to(root).as_posix(), "line": n,
                                     "text": line[max(0, hit - 80):hit + 240]})
                        if len(hits) == limit:
                            return hits
            return hits

        return get_wiki().inspect(search)

    @app.tool()
    def wiki_read(path: str = "index.md") -> dict:
        """Read a page and its catalog row. A new path returns null content and a creation revision."""
        return get_wiki().read(path)

    @app.tool()
    def wiki_propose(request_id: str, pages: list[PageEdit], event: str, auto_merge: bool = False) -> dict:
        """Open a wiki MR after reading each page. Set auto_merge to request publication when project rules allow it."""
        return get_wiki().propose(request_id, pages, event, auto_merge=auto_merge)

    @app.tool()
    def wiki_rebuild(iid: int, expected_sha: str, pages: list[PageEdit] | None = None,
                     event: str | None = None) -> dict:
        """Replace a stale proposal on the current target. Older proposals need their original payload."""
        return get_wiki().rebuild(iid, expected_sha, pages, event)

    @app.tool()
    def wiki_status(iid: int) -> dict:
        """Read the current GitLab merge request state and reviewed head SHA."""
        return get_wiki().backend.status(iid)

    @app.tool()
    def wiki_merge(iid: int, expected_sha: str, when_ready: bool = False) -> dict:
        """Request a merge of the explicitly reviewed wiki proposal head and reread its actual state."""
        return get_wiki().backend.merge(iid, expected_sha, when_ready)

    return app


async def selftest():
    entry = ["-I", "-m", f"{__package__}.server"] if __package__ else [str(Path(__file__).resolve())]
    params = StdioServerParameters(command=sys.executable, args=["-B", *entry, "serve"])
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        response = await client.list_tools()
        names = {tool.name for tool in response.tools}
        expected = {"wiki_read", "wiki_list", "wiki_search", "wiki_propose", "wiki_status", "wiki_merge", "wiki_rebuild"}
        if names != expected:
            raise RuntimeError(f"Unexpected tools: {sorted(names)}")
        await client.send_ping()
    print(f"MCP {version('mcp')} stdio handshake, tools and ping passed.")


def doctor(wiki, check_write=False):
    api = wiki.backend
    project = api.project()
    branch = api.target or project["default_branch"]
    api.branch(branch)
    wiki.read("index.md")
    print(f"Repository and wiki readable. Target: {project['path_with_namespace']} @ {branch}")
    roles = [int(v["access_level"]) for v in (project.get("permissions") or {}).values() if v]
    print("Reported project/group access level:", max(roles) if roles else "unreported")
    if check_write:
        scopes = api.token_scopes()
        if scopes is None or not roles:
            raise ValueError("GitLab did not report the token scopes or project role. Check the token and membership.")
        if "api" not in scopes or max(roles) < 30 or project.get("archived"):
            raise ValueError("Proposals require an active project, api token scope and a role that can push a branch.")
        print("Write preflight passed. A successful proposal confirms the effective branch and MR policies.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "doctor", "selftest"])
    parser.add_argument("--write", action="store_true", help="also check write prerequisites during doctor")
    args = parser.parse_args()
    action = args.command
    if args.write and action != "doctor":
        parser.error("--write belongs to doctor")
    try:
        if action == "serve":
            server().run("stdio")
        elif action == "selftest":
            asyncio.run(asyncio.wait_for(selftest(), timeout=25))
        else:
            doctor(configured_wiki(), args.write)
    except (httpx.HTTPError, OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"Wiki MCP: {exc}")


if __name__ == "__main__":
    main()

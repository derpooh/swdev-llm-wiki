# Connect an MCP Client to a Central Wiki

The optional stdio server lets a contributor search a central wiki and propose changes from a component checkout. Its backend is the GitLab REST v4 API. It opens one merge request (MR) for the edited pages, catalog rows, journal entry and any monthly archives. The ordinary wiki scripts can be installed and used independently.

For an existing central wiki, point the server at its current repository, branch and wiki directory. Install the adapter on the contributor's machine. The server uses the [catalog and journal formats](../WIKI_SCHEMA.md#catalog) introduced with section indexes and monthly archives.

## Install and Configure

For a shared client configuration, copy the template's `.mcp.json` to a participating repository. Install uv, Git and ripgrep on the client. Set `WIKI_GITLAB_PROJECT` and, for a private instance, `WIKI_GITLAB_URL` in the client launch environment or its shared server configuration. Run the configured command with `selftest` in place of `serve` to check installation before connecting.

For a source installation, use a trusted checkout of this template, Python 3.10 or later, and ripgrep. Create a dedicated virtual environment outside the checkout. Run these commands from the template root.

```sh
python3 -m venv "$HOME/.venvs/wiki-mcp"
"$HOME/.venvs/wiki-mcp/bin/python" -m pip install -r optional/wiki-mcp/requirements.txt
"$HOME/.venvs/wiki-mcp/bin/python" -B optional/wiki-mcp/server.py selftest
```

The self-test starts a separate server process, completes the stdio handshake, lists the tools and sends a ping. It runs offline after installation. The requirements select the 2.x SDK starting at 2.3. [Python SDK documentation](https://py.sdk.modelcontextprotocol.io/)

| Server environment variable | Value |
|---|---|
| `WIKI_GITLAB_URL` | HTTPS instance URL, including any installation subpath. Defaults to `https://gitlab.com`. |
| `WIKI_GITLAB_PROJECT` | Required. Numeric project ID or full namespace and repository path. |
| `WIKI_GITLAB_TOKEN` | Optional when Git's HTTPS credential helper provides a personal access token. Takes precedence when set. |
| `WIKI_DIR` | Repository-relative wiki directory. Defaults to `wiki`. Use `.` for a repository whose root is the wiki. |
| `WIKI_BRANCH` | Branch to read and target for proposals. Defaults to the project's default branch. |

Create a personal access token in the GitLab account settings. Choose `read_api` for browsing or `api` to create proposals. A contributor needs permission to push a proposal branch and open an MR. GitLab applies the target branch's usual approval, pipeline and merge rules. Store the token in the client's secret store or pass it through its launch environment. [GitLab personal access tokens](https://docs.gitlab.com/user/profile/personal_access_tokens/)

Configure a stdio server in the MCP client. Substitute absolute paths for the interpreter and script. Supply the token separately through the client's supported secret mechanism. A shell export works for a client that forwards that variable to its server process.

```json
{
  "mcpServers": {
    "shared-wiki": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["-B", "/absolute/path/to/template/optional/wiki-mcp/server.py", "serve"],
      "env": {
        "WIKI_GITLAB_URL": "https://git.example.org",
        "WIKI_GITLAB_PROJECT": "group/shared-wiki"
      }
    }
  }
}
```

With the same settings in the shell, run the following diagnostics from the template root.

```sh
"$HOME/.venvs/wiki-mcp/bin/python" -B optional/wiki-mcp/server.py doctor
"$HOME/.venvs/wiki-mcp/bin/python" -B optional/wiki-mcp/server.py doctor --write
```

`doctor` reads the configured branch and wiki index. `doctor --write` also checks the reported role, token scope and project archive status without creating a branch. A successful proposal verifies the effective write policy. For an upgrade, switch the template checkout to the intended revision, reinstall with `pip install --upgrade -r optional/wiki-mcp/requirements.txt` in the same environment, rerun the self-test and restart the client connection.

### Share a launcher across checkouts

The shared configuration runs `wiki-mcp` through `uvx --from` at a release tag. Each published change to the adapter or bundled wiki rules needs a new package version and matching immutable Git tag. Update the pin in each client configuration to adopt that release. Fork maintainers can point the same configuration at their own tagged Git repository.

Supply a personal access token through `WIKI_GITLAB_TOKEN` or store it as the password in Git's HTTPS credential helper for the wiki repository. The adapter queries the configured host and repository path without prompting. Use a namespace/project path for credential lookup. Numeric project IDs require the environment token. Keep credentials out of shared configuration and logs.

## Try One Correction

1. Call `wiki_read()` for the root index. Use `wiki_list` to browse paths or `wiki_search` to find literal text. Call `wiki_read("components/queue-retries.md")` before editing that page. It returns the content, the owning index, the current row and a revision. Reading a new path returns null content and a revision for creation.
2. Call `wiki_propose` with a fresh UUID in `request_id`, a list of `pages`, and one dated journal `event`. Each edit takes the wiki-relative `path`, the returned `revision`, and the complete Markdown `content` ending with a newline. Include at least one non-whitespace character in each page body. Supply `catalog_row` for a new page or a revised description. Omit it to keep an existing row. For a root catalog, a row can start with `- [Queue retries](components/queue-retries.md)`. In `components/index.md`, use `- [Queue retries](queue-retries.md)`.
3. Give the event a heading such as `## [YYYY-MM-DD] ingest | Queue retry behavior`, using the actual date, followed by a short explanation and a link relative to the journal. The server prepares the edits against the current target, runs the template linter, then publishes the complete change as one commit on a proposal branch. If another author changed a page or its catalog row, reread the named page and reconcile the edit. If a request times out, retry with its original UUID and identical payload. This also recovers a commit whose MR creation was interrupted.
4. Review the diff at the returned `web_url`. Merge in GitLab, or explicitly call `wiki_merge(iid, expected_sha)` with the head SHA you reviewed. `when_ready=true` asks GitLab to enable auto-merge and can merge immediately if checks already pass. The server reads the MR again after the request. Use `wiki_status(iid)` to follow an open or queued request. Confirm `state` is `merged`, then read the page again on the target branch. [GitLab merge request API](https://docs.gitlab.com/api/merge_requests/#merge-a-merge-request)

For a routine correction already verified by its source owner, set `auto_merge=true` in `wiki_propose`. This requests auto-merge for the commit the server prepared. Project approvals and pipeline rules still apply. The response reports the observed state, including an open or queued MR. Retry an interrupted request with the same UUID and payload. If someone edited its branch, review that head explicitly.

If an open MR develops a journal or catalog conflict, call `wiki_rebuild(iid, expected_sha)` with its current head. Cancel any queued merge first. The server replays the original edits against the current target, regenerates the catalog and journal, and closes the old MR after publishing the replacement. It returns the replacement for review. Retrying the same call recovers the same replacement. For a proposal created before replay metadata was available, include its original `pages` and `event`. If someone changed a topic or its catalog row, reread it and reconcile the content before making a new proposal.

## Repository Requirements

A new MR may still be computing its merge status. Read `wiki_status` again before retrying a merge of the same head. A successful request can queue the MR or merge it immediately. Even an HTTP error can arrive after the merge took effect. Use the observed MR state as the outcome. Each proposal has its own UUID-based branch, so a recently deleted branch still visible in a listing does not block the next proposal.

Use a central repository initialized with the template's catalog and journal. The server downloads a commit-pinned repository archive so it can check links to evidence outside the wiki directory. It keeps the latest compressed snapshot in process memory and prepares changes in a temporary directory. Wiki tools expose visible Markdown pages. The snapshot supports regular files and directories, up to 64 MiB compressed, 256 MiB unpacked and 100,000 archive entries. Store large evidence in its source repository and cite the revision. Configure wiki CI to run the linter on the merge result, especially when several proposals change the same catalog or journal.

For an offline integration check, run `python -B optional/wiki-mcp/integration_checks.py -v` with the dedicated interpreter and Git installed. This starts a real MCP client and server, exercises Git commits and merges in a temporary repository, and supplies GitLab REST responses locally.

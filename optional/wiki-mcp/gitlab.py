"""GitLab REST operations for one configured central wiki repository."""
import io
import os
import re
import subprocess
import tarfile
from functools import lru_cache
from pathlib import PurePosixPath
from urllib.parse import quote, urlsplit

import httpx


def segment(value):
    return quote(str(value), safe="")


def relative(value):
    parts = value.split("/")
    if (not value or any(part in ("", ".", "..") for part in parts)
            or "\\" in value or ":" in value or any(ord(c) < 32 for c in value)):
        raise ValueError(f"Expected a repository-relative path: {value!r}")
    return PurePosixPath(value)


def credential_token(url, project):
    if project.isdecimal():
        raise ValueError("Use a namespace/repository path for Git credentials or set WIKI_GITLAB_TOKEN")
    path = "/".join(filter(None, [url.path.strip("/"), project + ".git"]))
    request = f"protocol=https\nhost={url.netloc}\npath={path}\n\n"
    try:
        result = subprocess.run(
            ["git", "-c", "credential.useHttpPath=true", "-c", "credential.interactive=false", "credential", "fill"],
            input=request, text=True, capture_output=True, timeout=10,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "false"})
    except (OSError, subprocess.TimeoutExpired):
        result = None
    if result is not None and result.returncode == 0:
        for line in result.stdout.splitlines():
            key, _, value = line.partition("=")
            if key == "password" and value:
                return value
    raise ValueError("Set WIKI_GITLAB_TOKEN or configure a Git HTTPS credential for the wiki repository")


class GitLab:
    def __init__(self, host, project, token, directory="wiki", target=None, transport=None):
        if any(ord(c) < 32 or ord(c) == 127 for c in host + project):
            raise ValueError("Invalid GitLab host or project")
        url = urlsplit(host)
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError("WIKI_GITLAB_URL must be an HTTPS instance URL without credentials")
        if not project:
            raise ValueError("Set WIKI_GITLAB_PROJECT")
        relative(project)
        if not token:
            token = credential_token(url, project)
        self.instance_api = host.rstrip("/") + "/api/v4"
        self.http = httpx.Client(base_url=f"{self.instance_api}/projects/{segment(project)}/",
                                 headers={"PRIVATE-TOKEN": token}, timeout=45, transport=transport)
        self.directory = relative(directory) if directory != "." else PurePosixPath(".")
        self.target = target

    @classmethod
    def configured(cls):
        return cls(os.environ.get("WIKI_GITLAB_URL", "https://gitlab.com"),
                   os.environ.get("WIKI_GITLAB_PROJECT", ""), os.environ.get("WIKI_GITLAB_TOKEN", ""),
                   os.environ.get("WIKI_DIR", "wiki"), os.environ.get("WIKI_BRANCH"))

    def api(self, method, endpoint="", *, optional=False, **kwargs):
        response = self.http.request(method, endpoint, **kwargs)
        if optional and response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()

    def project(self):
        # An empty relative URL leaves the trailing slash on the project endpoint.
        return self.api("GET", str(self.http.base_url).rstrip("/"))

    def token_scopes(self):
        response = self.http.get(self.instance_api + "/personal_access_tokens/self")
        if response.status_code in (401, 403, 404):
            return None
        response.raise_for_status()
        return set(response.json()["scopes"])

    def branch(self, name, optional=False):
        return self.api("GET", "repository/branches/" + segment(name), optional=optional)

    @lru_cache(maxsize=1)
    def archive(self, sha):
        data = io.BytesIO()
        with self.http.stream("GET", "repository/archive.tar.gz",
                              params={"sha": sha, "include_lfs_blobs": "false"}) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                if data.tell() + len(chunk) > 64 * 1024 * 1024:
                    raise ValueError("Repository archive exceeds 64 MiB compressed")
                data.write(chunk)
        return data.getvalue()

    def snapshot(self, sha, destination):
        """Materialize regular files only. No hooks or code from the target are run."""
        total = 0
        with tarfile.open(fileobj=io.BytesIO(self.archive(sha)), mode="r:gz") as archive:
            for count, member in enumerate(archive, 1):
                parts = relative(member.name.rstrip("/")).parts[1:]
                total += member.size
                if count > 100000 or total > 256 * 1024 * 1024:
                    raise ValueError("Repository archive exceeds the file count or unpacked size limit")
                if not parts or any(part.casefold() == ".git" for part in parts):
                    continue
                path = destination.joinpath(*parts)
                if member.isdir():
                    path.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("xb") as output:
                        output.write(archive.extractfile(member).read())
                else:
                    raise ValueError(f"Unsupported archive entry: {'/'.join(parts)}")
        root = destination / self.directory
        if not (root / "index.md").is_file() or not (root / "log.md").is_file():
            raise ValueError("The configured wiki directory needs index.md and log.md")
        return root

    def find_mr(self, project_id, branch, target):
        rows = self.api("GET", "merge_requests", params={"state": "all", "scope": "all",
                        "source_branch": branch, "target_branch": target})
        return next((row for row in rows if row["source_project_id"] == project_id), None)

    def status(self, iid):
        if iid < 1:
            raise ValueError("Expected a positive merge request number")
        mr = self.api("GET", f"merge_requests/{iid}")
        return {key: mr.get(key) for key in ("iid", "web_url", "state", "sha", "merged_at",
                "detailed_merge_status", "auto_merge_enabled", "merge_when_pipeline_succeeds",
                "source_branch", "target_branch", "source_project_id", "target_project_id")}

    def checked_proposal(self, iid, expected_sha):
        mr = self.status(iid)
        target = self.target or self.project()["default_branch"]
        if (mr["source_project_id"] != mr["target_project_id"] or mr["target_branch"] != target
                or not re.fullmatch(r"wiki-mcp/[0-9a-f]{32}", mr["source_branch"] or "")):
            raise ValueError("Select a wiki proposal in the configured target project and branch")
        if mr["sha"] != expected_sha:
            raise ValueError("Proposal head changed. Review the current merge request and SHA.")
        return mr

    def merge(self, iid, expected_sha, when_ready=False):
        mr = self.checked_proposal(iid, expected_sha)
        if mr["state"] != "opened":
            return mr
        options = {"sha": expected_sha}
        if when_ready:
            options["auto_merge"] = True
        try:
            self.api("PUT", f"merge_requests/{iid}/merge", json=options)
        except httpx.HTTPError as exc:
            actual = self.status(iid)
            if actual["state"] != "merged":
                actual["merge_request_error"] = str(exc)
            return actual
        return self.status(iid)

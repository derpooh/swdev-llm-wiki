# Adapting to Projects

## Choose Where the Wiki Lives

Pick a question from a recent release or investigation. Which repositories held the evidence? Who needed the answer? Where could that person report a mistake?

| Where to keep the answer | When it fits | How a correction reaches readers |
|---|---|---|
| In the code repository | One component owns the behavior, and its readers can open that repository. | Update the page alongside the implementation and regression test in the same pull request. The component maintainer reviews them together. |
| In a shared wiki repository | The conclusion depends on several components, or the people acting on it have access to different source repositories. | Link to one shared page from each participating repository. A reader proposes an edit or reports it to the page maintainer. The relevant component owners verify their part of the correction. |

Both placements can serve the same product. A worker's retry test belongs beside the worker code. The rollout order for that worker and its message producer belongs where the release operator can find it. A large local catalog can use section indexes while keeping the existing review workflow.

To try a shared wiki with an existing collection, start with one recurring question. Give its conclusion one maintained home and link to it from the former page so existing references still lead readers there. Keep component-specific evidence with its owner. See the [central wiki setup and worked example](central-wiki-mode.md).

## Upgrade an Existing Wiki

`scripts/init.sh` skips installed scripts and schemas and regenerates the startup request. Apply these changes directly from an updated copy of the template.

1. Check `rg --version` and `python3 --version` (3.8 or later). Copy `lint.sh`, `search.sh`, `wiki_lint.py`, `wiki_markdown.py` and `rotate_log.py` together into your project's `scripts/` directory. Merge any local script customizations.
2. Merge **Catalog**, **Journal**, **Cross-References**, **Definition of Done**, and **Operations** from `WIKI_SCHEMA.md` into your local schema. Update your agent guide and merge `prompts/ongoing-ingest.md` into any locally saved ingest prompt. Keep your local paths and ticket prefix.
3. Give each topic one linked row and consolidate competing descriptions. Keep the existing flat index, or move a section's rows to its own `index.md`, fix their relative links, and put one link to the section in the parent index. Preserve event details in the log.
4. In `log.md`, check that event headings use real dates and run newest first. Replace any legacy `[YYYY-MM-DD]` sample with the actual date, or remove the unused sample. Keep historical entry bodies. Run the commands below from the project root, substituting your wiki directory. Review the diff and commit the indexes, active log, archives and scripts together.

```sh
python3 -B scripts/rotate_log.py wiki
./scripts/lint.sh wiki
```

### Add thematic review to an existing installation

Copy the template's `prompts/lint.md` to `.lint-request.md` inside your wiki directory. Merge any local edits if the destination already exists. Copy **Operations → Lint → Thematic review** from `WIKI_SCHEMA.md` into your local `schema.md` and adapt the wiki path. Commit the prompt and schema together.

To try it, ask the agent to follow the installed prompt for one changed behavior and name the revision to check.

## Wiki Path

Default wiki path is `wiki/`. If the target project already uses that path, choose a different path with:

```sh
./scripts/init.sh --wiki-path ai-wiki
```

Then keep `AGENTS.md`, scripts, and schema references consistent.

## Ticket Prefix

Default issue page pattern uses `[PROJ-NNN]`. For a real tracker, pass:

```sh
./scripts/init.sh --ticket-prefix APP-123
```

## Optional Categories

Add domain-specific directories only when they match the project:

- `hardware/` for embedded/hardware repos
- `operations/` for infra-heavy repos
- `security/` for security-sensitive docs
- `data/` for analytics/ML/data contracts

## Existing AGENTS.md

The init script does not overwrite an existing `AGENTS.md` silently. It writes an `AGENTS.md.swdev-llm-wiki.patch.md` snippet for manual merge.

## Vendor-Specific Files

`CLAUDE.md`, `.cursorrules`, and other vendor-specific files can reference the wiki, but they are wrappers. The canonical workflow stays in markdown schema and repo-local wiki files.

## What to Commit

Commit:

- the root and section indexes
- the recent log and its monthly archives
- wiki pages
- `wiki/schema.md`
- the installed shell scripts and their Python helpers
- `AGENTS.md` or merged snippet

Do not commit generated search indexes, scratch files, local caches, or one-off raw dumps.

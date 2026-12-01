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

1. Check `rg --version` and `python3 --version` (3.8 or later). Copy `lint.sh`, `search.sh`, `wiki_lint.py`, `wiki_markdown.py`, `rotate_log.py` and `merge_wiki.py` together into your project's `scripts/` directory. Merge any local script customizations.
2. Merge the introduction to **Page Formats** and the **Catalog**, **Journal**, **Cross-References**, **Definition of Done**, and **Operations** sections from `WIKI_SCHEMA.md` into your local schema. Update your agent guide and merge `prompts/ongoing-ingest.md` into any locally saved ingest prompt. Keep your local paths and ticket prefix.
3. Give each topic one linked row and consolidate competing descriptions. Keep the existing flat index, or move a section's rows to its own `index.md`, fix their relative links, and put one link to the section in the parent index. Preserve event details in the log.
4. In `log.md`, check that event headings use real dates and run newest first. Replace any legacy `[YYYY-MM-DD]` sample with the actual date, or remove the unused sample. Keep historical entry bodies. Run the commands below from the project root, substituting your wiki directory. Review the diff and commit the indexes, active log, archives and scripts together.

```sh
python3 -B scripts/rotate_log.py wiki
./scripts/lint.sh wiki
```

### Add thematic review to an existing installation

Copy the template's `prompts/lint.md` to `.lint-request.md` inside your wiki directory. Merge any local edits if the destination already exists. Copy **Operations → Lint → Thematic review** from `WIKI_SCHEMA.md` into your local `schema.md` and adapt the wiki path. Commit the prompt and schema together.

To try it, ask the agent to follow the installed prompt for one changed behavior and name the revision to check. If several pages answer the same question, the prompt also helps identify where to maintain the current answer.

### Resolve concurrent journal edits

Two branches can add an event at the same place in `log.md`. Keep each heading with its body and links when resolving the conflict. A `merge=union` rule can pair a heading with the other event's body or retain two catalog rows for the same page. Use the normal Git merge, reconcile the catalog description, then run `python3 -B scripts/rotate_log.py wiki` and `./scripts/lint.sh wiki` on the combined tree. Check that both events still describe the right change.

For frequent parallel ingests, copy `scripts/merge_wiki.py` alongside the lint and rotation helpers. Each clone can enable the wiki merge driver with the following command from the project root.

```sh
git config --local merge.wiki-pages.driver 'python3 -B scripts/merge_wiki.py %O %A %B %P'
```

Add these rules to the repository's `.gitattributes`, substituting the actual wiki path. Git uses its standard text merge in clones without the driver.

```gitattributes
wiki/**/index.md merge=wiki-pages
wiki/log.md merge=wiki-pages
wiki/log-archive-*.md merge=wiki-pages
```

The driver combines independent catalog rows and keeps journal headings with their bodies. Competing descriptions and edits to existing events require review. Use `git merge --no-commit <branch>`, resolve outstanding conflicts, run rotation and lint, and stage the resulting catalog, journal and monthly archives before committing. A merge can temporarily put more than 20 events in the active log.

## Wiki Path

Default wiki path is `wiki/`. If the target project already uses that path, choose a different path with:

```sh
./scripts/init.sh --wiki-path ai-wiki
```

Then keep `AGENTS.md`, scripts, and schema references consistent.

### Edit the wiki in Obsidian

Open the wiki directory itself as the vault. In **Settings → Files and links**, enable **Use Wikilinks** and set **New link format** to **Absolute path in vault**. A link such as `[[components/queue#Retries|retry policy]]` then resolves from any topic page. Keep catalog rows in the schema's Markdown link format. Initialization adds `.obsidian/` to the destination's ignore rules. Existing wikis can add the rule manually or rerun initialization. Keep personal workspace and editor settings local.

For a central wiki managed through MCP, use a local vault as a read-only view. Submit changes with `wiki_propose` so the server can check revisions and publish the page, catalog and journal together.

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

### From audit to prototype to plan

Suppose a new CSV import must preserve account codes with leading zeros. Keep the audit, prototype result and plan in existing pages, or add `research/`, `benchmarks/` and `plans/` as those collections grow.

1. **Audit.** The research note traces the existing importer from its CSV reader through the preview. The reader already handles quoted fields. Can the whole importer also preserve account codes exactly as entered?
2. **Prototype.** Import two rows with codes `0042` and `42`. The reader returns two distinct strings, but the preview shows `42` for both after numeric conversion. Record the tested revision, the two input rows and the output at each step. This check covers the preview. Saving the rows still needs a test.
3. **Plan.** Link the implementation plan to both the audit and the prototype result. Reuse the CSV reader, carry the code column through as text, and make saving and reopening both distinct codes a release check.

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

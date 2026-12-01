# Adapting to Projects

## Upgrade an Existing Wiki

`scripts/init.sh` skips installed scripts and schemas and regenerates the startup request. Apply these changes directly from an updated copy of the template.

1. Copy `scripts/lint.sh` and `scripts/search.sh` over their installed copies, or merge the changes if you customized them. Run `rg --version` to confirm ripgrep is on your path.
2. Merge the **Ingest** section of `WIKI_SCHEMA.md` into your wiki's `schema.md`, keeping your local paths and ticket prefix. If you keep a separate ingest prompt, merge `prompts/ongoing-ingest.md` into that copy too.
3. From the project root, run `./scripts/lint.sh wiki` and `./scripts/search.sh 'Recording a verification result' wiki`. Use your wiki directory in both commands. The search should find the updated schema.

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

- `wiki/index.md`
- `wiki/log.md`
- wiki pages
- `wiki/schema.md`
- `scripts/lint.sh`
- `scripts/search.sh`
- `AGENTS.md` or merged snippet

Do not commit generated search indexes, scratch files, local caches, or one-off raw dumps.

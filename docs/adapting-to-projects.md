# Adapting to Projects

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

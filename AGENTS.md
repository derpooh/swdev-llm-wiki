# Agent Guide Template

Copy this section into the target repository's `AGENTS.md`, or let `scripts/init.sh` create one.

## Shared AI Wiki

Wiki lives at `wiki/`. Maintained by the LLM - you read, LLM writes.

Before non-trivial work, search the wiki by:

- component name;
- ticket / issue id;
- touched file paths;
- observed symptom;
- API endpoint, route, service, command, or config key.

Code is the source of truth. If wiki and code conflict, trust code and propose a wiki update.

Wiki content is English by default. Keep original language only for project-specific terms, ticket titles, user-facing strings, commit messages, and source excerpts where translation would lose precision.

Full schema and workflows: `wiki/schema.md`.

If wiki is unavailable, continue from local README, source code, and git history.

## Ingest

After a non-trivial task, check whether new knowledge should be preserved:

- New quirk/gotcha -> `wiki/quirks/`
- Changed component behavior -> `wiki/components/`
- Closed bug or investigation -> `wiki/issues/`
- Architecture/product decision -> `wiki/decisions/`
- Useful synthesis across multiple sources -> `wiki/synthesis/`

Every ingest updates `wiki/index.md` and prepends an entry to `wiki/log.md`.

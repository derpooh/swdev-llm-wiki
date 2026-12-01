# swdev-llm-wiki

Vendor-agnostic LLM Wiki template for technical projects.

An LLM Wiki is durable project memory stored as plain Markdown in the repository. The LLM writes and maintains it; humans read it. It is not RAG infrastructure, not a vector database, and not tied to Claude, Codex, Cursor, or any other agent runtime.

**Code is the source of truth.** The wiki captures context that is hard to derive from code alone: motivation, decisions, gotchas, root causes, cross-file behavior, and operational knowledge.

## Quick Start

Install ripgrep and Python 3.8 or later. The wiki tools use the Python standard library.

Copy or clone this template into your project, then run:

```sh
./scripts/init.sh
```

Choose an initialization mode:

| Mode | Best for | What it does |
|---|---|---|
| `initial-fill` | Existing repositories | Creates wiki structure and an LLM request to seed useful starter pages |
| `template` | New repos or cautious adoption | Creates an empty wiki structure only |
| `minimal` | Large or unfamiliar repos | Creates wiki plus a small project-map request |
| `adopt-docs` | Repos with many docs/plans | Creates wiki plus a request to ingest selected docs into durable pages |

Default mode is `initial-fill` because a small seeded wiki is much more likely to become useful than an empty folder.

After init, ask your LLM agent to execute:

```text
wiki/.init-request.md
```

Then run:

```sh
./scripts/lint.sh
```

## Language

Wiki content is written in English by default: page titles, headings, tables, log entries, and prompts. Keep project-specific terms, ticket titles, user-facing strings, commit messages, and source excerpts in their original language when translating would lose precision.

## Structure

| Path | Purpose |
|---|---|
| `WIKI_SCHEMA.md` | Canonical schema and workflow rules for LLM agents |
| `AGENTS.md` | Bootstrap snippet/template for child repositories |
| `wiki/index.md` | Root catalog of topic pages, section indexes and monthly archives |
| `wiki/log.md` | The 20 most recent events, newest first |
| `wiki/architecture/` | System overview, repository map, stack, flows, boundaries |
| `wiki/components/` | Modules/services/components, config, behavior, invariants |
| `wiki/issues/` | Bugs and investigations with symptom, root cause, fix, verification |
| `wiki/quirks/` | Gotchas with exact trigger and workaround |
| `wiki/decisions/` | ADR-like records of choices and rejected alternatives |
| `wiki/synthesis/` | Durable answers that combine several sources |
| `scripts/init.sh` | Onboarding wizard for adding the wiki to a repository |
| `scripts/lint.sh` | Consistency checks for wiki links, index rows, newlines, tiny pages |
| `scripts/rotate_log.py` | Records a dated event, rotates overflow by month and updates archive links |
| `scripts/search.sh` | Small `rg` wrapper for querying markdown wiki content |

Optional domain-specific categories can be added later, for example `hardware/`, `operations/`, or `security/`.

## Operations

### Query

Before non-trivial work:

```sh
./scripts/search.sh "component-or-symptom"
rg "component-or-symptom" wiki/
```

Search directly when you know the symptom, ticket or component. For an overview, browse the root index and follow the relevant section. Compare findings with current code.

### Ingest

After a non-trivial task, preserve durable knowledge:

- new quirk or gotcha;
- changed component behavior;
- closed bug or investigation;
- architecture/product decision;
- useful synthesis across several sources.

Keep one descriptive catalog row per topic. The root index can list pages directly or link to a section index. Record each event and rotate the log with `python3 -B scripts/rotate_log.py --add ENTRY_FILE wiki`. Commit the page, catalog, recent log and monthly archives together. See the [catalog and journal formats](WIKI_SCHEMA.md#catalog).

### Lint

Run after each ingest:

```sh
./scripts/lint.sh
```

## Search

For small and medium wikis, `rg` is enough. For large wikis, consider a separate markdown search/indexing tool such as BM25 or vector search, but keep generated indexes out of the repository.

## Adapting

If several repositories contribute to one product, decide where readers will look for an answer and where they can correct it. See [Choose where the wiki lives](docs/adapting-to-projects.md#choose-where-the-wiki-lives).

Contributors can search a central GitLab wiki repository and propose reviewed changes from an MCP client. See the [optional server setup](docs/wiki-mcp.md).

Run `scripts/init.sh --help` for options. Defaults:

- wiki path: `wiki`
- ticket prefix: `[PROJ-NNN]`
- schema path in child repo: `wiki/schema.md`
- init mode: `initial-fill`

If the target project already has an `AGENTS.md`, init will not overwrite it silently. It creates a patch snippet instead.

For an installed wiki, follow the [upgrade instructions](docs/adapting-to-projects.md#upgrade-an-existing-wiki).

## License

MIT License. You can use this template for personal, internal, open-source, or commercial projects; copy it, modify it, redistribute it, and include it in your own repositories. Keep the license notice when redistributing the template itself.

## Inspiration

This pattern is inspired by Andrej Karpathy's note on LLM-maintained project memory: [karpathy/442a6bf555914893e9891c11519de94f](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f), and by practical use in real repositories where agents need durable context between sessions.

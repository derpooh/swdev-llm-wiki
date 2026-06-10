# Initialization Modes

`swdev-llm-wiki` supports four init modes so developers can choose how much content to create on day one.

| Mode | Best for | Creates project content | Risk |
|---|---|---|---|
| `initial-fill` | Existing repo | Yes, 5-14 concise pages | Medium: LLM inference |
| `template` | New repo / cautious adoption | No | Low |
| `minimal` | Large or unfamiliar repo | Small map only | Low-medium |
| `adopt-docs` | Existing docs/plans | Yes, from selected docs | Medium |

## initial-fill

Recommended for most existing repositories. The LLM reads root docs, build/test config, entrypoints, and obvious core boundaries, then seeds a compact but useful wiki.

Expected output:

- `architecture/project-overview.md`
- `architecture/tech-stack.md`
- `architecture/repository-map.md`
- 1-3 core component pages
- real quirks only if found
- `decisions/llm-wiki-adoption.md`

Mature projects may produce 8-14 concise pages if there are several obvious core flows.

## template

Creates only the wiki structure, schema, index, log, scripts, and optional agent guide. Use for new repos or when inferred content is not wanted.

## minimal

Creates a request for a small project map only. Use for large monorepos or unfamiliar codebases where a full initial fill would be too risky.

## adopt-docs

Creates a request to ingest selected existing docs/plans into durable wiki pages. The goal is synthesis, not duplication.

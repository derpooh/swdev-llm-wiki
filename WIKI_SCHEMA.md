# WIKI_SCHEMA.md

Canonical rules for maintaining an LLM Wiki in a technical repository. The wiki is vendor-agnostic: any LLM agent can read it, update it, and leave durable context for the next session.

Humans read the wiki. The LLM writes and maintains it.

## Language

Wiki content is written in English by default: page titles, headings, tables, log entries, and prompts that generate wiki pages.

Project-specific terms, ticket titles, user-facing strings, commit messages, and source excerpts may keep their original language when translation would lose meaning.

## Main Rule

**Code wins.** If wiki and code disagree, trust code. Update the wiki or note that it is stale.

Wiki captures what is hard to derive from code:

- why a decision was made;
- non-obvious behavior;
- debugging history and root causes;
- cross-file or cross-platform constraints;
- gotchas that repeatedly cost time.

## Directory Structure

```text
wiki/
  index.md          - root catalog for topic pages, section indexes and log archives
  log.md            - the 20 most recent events, newest first
  schema.md         - repository-local copy of this schema
  architecture/     - system/product architecture, flows, stack, boundaries
  issues/           - bugs/investigations: symptom, root cause, fix, verification
  components/       - components/modules: behavior, config, invariants
  quirks/           - gotchas and traps with exact conditions
  decisions/        - ADR-like technical or product decisions
  synthesis/        - durable answers to non-trivial questions
```

## Initialization Modes

- `initial-fill` - recommended for existing repositories. Creates structure and asks the LLM to seed useful starter pages.
- `template` - creates an empty wiki structure only.
- `minimal` - creates only a small project-map request for large or unfamiliar repos.
- `adopt-docs` - asks the LLM to ingest selected existing docs/plans into durable wiki pages.

## Definition of Done

Before finishing a non-trivial task, check:

```text
- [ ] New quirk/gotcha -> wiki/quirks/
- [ ] Component behavior changed -> wiki/components/
- [ ] Bug/investigation completed -> wiki/issues/
- [ ] Architecture or product decision made -> wiki/decisions/
- [ ] Useful multi-source answer produced -> wiki/synthesis/
- [ ] Otherwise explicitly decide that no wiki update is needed
- [ ] If ingest happened: check the page has one row in its owning catalog
- [ ] If ingest happened: add a log event and rotate older entries
- [ ] Run ./scripts/lint.sh
```

## When Not to Ingest

Do not create wiki pages for:

- obvious facts already clear from one file;
- temporary debugging notes with no durable value;
- full copies of README/docs;
- speculative claims not verified against code or source docs;
- vendor-specific memories that do not belong in the repo.

## Page Formats

Use the headings below as starting points. You may rename, add, combine or omit sections to fit the question a page answers. Keep the date and source easy to find. For a verified claim, also identify the revision, the conditions tested and the limits of the result.

### architecture/*.md

```markdown
# [Title]

## Purpose
What this part of the system is for.

## Overview
The important shape of the system.

## Components / Dependencies
What depends on what.

## Key Decisions
Links to pages in `decisions/`.

---
*Updated: YYYY-MM-DD | source: [description]*
```

### components/*.md

```markdown
# [Component]

## Purpose
What it does.

## Ownership
Main files/directories.

## Behavior
Non-obvious runtime behavior.

## Configuration
Important parameters and environment variables.

## Verification
How to check it safely.

## See Also
Related wiki pages.

---
*Updated: YYYY-MM-DD | source: [description]*
```

### decisions/*.md

```markdown
# Decision: [short title]

## Context
Why the question came up.

## Options
What was considered.

## Decision
What was chosen and why.

## Consequences
What this changes or constrains.

## See Also
Related wiki pages.

---
*Date: YYYY-MM-DD | source: [description]*
```

### issues/*.md

```markdown
# [PROJ-NNN] - [short title]

**Status:** Open / In progress / Closed
**Components:** files, modules, services

## Symptom
What was observed.

## Root Cause
Why it happened.

## Fix
What changed.

## Verification
How it was checked.

## See Also
Related wiki pages.

---
*Date: YYYY-MM-DD | source: [description]*
```

If there is no ticket, use a descriptive filename such as `payment-return-routing.md`.

### quirks/*.md

```markdown
# Quirk: [area]

## Condition
Exact trigger or situation.

## Why It Is Non-Obvious
Why code or docs do not make it immediately clear.

## Rule / Workaround
What to do.

## Verification
How to check.

---
*Updated: YYYY-MM-DD | source: [description]*
```

### synthesis/*.md

Free-form durable answers are allowed. Always include date and sources/context at the bottom.

## Cross-References

Keep essential content readable as plain Markdown in a repository browser. Use ordinary links and images for embeds, and headings or blockquotes for callouts. Write conclusions and lists directly on the page so readers can understand them without Dataview queries, editor tags or frontmatter properties.

- Wikilinks resolve from the wiki root. For example, `[[components/queue#Retries|retry behavior]]` points to `components/queue.md`.
- Relative Markdown links resolve from the file containing them and can point to pages, source code or result files. Catalog rows use inline Markdown links.
- File names are kebab-case and descriptive.

## Catalog

Give each topic page one entry. Use the `index.md` in its directory or the nearest ancestor that has one. Start the first table cell, list item, or standalone row with a relative Markdown link to the page. Follow it with a sentence describing the question the page answers. Edit that row when its purpose changes. Other pages and log entries can cite it as often as needed. Links later in a description can cite supporting files.

Start with the root index. When a section becomes hard to browse, move its rows into a section index and link to that index once from its parent catalog. Other sections can stay in the root. For example, the root row can start with `[Components](components/index.md)` and a row in that section can start with `[Queue](queue.md)`. Update relative paths when moving rows. Each section index must be reachable from the root.

## Journal

Write a heading in the form `## [YYYY-MM-DD] type | Title`. The standard event types are `ingest`, `query`, `lint`, `init` and `update`. Use a real date, add a short summary and a page link, and keep new entries to one to three lines when possible. The active log holds the 20 most recent events, newest first. Older events keep their headings and bodies in `log-archive-YYYY-MM.md`, grouped by event month. The root index links to each archive.

Save the event in a temporary Markdown file. From the project root, run the following commands.

```sh
python3 -B scripts/rotate_log.py --add /path/to/entry.md wiki
./scripts/lint.sh wiki
```

Use `--add -` to read the event from standard input. Submitting the same heading and body again is safe. If you already prepended events by hand, run `python3 -B scripts/rotate_log.py wiki`. Rotation preserves the log introduction and the order of events on the same day. Review and commit the page, catalog, active log and changed archives together. After a merge, resolve conflicting descriptions and rerun lint.

## Operations

### Initial Fill

Use when adding the wiki to an existing project.

Read root docs, agent docs, package/build/test config, entrypoints, routing/API/deploy files, and active plans if present.

Create a compact starter set:

- `architecture/project-overview.md`
- `architecture/tech-stack.md`
- `architecture/repository-map.md`
- 1-3 pages in `components/` for core boundaries
- real `quirks/` pages only if actual gotchas are found
- `decisions/llm-wiki-adoption.md`

For mature projects with several obvious core flows, 8-14 concise pages is acceptable.

### Ingest

Use after a closed bug, non-trivial feature, debug session, build/deploy issue, architecture decision, or surprising behavior.

Flow:

1. Read source context: code, issue, plan, commit, investigation notes, or conversation.
2. Choose a page type for durable findings. If nothing warrants an update, stop and briefly explain why.
3. Create or update pages.
4. Check the page has one current row in its owning index and add relevant cross-references.
5. Add the event with the journal command above, then run `./scripts/lint.sh`.

#### Recording a verification result

When a check helps settle a decision, record the revision, environment, and conditions that affected the result. Describe what was tried and what the affected user or system observed. Cite the evidence and say which conclusion it supports and what remains untested. If later work changes the behavior, add a dated link from the original report to the current description.

Ask **“Where will someone need this result when making the next decision?”** If the decision is likely to recur, link to the finding from the plan, component page, or test guide used at that point. For a rejected option, include the reason and the conditions that would justify another trial.

- **Accepted option.** In a staging check on version 2.4, the server stored an upload and the client lost the response. The client retried with the same request key. The recipient still saw one file. The retry test guide links to this check so future changes verify the recipient's file count.
- **Rejected option.** A prototype used the filename to detect duplicate uploads. When two different files had the same name, the recipient saw only the first one. The upload plan records the collision. Revisit the option if each distinct upload gets a unique name that stays the same across retries.

### Query

Use before work or when answering a non-trivial question.

Flow:

1. Search directly for a known component, ticket, path or symptom with `./scripts/search.sh "query"`.
2. For an overview, browse `wiki/index.md` and follow the relevant section.
3. Read relevant pages and compare against current code.
4. If the synthesis is durable and not obvious, save it in `wiki/synthesis/`.
5. Give saved results one catalog entry and record a dated query event using the journal command.

### Lint

Run after ingest and periodically:

```sh
./scripts/lint.sh
```

Lint checks catalog coverage and ownership, local link targets, closed code fences, trailing newlines, log order and archive membership. Code examples inside fences and inline code spans are skipped during link checks. A catalog over 30 KB triggers a warning. Use `./scripts/lint.sh --review` to flag topic pages with a recorded date over a year old or no incoming links from other topic pages. Use `./scripts/lint.sh --stale-days 90` to review with a different age threshold. Write wikilinks from the wiki root without dot segments. Relative Markdown links to evidence may use `../`. Review warnings are advisory.

A topic page must contain at least one non-whitespace character. Lint counts characters in the Markdown source, including headings and punctuation. Pages with 1–49 non-whitespace characters produce a warning. Run `./scripts/lint.sh --strict` to make this warning an error for topic pages.

#### Thematic review

Use `prompts/lint.md` when a component change affects guidance on several pages, two pages disagree about the same behavior, or a recurring symptom calls an earlier conclusion into question. In an initialized repository, ask the agent to follow `wiki/.lint-request.md` and name the topic and revision to check. The agent compares claims with primary sources. A warning from `scripts/lint.sh --review` can help select a topic.

For example, after a retry default changes, check the component page and the recovery guide against the configuration for the new release. If an incident report accurately describes the old default, keep that finding and add a dated link to the current guidance.

## Images

If an image, screenshot, diagram, or design artifact is important, process it during ingest with a vision-capable model and store the textual interpretation in the relevant wiki page. Do not make wiki correctness depend on binary files.

## Adapting to Your Project

- Keep the wiki path as `wiki/` unless the project already has a stronger convention.
- If renamed, update `AGENTS.md`, scripts, and every path in this schema.
- Replace `[PROJ-NNN]` with the project's real ticket prefix.
- Add optional categories only when they match the domain, for example `hardware/` for embedded projects or `operations/` for infrastructure-heavy repos.

You are adding an LLM-maintained wiki to this repository.

Write wiki content in English by default. Keep original language only for project-specific terms, ticket titles, user-facing strings, commit messages, or source excerpts where translation would lose precision.

Read:
- README and root docs
- agent docs such as AGENTS.md, CLAUDE.md, .cursorrules if present
- package/build/test config
- app entrypoints
- routing/API/deploy files if present
- active plans/research docs if present

Create an initial wiki fill:
- architecture/project-overview.md
- architecture/tech-stack.md
- architecture/repository-map.md
- 1-3 components pages for core boundaries
- quirks/ only for real non-obvious rules
- decisions/llm-wiki-adoption.md

If the repository has several obvious core flows, 8-14 concise pages is acceptable.
Each page must cite source context and should be useful for future work, not just summarize filenames.

Give each topic one row in its nearest index. Record the dated event with python3 -B scripts/rotate_log.py --add ENTRY_FILE wiki.
Run scripts/lint.sh.

Do not copy whole docs into the wiki. Preserve only durable context, boundaries, decisions, and gotchas.
Code is the source of truth.

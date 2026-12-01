You are adding a minimal LLM-maintained wiki map to this repository.

Write wiki content in English by default.

Read only enough to create:
- architecture/project-overview.md
- architecture/tech-stack.md
- architecture/repository-map.md
- decisions/llm-wiki-adoption.md

Focus on repository ownership, stack, build/test commands, entrypoints, and where future agents should read first.

Give each topic one row in its nearest index. Record the dated event with python3 -B scripts/rotate_log.py --add ENTRY_FILE wiki.
Run scripts/lint.sh.

Do not deeply analyze every component yet. Leave deeper component pages for future ingest.
Code is the source of truth.

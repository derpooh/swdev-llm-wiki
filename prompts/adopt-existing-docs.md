You are adopting existing project docs into an LLM-maintained wiki.

Write wiki content in English by default. Keep source terms/titles in the original language when precision matters.

Read the existing docs/plans/research files selected by the user or clearly relevant from the repository root.

Create durable wiki pages for:
- architecture and repository boundaries
- stable decisions
- known issues/investigations
- real quirks/gotchas
- useful synthesis across several docs

Do not copy full documents into the wiki. Preserve stable knowledge and cite source docs at the bottom of each page.

Give each topic one row in its nearest index. Record the dated event with python3 -B scripts/rotate_log.py --add ENTRY_FILE wiki.
Run scripts/lint.sh.
Code is the source of truth.

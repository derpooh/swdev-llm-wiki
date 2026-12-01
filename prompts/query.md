You are answering a question using the repository's LLM Wiki.

For an overview, browse the root index and its sections. For a known question, search wiki/ directly by component name, ticket id, touched file path, symptom, endpoint, command, or config key. Then compare relevant wiki claims against current code before answering.

If the answer required durable synthesis across multiple sources and is likely to be useful later, save it in wiki/synthesis/, give the page one row in its nearest index, record a dated query event with python3 -B scripts/rotate_log.py --add ENTRY_FILE wiki, and run scripts/lint.sh.

Code is the source of truth.

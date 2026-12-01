# Thematic wiki review

Review one question about a component, workflow or symptom. Follow the local wiki schema and write page edits in English by default.

1. State the question and the revision or release it concerns. Search the configured wiki by component name, old and new terminology, symptom, file path or configuration key. Follow links to the related instructions, decisions and investigation reports.
2. Check each relevant claim against the code, configuration, tests or recorded observations for the revision and conditions it describes. Cite the file, commit or test result that supports your conclusion. If evidence is missing or conflicting, identify the open question and what would resolve it.
3. Correct current guidance where the evidence supports a change. Preserve a historical report's original observation, date and conditions. If later work superseded its conclusion, add a dated link from the report to the page describing current behavior.
4. If you edited pages, check their catalog rows, record one dated `lint` event linking to the corrections using the schema's journal procedure, and run `scripts/lint.sh` with the configured wiki directory.

Look for pages that answer the same question under different names. Compare their revisions and conditions first. If the guidance is duplicated, choose one current page for it and link there from the other pages. Preserve distinct observations and historical evidence.

Report which claims you confirmed, which you corrected and which remain open, with page and source references. When the evidence confirms the existing guidance, the review ends with this summary.

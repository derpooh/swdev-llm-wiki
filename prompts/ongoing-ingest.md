You are maintaining an existing LLM Wiki.

Write wiki content in English by default.

For the current task, decide whether durable knowledge should be preserved:

- new quirk/gotcha
- changed component behavior
- closed bug or investigation
- architecture/product decision
- useful multi-source synthesis

If no, explicitly state that no wiki update is needed and why.

If yes, create or update the relevant wiki page. When a decision rests on a check, record the revision, environment, relevant conditions, action taken, and outcome observed by the affected user or system. Cite the evidence and say what remains untested. For a rejected option, give the reason and what would justify trying it again.

Where will someone need this result when making the next decision? If the choice is likely to recur, link to the finding from the plan, component page, or test guide used there. If earlier findings have been superseded, add a dated link from the historical report to the current behavior.

Keep one descriptive row per topic in its nearest index. Record the dated event with python3 -B scripts/rotate_log.py --add ENTRY_FILE wiki. Run scripts/lint.sh and include any changed monthly archives in the same commit.

Code is the source of truth.

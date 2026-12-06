# Agent guidance

This repository is shared memory for open-ended research, not a rigid workflow engine.

When continuing a topic:

1. Read `research/<topic>/PROGRESS.md` and the newest parts of `DISCUSSION.md` before acting. For experimental work, also read `experiments/INDEX.md` and the relevant `RQ-*.md` file.
2. Name the current assumption or path dependency most likely to trap the project.
3. Choose the next action that would most change our mind, not merely the easiest continuation.
4. If acting as lead, update `PROGRESS.md` so the next session can resume without chat history.
5. If acting as a challenger, append a dated, signed section to `DISCUSSION.md`; do not overwrite the current progress unless explicitly asked.
6. If acting as an experimenter, keep the design, run-level data and artifact links in the relevant `experiments/RQ-*.md`, append each run, and update `experiments/INDEX.md`.
7. If working on literature or positioning, read and update `RELATED_WORK.md`. Keep roughly three useful research categories, and record evidence, reusable ideas, limitations relative to our goal, links and the last verification date.
8. If working on framing, read and update `INTRO.md` as a causal chain: motivation with evidence -> a clear non-trivial goal -> the challenges that must be solved to reach it.

Do not mix detailed experimental methods or raw run data into `PROGRESS.md`; only summarize implications that change the current view. Keep literature details in `RELATED_WORK.md` and narrative logic in `INTRO.md`, linking rather than duplicating content. Keep the files human-readable. Tables and categories may be adapted to the topic. Links, short commands, artifacts and uncertainty are welcome; state machines and ceremonial review are not required.

Never treat multi-agent consensus as evidence. External publication, submission, secrets, sensitive data, destructive actions or material compute spend still require the user.

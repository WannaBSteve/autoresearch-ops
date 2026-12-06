---
name: autoresearch-ops
description: Continue an open-ended research topic through shared progress, discussion and per-RQ experiment tables, including inviting other models to challenge assumptions and add alternative views. Use for multi-session or multi-agent research; skip for one-off factual questions.
---

# Autoresearch Ops

Use the repository as durable memory and keep participation flexible.

## Resume

Read `research/<topic>/PROGRESS.md` and the newest entries in `DISCUSSION.md`. For experimental work, also read `experiments/INDEX.md` and the relevant `RQ-*.md`. Before continuing, state which assumption or path dependency is most likely to be wrong and what observation would change the direction.

## Choose a mode

- **Lead:** synthesize useful contributions, do the next informative piece of work, and update `PROGRESS.md` with the current best view, uncertainty and next actions.
- **Challenger:** do not inherit the current plan by default. Look for counterevidence, alternative explanations, hidden assumptions and cheaper tests. Append a dated, signed contribution to `DISCUSSION.md` without rewriting progress.
- **Explorer:** follow a promising tangent when it could materially change the topic. Record it in discussion; the lead may adopt or park it later.
- **Experimenter:** maintain one `experiments/RQ-*.md` per research question. Keep its design current, append each run to the table, link artifacts, and update `experiments/INDEX.md`. Keep detailed methods and raw results out of `PROGRESS.md`.

Roles are temporary and may change between sessions. Multiple agents may comment freely; avoid simultaneous edits to the same file by using separate branches or by returning text for the lead to integrate.

## Keep it useful

Prefer links, concrete observations, runnable experiments and explicit uncertainty. Adapt experiment-table columns when the topic needs it; the template is a convenience, not a schema. Do not create ledgers, state machines or review ceremony unless the topic genuinely needs them. If a new result changes the current view, summarize its implication and link the RQ file from `PROGRESS.md`; if it does not, leave it in the experiment record and avoid repeating the previous session.

External publication, submission, sensitive data, secrets, destructive actions and material compute spend remain human decisions.

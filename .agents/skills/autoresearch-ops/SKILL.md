---
name: autoresearch-ops
description: Continue an open-ended research topic through shared PROGRESS.md and DISCUSSION.md files, including inviting other models to challenge assumptions and add alternative views. Use for multi-session or multi-agent research; skip for one-off factual questions.
---

# Autoresearch Ops

Use the repository as durable memory and keep participation flexible.

## Resume

Read `research/<topic>/PROGRESS.md` and the newest entries in `DISCUSSION.md`. Before continuing, state which assumption or path dependency is most likely to be wrong and what observation would change the direction.

## Choose a mode

- **Lead:** synthesize useful contributions, do the next informative piece of work, and update `PROGRESS.md` with the current best view, uncertainty and next actions.
- **Challenger:** do not inherit the current plan by default. Look for counterevidence, alternative explanations, hidden assumptions and cheaper tests. Append a dated, signed contribution to `DISCUSSION.md` without rewriting progress.
- **Explorer:** follow a promising tangent when it could materially change the topic. Record it in discussion; the lead may adopt or park it later.

Roles are temporary and may change between sessions. Multiple agents may comment freely; avoid simultaneous edits to the same file by using separate branches or by returning text for the lead to integrate.

## Keep it useful

Prefer links, concrete observations, runnable experiments and explicit uncertainty. Do not create ledgers, state machines or review ceremony unless the topic genuinely needs them. If a new result changes the current view, update `PROGRESS.md`; if it does not, avoid repeating the previous session.

External publication, submission, sensitive data, secrets, destructive actions and material compute spend remain human decisions.

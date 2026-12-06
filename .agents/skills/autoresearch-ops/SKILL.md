---
name: autoresearch-ops
description: Continue an open-ended research topic through shared progress, discussion, related work, introduction framing and per-RQ experiment tables. Use for multi-session or multi-agent research, including independent challenges and reusable literature synthesis; skip for one-off factual questions.
---

# Autoresearch Ops

Use the repository as durable memory and keep participation flexible.

## Resume

Read `research/<topic>/PROGRESS.md` and the newest entries in `DISCUSSION.md`. Also read the file relevant to the task: `RELATED_WORK.md` for literature and positioning, `INTRO.md` for framing, or `experiments/INDEX.md` plus the relevant `RQ-*.md` for experiments. Before continuing, state which assumption or path dependency is most likely to be wrong and what observation would change the direction.

## Choose a mode

- **Lead:** synthesize useful contributions, do the next informative piece of work, and update `PROGRESS.md` with the current best view, uncertainty and next actions.
- **Challenger:** do not inherit the current plan by default. Look for counterevidence, alternative explanations, hidden assumptions and cheaper tests. Append a dated, signed contribution to `DISCUSSION.md` without rewriting progress.
- **Explorer:** follow a promising tangent when it could materially change the topic. Record it in discussion; the lead may adopt or park it later.
- **Experimenter:** maintain one `experiments/RQ-*.md` per research question. Keep its design current, append each run to the table, link artifacts, and update `experiments/INDEX.md`. Keep detailed methods and raw results out of `PROGRESS.md`.
- **Literature scout:** maintain `RELATED_WORK.md`, normally around three useful research categories. For each work, capture its evidence, reusable insight, limitation relative to our goal, link and verification date; update existing entries instead of duplicating them.
- **Framing writer:** maintain `INTRO.md` as motivation with evidence -> a clear non-trivial goal -> challenges that must be solved. Do not substitute implementation tasks or unsupported claims for challenges.

Roles are temporary and may change between sessions. Multiple agents may comment freely; avoid simultaneous edits to the same file by using separate branches or by returning text for the lead to integrate.

## Keep it useful

Prefer links, concrete observations, runnable experiments and explicit uncertainty. Keep literature details in `RELATED_WORK.md`, narrative logic in `INTRO.md`, and run-level data in RQ files; link rather than duplicate. Treat templates, tables and the three-category default as conveniences, not schemas. Do not create ledgers, state machines or review ceremony unless the topic genuinely needs them. If a new result changes the current view, summarize its implication in `PROGRESS.md` and link the source record; otherwise leave it in its specialized file.

External publication, submission, sensitive data, secrets, destructive actions and material compute spend remain human decisions.

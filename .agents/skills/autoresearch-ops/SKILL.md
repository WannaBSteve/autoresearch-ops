---
name: autoresearch-ops
description: Run or continue an auditable academic autoresearch cycle with Git-backed evidence, isolated implementation, independent review, and reproducibility gates. Use for research questions that require literature, experiments, code, or multiple agents; skip for a quick factual lookup.
---

# Autoresearch Ops

Treat the repository as durable research memory and chat as an ephemeral coordination channel.

## Start or resume

1. Inspect `research/<slug>/STATE.json`, `BRIEF.md`, the three ledgers, open PR/Issue context, and the latest review receipt.
2. If no topic exists, initialize one with `./scripts/researchctl init`. Freeze a falsifiable question, non-goals, budgets, and observable completion criteria before implementation.
3. Select the smallest next action that can change the topic state. Do not create a multi-agent crew for a sequential task.

## Delegate

Delegate only bounded, independently verifiable work.

- Evidence scouts are read-only and return source URLs, locators, summaries, uncertainty, and proposed claim links.
- Implementers use separate Git branches/worktrees and own a bounded hypothesis or experiment.
- Reviewers read the diff, evidence ledger, experiment receipts, and artifacts. They report findings or write the review receipt; they do not silently repair the author branch.
- Reproducers use a clean worktree/container and rerun the recorded command.

Never let two agents edit the same mutable artifact concurrently. The lead owns `STATE.json`, selects evidence for the ledger, integrates branches, and decides whether to advance a phase.

## Record and gate

Use append-only ledger records for evidence, claims, and experiments. Run `./scripts/researchctl validate --slug <slug>` before handoff and before a readiness claim.

A topic may become `ready` only when:

- supported/refuted claims point to recorded evidence;
- completed experiments record command, seed, metrics, and existing artifacts;
- an independent reviewer passes source traceability, reproducibility, statistical validity, and scope discipline;
- the immutable review receipt records the author SHA and complete reviewed-path manifest, and no covered content changed afterwards;
- any external publication, submission, sensitive data, destructive step, or material compute spend remains behind a human approval gate.

For role packets, ledger examples, phase transitions, and the PR review protocol, read [references/protocol.md](references/protocol.md).

# Agent operating contract

This repository uses one lead agent and evidence-producing specialist agents. Read `.agents/skills/autoresearch-ops/SKILL.md` before starting or continuing a research cycle.

## Non-negotiable invariants

1. The lead agent is the only writer to `research/<slug>/STATE.json` and the only agent that merges branches.
2. Parallel agents must receive bounded, independently verifiable tasks. They must not concurrently edit the same mutable artifact.
3. Scout output is an evidence packet, not a conclusion to merge blindly. The lead verifies and records selected evidence.
4. Implementers work in an isolated Git branch/worktree. Never run two experiment writers in the same checkout.
5. A reviewer must be independent of the implementation author. Reviewers report findings or write `review.json`; they do not silently fix the author branch. A passing receipt records the immutable author SHA and every reviewed path, then lands with the `review -> ready` state transition as a direct child commit that changes only those two receipt files.
6. A reproducer runs the documented command in a clean worktree/container and checks the claimed artifacts and metrics.
7. A claim marked `supported` or `refuted` must cite ledger evidence. A completed experiment must record command, seed, metrics, and existing artifact paths.
8. External publication, paper submission, secrets use, destructive actions, or material compute spend requires a human gate.

## Durable memory

Chat history is not the system of record. Keep scope and decisions in `BRIEF.md`, machine-checkable state in `STATE.json`, evidence/claims/experiments in append-only JSONL ledgers, and independent review in `review.json`.

Run `./scripts/researchctl validate --slug <slug>` before every handoff and before declaring a cycle ready.

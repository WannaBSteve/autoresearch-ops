# Autoresearch protocol

## State machine

`scoping -> evidence -> experiment -> review -> ready -> closed`

Rollback one or more phases when evidence, code, or assumptions change. Never skip forward by more than one phase. `ready` means the repository contract passed; it does not authorize publication or submission.

## Role packets

### Evidence scout

Input: one narrow subquestion, source preferences, date cutoff, and a result limit.

Return:

```json
{
  "subquestion": "...",
  "evidence": [
    {
      "id": "E1",
      "title": "...",
      "source_url": "https://...",
      "source_type": "paper|dataset|documentation|repository|issue|post|web",
      "retrieved_at": "2026-12-06T00:00:00Z",
      "summary": "What the source establishes, without overstating it.",
      "locator": "section/page/issue comment",
      "added_by": "scout-id"
    }
  ],
  "conflicts": [],
  "unknowns": []
}
```

The lead verifies the URLs and decides which records to append.

### Implementer

Input: hypothesis, acceptance metric, baseline command, budget, permitted files, and branch/worktree.

Return: commit SHA, changed files, exact command, seed, metrics, artifact paths, failed attempts, and residual risks. Do not merge.

### Reviewer

Input: author commit/PR, brief, ledgers, experiment receipt, and artifacts.

Review four dimensions: source traceability, reproducibility, statistical validity, and scope discipline. Findings must name the affected claim/file/experiment, the evidence, impact, and a testable remediation. Do not fix the author branch.

When passing, run:

```bash
./scripts/researchctl review \
  --slug <slug> \
  --reviewer <independent-id> \
  --reviewed-commit <author-commit> \
  --reviewed-path <shared-source-path-if-any> \
  --verdict pass \
  --checks source_traceability,reproducibility,statistical_validity,scope_discipline
```

Commit `research/<slug>/review.json` and the `review -> ready` phase transition together as the direct child of the reviewed author commit. That receipt commit must change exactly `review.json` and `STATE.json`; the receipt is immutable afterwards. The validator freezes the topic directory by default and any additional `--reviewed-path` values. It rejects tracked or untracked changes inside that manifest while allowing unrelated topics and documentation to evolve.

### Reproducer

Use a clean worktree/container at the reviewed commit. Run the recorded command with the recorded seed, verify artifact hashes/paths and metric tolerances, and return environment details plus discrepancies. A successful run is evidence for the reviewer, not permission to merge.

## Ledger records

Claim:

```json
{"id":"C1","statement":"...","status":"proposed|supported|refuted|uncertain","evidence_ids":["E1"],"owner":"lead-agent"}
```

Experiment:

```json
{"id":"X1","hypothesis":"...","owner":"implementer-agent","status":"completed","command":"python ... --seed 7","seed":7,"metrics":{"primary":0.91},"artifacts":["artifacts/x1.json"]}
```

## GitHub discussion pattern

- One Issue per bounded research cycle.
- One implementation PR per hypothesis or workflow change.
- Use Issue comments for questions and decisions; copy durable decisions into `BRIEF.md` or the ledgers.
- Request review from an agent/human who did not author the implementation.
- Require `research-gate` before merge and protect `main` when repository permissions allow it.

## Stop and escalate

Stop for human direction when the research question materially changes, a result requires external publication/submission, sensitive data or credentials are needed, compute spend would exceed the recorded budget, or evidence remains irreconcilably conflicting.

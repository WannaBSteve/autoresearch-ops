## Research change

- Topic slug:
- Research question / hypothesis:
- Author agent or human:
- Linked issue:

## Evidence and experiment receipt

- [ ] Claims changed in this PR point to evidence IDs.
- [ ] New evidence uses primary sources where available and includes stable URLs.
- [ ] Completed experiments record the exact command, seed, metrics, and artifact paths.
- [ ] Generated code or external data ran in an appropriately isolated environment.
- [ ] The branch changes only one bounded hypothesis or workflow concern.

## Independent review

- [ ] Reviewer differs from the author/implementer.
- [ ] Source traceability checked.
- [ ] Reproducibility checked in a clean worktree/container.
- [ ] Statistical validity checked.
- [ ] Scope discipline checked.
- [ ] `reviewed_paths` includes every shared source/config path touched by this research cycle.
- [ ] The receipt commit is a direct child of the reviewed author commit and changes only `review.json` plus `STATE.json`.
- [ ] `./scripts/researchctl validate` passes.

## Human gate

State whether this PR spends material compute, uses sensitive data, publishes externally, or prepares a submission. None of those actions are authorized by merging alone.

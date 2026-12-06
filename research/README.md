# Research topics

Create a topic with:

```bash
cp -R templates/topic research/my-topic
```

Keep `PROGRESS.md` as the current shared understanding. Append outside perspectives to `DISCUSSION.md`. Maintain reusable literature synthesis in `RELATED_WORK.md`, using about three research categories, and keep the introduction's motivation/evidence -> goal -> challenges logic in `INTRO.md`.

Keep experiments separate:

```bash
cp templates/RQ.md research/my-topic/experiments/RQ-001.md
```

Use one `experiments/RQ-*.md` per research question and add it to `experiments/INDEX.md`. Append each run to its table so later sessions can enter data immediately. Only the decision-relevant implication belongs in `PROGRESS.md`; design details, parameters, raw results and artifact links stay in the RQ file. Adapt the table when the topic needs different fields.

Link between these files instead of duplicating content: literature evidence stays in `RELATED_WORK.md`, narrative logic stays in `INTRO.md`, and experiment data stays in RQ files.

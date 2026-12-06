# Research topics

Create a topic with:

```bash
cp -R templates/topic research/my-topic
```

Keep `PROGRESS.md` as the current shared understanding. Append outside perspectives to `DISCUSSION.md`.

Keep experiments separate:

```bash
cp templates/RQ.md research/my-topic/experiments/RQ-001.md
```

Use one `experiments/RQ-*.md` per research question and add it to `experiments/INDEX.md`. Append each run to its table so later sessions can enter data immediately. Only the decision-relevant implication belongs in `PROGRESS.md`; design details, parameters, raw results and artifact links stay in the RQ file. Adapt the table when the topic needs different fields.

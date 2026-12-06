# Contributing

Open one bounded Issue and one focused Pull Request. Use the research-cycle template for scientific work and include exact validation commands.

Before submitting:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
./scripts/researchctl validate
```

Research changes must preserve the role separation in `AGENTS.md`. Reviewers should report findings rather than silently editing the author branch. Do not commit credentials, private datasets, generated bulk artifacts, or outputs that cannot be reproduced from the recorded command.

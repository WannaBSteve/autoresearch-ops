# Session prompts

Replace `<topic>` with the folder name under `research/`.

## Main / lead session

```text
Read AGENTS.md, research/<topic>/PROGRESS.md and DISCUSSION.md. Continue as the lead agent. First identify the assumption or path dependency most likely to trap us and what would change our mind. Read RELATED_WORK.md, INTRO.md or the relevant RQ file when the task touches positioning, framing or experiments. Synthesize useful outside views, update PROGRESS.md with conclusions rather than specialized detail, complete the next most informative step, then commit and push the result.
```

## Claude / Gemini / independent challenger

```text
Read AGENTS.md, research/<topic>/PROGRESS.md and DISCUSSION.md. Act as an independent challenger, not a continuation agent. Try to falsify the current view; look for counterevidence, alternative explanations, missing variables and cheaper tests. Append a dated section signed with your model name to DISCUSSION.md. Do not rewrite PROGRESS.md unless explicitly asked. Commit to a branch/PR if you can; otherwise return the exact Markdown to append.
```

## Free exploration

```text
Read AGENTS.md and research/<topic>/. Explore any direction that could materially change the project, even if it departs from the current plan. Make the idea concrete with evidence, a test or a decision criterion, then append it to DISCUSSION.md. Avoid repeating points already recorded.
```

## RQ experiment session

```text
Read AGENTS.md, research/<topic>/PROGRESS.md, experiments/INDEX.md and experiments/RQ-xxx.md. Work as the experimenter for this RQ. Check that the design and decision rule are explicit, run the next most informative test, append one row per run to the Runs table, link artifacts and update INDEX.md. Keep methods, parameters and raw results out of PROGRESS.md. If the result changes the overall view, add only a concise implication and RQ link there. Commit and push.
```

## Related-work maintenance

```text
Read AGENTS.md, research/<topic>/PROGRESS.md and RELATED_WORK.md. Work as the literature scout for the current goal. Verify sources, then place each useful work into one of the three existing research categories when possible. Record its core idea, strongest evidence, reusable insight, limitation relative to our goal, link and last-checked date. Update an existing row instead of adding a duplicate. If the evidence changes our positioning, update the cross-category synthesis and leave a concise implication for the lead. Commit and push.
```

## Introduction framing

```text
Read AGENTS.md, research/<topic>/PROGRESS.md, RELATED_WORK.md and INTRO.md. Update the introduction logic as a causal chain: motivation with direct evidence -> the goal this evidence calls for -> why that goal is non-trivial -> the distinct challenges that must be solved. Every important motivation claim needs a source; every challenge must explain why it is hard and necessary rather than merely naming an implementation task. Keep experimental details in RQ files. Commit and push.
```

## Periodic synthesis

```text
Read the full PROGRESS.md and all new DISCUSSION.md entries for research/<topic>. Decide which contributions to accept, reject or park and explain why. Rewrite PROGRESS.md into a concise current state, keeping uncertainty and the strongest competing explanation visible. If positioning or the core causal story changed, update RELATED_WORK.md or INTRO.md without copying their detail into PROGRESS.md. Commit and push.
```

"""Bounded, read-only research evidence extracted from existing Nirvana artifacts."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shlex
import subprocess


REMOTE_RESEARCH = r'''
import json, pathlib, re, sys
repo = pathlib.Path(sys.argv[1]).resolve()
run = (repo / sys.argv[2]).resolve()
prefix = sys.argv[3]
if not run.is_relative_to(repo) or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", prefix):
    raise SystemExit("invalid path")
def read(path):
    try: return json.loads(path.read_text()) if path.is_file() else {}
    except (OSError, ValueError): return {}
def cut(value, limit=2400):
    value = str(value or "")
    return value if len(value) <= limit else value[:limit] + "\n… [preview clipped; original on research host]"
frontiers = run / (prefix + "_frontiers")
data_dir = run / (prefix + "_data")
fs = read(frontiers / "summary.json")
ds = read(data_dir / "summary.json")
stage_file = run / (prefix + ".stage")
stage = stage_file.read_text().strip() if stage_file.is_file() else "unknown"
train_log = run / (prefix + ".train.log")
train_text = train_log.read_text(errors="replace")[-200000:] if train_log.is_file() else ""
errors = re.findall(r"(?:train_alfworld_frontierlift.py: error:|Error:|RuntimeError:).*", train_text)
current_losses = [{"step": i + 1, "loss": float(v)} for i, v in enumerate(re.findall(r"'loss':\s*([0-9.]+)", train_text))]
history = []
for name, label in (("cycle_1_k_executed_set_dpo_v1", "历史 · executed-set DPO"),
                    ("cycle_1_k_public_support_dpo_v1", "历史 · public-support DPO")):
    log = run / (name + ".train.log")
    text = log.read_text(errors="replace") if log.is_file() else ""
    losses = [{"step": i + 1, "loss": float(v)} for i, v in enumerate(re.findall(r"'loss':\s*([0-9.]+)", text))]
    evals = []
    for step in (4, 7):
        result = read(run / (name + "_step" + str(step) + "_valid_seen140") / "summary.json")
        if result:
            evals.append({"step": step, "wins30": result.get("wins30"), "wins50": result.get("wins50"), "tasks": result.get("tasks"), "by_family30": result.get("by_family30", {})})
    if losses or evals: history.append({"name": label, "losses": losses, "evals": evals})
correction_keys = set()
training_example = {}
actions = data_dir / "actions.jsonl"
if actions.is_file():
    with actions.open() as stream:
        for line in stream:
            try: item = json.loads(line)
            except ValueError: continue
            if item.get("lifecycle_role") == "active_correction":
                correction_keys.add(item.get("state_key"))
                if not training_example:
                    training_example = {"target": item.get("action_target"),
                        "rejected": item.get("choice_rejected_action"),
                        "positive_actions": item.get("choice_positive_actions", []),
                        "learnability_class": item.get("learnability_class"),
                        "messages": [{"role": m.get("role"), "content": cut(m.get("content"), 4000)} for m in item.get("messages", [])]}
groups = []
groups_file = frontiers / "groups.jsonl"
if groups_file.is_file():
    with groups_file.open() as stream:
        for line in stream:
            try: group = json.loads(line)
            except ValueError: continue
            if group.get("state_key") in correction_keys and any(
                c.get("attempt", {}).get("accepted") and c.get("receipt", {}).get("candidate_outcome")
                for c in group.get("candidates", []) if not c.get("factual")):
                groups.append(group)
chosen = []
seen_families = set()
for group in groups:
    family = group.get("family", "unknown")
    if family not in seen_families:
        chosen.append(group)
        seen_families.add(family)
    if len(chosen) >= 6: break
source_ids = {g.get("rollout_id") for g in chosen}
sources = {}
source_file = run / "cycle_1_progressive_v1_source" / "outcomes.jsonl"
if source_ids and source_file.is_file():
    with source_file.open() as stream:
        for line in stream:
            try: item = json.loads(line)
            except ValueError: continue
            if item.get("rollout_id") in source_ids: sources[item["rollout_id"]] = item
traces = []
for index, group in enumerate(chosen, 1):
    trace_id = prefix + "-example-" + str(index)
    src = sources.get(group.get("rollout_id"), {})
    nodes = []
    def add(actor, phase, number, step, public_input):
        nodes.append({"id": len(nodes) + 1, "actor": actor, "phase": phase, "number": number,
            "input": cut(public_input, 3200),
            "output": cut(step.get("raw") or step.get("action"), 1000),
            "observation": cut(step.get("observation", ""), 1800),
            "usage": step.get("usage") or {}, "won": bool(step.get("won"))})
    source_steps = src.get("steps", [])
    previous_input = src.get("initial_actor_input") or src.get("initial_observation", "")
    for n, step in enumerate(source_steps[:40], 1):
        add("当前策略", "原始 rollout", n, step, previous_input)
        previous_input = step.get("actor_input", "")
    audit = group.get("teacher_proposal_audit") or {}
    nodes.append({"id": len(nodes) + 1, "actor": "提议者", "phase": "候选建议", "number": 1,
        "input": "原始 prompt 未保存在产物中；仅有公开上下文的审计摘要。",
        "output": "\n".join(audit.get("actions", [])),
        "observation": cut(audit.get("failure_evidence"), 2200), "usage": {}, "won": False,
        "prompt_available": False})
    candidate_summaries = []
    decision_index = group.get("decision_index")
    if isinstance(decision_index, int) and decision_index > 0 and len(source_steps) >= decision_index:
        branch_input = source_steps[decision_index - 1].get("actor_input", "")
    else:
        branch_input = src.get("initial_actor_input") or "\n".join(group.get("phase_menu", []))
    for cidx, candidate in enumerate(group.get("candidates", [])[:5], 1):
        branch = "原始分支" if candidate.get("factual") else "候选分支 " + str(cidx)
        receipt = candidate.get("receipt") or {}
        outcome = receipt.get("candidate_outcome") or candidate.get("outcome") or {}
        steps = (candidate.get("attempt") or {}).get("edited_steps") or candidate.get("steps", [])
        candidate_summaries.append({"action": candidate.get("action"), "origin": candidate.get("origin"),
            "factual": bool(candidate.get("factual")), "terminal": bool(outcome.get("terminal")),
            "task_predicates": outcome.get("task_predicates", []), "steps": len(steps),
            "accepted": bool((candidate.get("attempt") or {}).get("accepted")),
            "contrast": (receipt.get("contrast") or {}).get("reason", "")})
        previous_input = branch_input
        for n, step in enumerate(steps[:35], 1):
            if len(nodes) >= 160: break
            add("当前策略" if n > 1 else "候选动作 + 当前策略", branch, n, step, previous_input)
            previous_input = step.get("actor_input", "")
    traces.append({"id": trace_id, "project": "nirvana", "family": group.get("family"),
        "task_id": group.get("task_id"), "rollout_id": group.get("rollout_id"),
        "state_key": group.get("state_key"), "frontier_depth": group.get("frontier_depth"),
        "frontier_reason": group.get("frontier_reason"), "source_action": group.get("source_action"),
        "source_won": src.get("won"), "candidate_summaries": candidate_summaries,
        "nodes": nodes, "source_steps_total": len(src.get("steps", [])),
        "truncated": len(src.get("steps", [])) > 40 or any(
            len((c.get("attempt") or {}).get("edited_steps") or c.get("steps", [])) > 35
            for c in group.get("candidates", []))})
study = {"id": "nirvana", "project": "nirvana", "prefix": prefix, "stage": stage,
    "frontiers": fs, "dataset": {k: v for k, v in ds.items() if k not in ("evidence_files", "source_policy")},
    "source_policy": ds.get("source_policy", {}), "current_losses": current_losses,
    "training_error": cut(errors[0] if errors else "", 1000), "history": history,
    "training_example": training_example,
    "trace_index": [{"id": t["id"], "family": t["family"], "task_id": t["task_id"],
        "frontier_depth": t["frontier_depth"], "calls": len(t["nodes"]),
        "candidate_summaries": t["candidate_summaries"]} for t in traces],
    "artifact_paths": {"frontiers": str(frontiers), "dataset": str(data_dir), "train_log": str(train_log)}}
print(json.dumps({"study": study, "traces": traces}, ensure_ascii=False))
'''


def fetch_research(ssh_alias: str, remote_python: str, repo: str, run_dir: str,
                   prefix: str) -> dict:
    """Return bounded evidence; never copy the underlying artifact files."""
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", ssh_alias + prefix):
        raise ValueError("invalid observer identifier")
    command = " ".join(shlex.quote(part) for part in
                       (remote_python, "-c", REMOTE_RESEARCH, repo, run_dir, prefix))
    result = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=7",
                             ssh_alias, command], capture_output=True, text=True,
                            timeout=50, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[-1000:] or "research probe failed")
    return json.loads(result.stdout)

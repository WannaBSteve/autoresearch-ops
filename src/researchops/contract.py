from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlparse


SCHEMA_VERSION = 1
PHASES = ("scoping", "evidence", "experiment", "review", "ready", "closed")
CLAIM_STATUSES = ("proposed", "supported", "refuted", "uncertain")
EXPERIMENT_STATUSES = ("planned", "running", "completed", "failed", "abandoned")
REVIEW_CHECKS = (
    "source_traceability",
    "reproducibility",
    "statistical_validity",
    "scope_discipline",
)
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
SOURCE_TYPES = ("paper", "dataset", "documentation", "repository", "issue", "post", "web")
BRIEF_PLACEHOLDERS = (
    "Define the bounded scope before moving to `evidence`.",
    "Document compute, time, data, safety, and publication constraints.",
    "State observable acceptance criteria and the commands that verify them.",
)
KINDS = {
    "claim": "claims.jsonl",
    "evidence": "evidence.jsonl",
    "experiment": "experiments.jsonl",
}
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def topic_dir(root: Path, slug: str) -> Path:
    if not SLUG_PATTERN.fullmatch(slug):
        raise ValueError("slug must use lowercase letters, numbers, and single hyphens")
    return root / "research" / slug


def _write_json_atomic(path: Path, value: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=str(path.parent), delete=False) as handle:
        handle.write(payload)
        temporary = Path(handle.name)
    os.replace(str(temporary), str(path))


def _read_json(path: Path) -> Dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def read_jsonl(path: Path) -> Tuple[List[Dict[str, Any]], List[str]]:
    records: List[Dict[str, Any]] = []
    errors: List[str] = []
    if not path.exists():
        return records, [f"missing {path}"]
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"{path}:{line_number}: invalid JSON: {exc.msg}")
            continue
        if not isinstance(value, dict):
            errors.append(f"{path}:{line_number}: expected a JSON object")
            continue
        records.append(value)
    return records, errors


def initialize_topic(root: Path, slug: str, title: str, question: str, owner: str) -> Path:
    directory = topic_dir(root, slug)
    if directory.exists():
        raise FileExistsError(f"topic already exists: {directory}")
    if not all(part.strip() for part in (title, question, owner)):
        raise ValueError("title, question, and owner must be non-empty")
    (directory / "ledger").mkdir(parents=True)
    (directory / "artifacts").mkdir()
    state = {
        "schema_version": SCHEMA_VERSION,
        "slug": slug,
        "title": title.strip(),
        "question": question.strip(),
        "owner": owner.strip(),
        "phase": "scoping",
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    _write_json_atomic(directory / "STATE.json", state)
    brief = f"""# {title.strip()}

## Research question

{question.strip()}

## Scope and non-goals

Define the bounded scope before moving to `evidence`.

## Falsifiable hypotheses

Record candidate hypotheses in `ledger/claims.jsonl`.

## Budgets and constraints

Document compute, time, data, safety, and publication constraints.

## Done when

State observable acceptance criteria and the commands that verify them.
"""
    (directory / "BRIEF.md").write_text(brief, encoding="utf-8")
    for filename in KINDS.values():
        (directory / "ledger" / filename).write_text("", encoding="utf-8")
    (directory / "artifacts" / "README.md").write_text(
        "# Artifacts\n\nStore reproducible experiment outputs here or record stable external artifact URLs.\n",
        encoding="utf-8",
    )
    return directory


def append_record(root: Path, slug: str, kind: str, record: Dict[str, Any]) -> Path:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(sorted(KINDS))}")
    directory = topic_dir(root, slug)
    if not directory.exists():
        raise FileNotFoundError(f"unknown topic: {slug}")
    path = directory / "ledger" / KINDS[kind]
    record = dict(record)
    record.setdefault("recorded_at", utc_now())
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return path


def set_phase(root: Path, slug: str, phase: str) -> Dict[str, Any]:
    if phase not in PHASES:
        raise ValueError(f"phase must be one of: {', '.join(PHASES)}")
    path = topic_dir(root, slug) / "STATE.json"
    state = _read_json(path)
    current = state.get("phase")
    if current not in PHASES:
        raise ValueError(f"current phase is invalid: {current!r}")
    if PHASES.index(phase) > PHASES.index(current) + 1:
        raise ValueError(f"cannot skip directly from {current} to {phase}")
    state["phase"] = phase
    state["updated_at"] = utc_now()
    _write_json_atomic(path, state)
    return state


def write_review(
    root: Path,
    slug: str,
    reviewer: str,
    reviewed_commit: str,
    verdict: str,
    checks: Sequence[str],
    findings: Sequence[str],
    reviewed_paths: Sequence[str] = (),
) -> Path:
    directory = topic_dir(root, slug)
    if not directory.exists():
        raise FileNotFoundError(f"unknown topic: {slug}")
    if verdict not in ("pass", "changes_requested"):
        raise ValueError("verdict must be pass or changes_requested")
    unknown = sorted(set(checks) - set(REVIEW_CHECKS))
    if unknown:
        raise ValueError(f"unknown review checks: {', '.join(unknown)}")
    commit = reviewed_commit.strip()
    resolved = subprocess.run(
        ["git", "rev-parse", "--verify", f"{commit}^{{commit}}"],
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        check=False,
    )
    if resolved.returncode != 0 or not COMMIT_PATTERN.fullmatch(resolved.stdout.strip()):
        raise ValueError("reviewed_commit must resolve to an existing Git commit")
    commit = resolved.stdout.strip()
    review = {
        "schema_version": SCHEMA_VERSION,
        "reviewer": reviewer.strip(),
        "reviewed_commit": commit,
        "reviewed_paths": _normalize_review_paths(root, directory, reviewed_paths),
        "verdict": verdict,
        "checks": {name: name in checks for name in REVIEW_CHECKS},
        "blocking_findings": [item.strip() for item in findings if item.strip()],
        "reviewed_at": utc_now(),
    }
    path = directory / "review.json"
    _write_json_atomic(path, review)
    return path


def discover_topics(root: Path, slug: Optional[str] = None) -> List[Path]:
    if slug:
        directory = topic_dir(root, slug)
        return [directory] if directory.exists() else []
    base = root / "research"
    if not base.exists():
        return []
    return sorted(path for path in base.iterdir() if path.is_dir())


def _required_string(record: Dict[str, Any], name: str, context: str, errors: List[str]) -> None:
    if not isinstance(record.get(name), str) or not record[name].strip():
        errors.append(f"{context}: {name} must be a non-empty string")


def _valid_source_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _valid_iso_datetime(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def _normalize_review_paths(root: Path, directory: Path, values: Sequence[str]) -> List[str]:
    candidates = [str(directory.relative_to(root)), *values]
    normalized: List[str] = []
    for raw in candidates:
        if not isinstance(raw, str) or not raw.strip() or Path(raw).is_absolute():
            raise ValueError("reviewed paths must be non-empty repository-relative paths")
        if raw.startswith(":") or any(ord(character) < 32 or ord(character) == 127 for character in raw):
            raise ValueError("reviewed paths may not contain Git pathspec magic or control characters")
        candidate = (root / raw).resolve()
        try:
            relative = candidate.relative_to(root.resolve()).as_posix()
        except ValueError as exc:
            raise ValueError(f"reviewed path escapes repository: {raw}") from exc
        if relative == ".":
            raise ValueError("reviewed path may not be the repository root")
        if relative not in normalized:
            normalized.append(relative)
    return normalized


def _path_in_scope(path: str, scopes: Sequence[str]) -> bool:
    return any(path == scope or path.startswith(scope.rstrip("/") + "/") for scope in scopes)


def _duplicates(records: Iterable[Dict[str, Any]]) -> List[str]:
    seen = set()
    duplicates = []
    for record in records:
        value = record.get("id")
        if value in seen:
            duplicates.append(str(value))
        seen.add(value)
    return duplicates


def _git_review_errors(
    root: Path,
    directory: Path,
    reviewed_commit: str,
    reviewed_paths: Sequence[str],
) -> List[str]:
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
        if inside.returncode != 0:
            return ["ready/closed topics require a Git worktree"]
        ancestor = subprocess.run(
            ["git", "merge-base", "--is-ancestor", reviewed_commit, "HEAD"],
            cwd=str(root),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if ancestor.returncode != 0:
            return ["reviewed_commit is not an ancestor of HEAD"]
        allowed_review = str((directory / "review.json").relative_to(root))
        allowed_state = str((directory / "STATE.json").relative_to(root))
        receipt = subprocess.run(
            ["git", "log", "-1", "--format=%H", "HEAD", "--", allowed_review],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        receipt_commit = receipt.stdout.strip()
        if receipt.returncode != 0 or not COMMIT_PATTERN.fullmatch(receipt_commit):
            return ["review receipt must be committed before ready/closed"]
        parents = subprocess.run(
            ["git", "rev-list", "--parents", "-n", "1", receipt_commit],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        lineage = parents.stdout.split()
        if parents.returncode != 0 or len(lineage) != 2 or lineage[1] != reviewed_commit:
            return ["review receipt commit must be a direct child of reviewed_commit"]
        receipt_diff = subprocess.run(
            ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", receipt_commit],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        receipt_files = {line for line in receipt_diff.stdout.splitlines() if line.strip()}
        if receipt_diff.returncode != 0 or receipt_files != {allowed_review, allowed_state}:
            return ["review receipt commit must change exactly review.json and STATE.json"]
        committed_review = subprocess.run(
            ["git", "show", f"{receipt_commit}:{allowed_review}"],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if committed_review.returncode != 0:
            return ["unable to read committed review receipt"]
        try:
            current_review = (directory / "review.json").read_text(encoding="utf-8")
        except OSError:
            return ["unable to read current review receipt"]
        if committed_review.stdout != current_review:
            return ["review receipt changed after its commit"]
        diff = subprocess.run(
            ["git", "--literal-pathspecs", "diff", "--name-only", reviewed_commit, "--", *reviewed_paths],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if diff.returncode != 0:
            return ["unable to compare reviewed_commit with HEAD"]
        changed = [line for line in diff.stdout.splitlines() if line.strip()]
        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if untracked.returncode == 0:
            changed.extend(
                line
                for line in untracked.stdout.splitlines()
                if line.strip() and _path_in_scope(line, reviewed_paths)
            )
        changed = sorted(set(changed))
        unexpected = [path for path in changed if path not in (allowed_review, allowed_state)]
        if unexpected:
            return ["content changed after review: " + ", ".join(unexpected)]
        if allowed_state in changed:
            previous = subprocess.run(
                ["git", "show", f"{reviewed_commit}:{allowed_state}"],
                cwd=str(root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            if previous.returncode != 0:
                return ["unable to read STATE.json at reviewed_commit"]
            try:
                before = json.loads(previous.stdout)
                after = _read_json(directory / "STATE.json")
            except (ValueError, json.JSONDecodeError, OSError):
                return ["unable to compare STATE.json with reviewed_commit"]
            for key in set(before) | set(after):
                if key not in ("phase", "updated_at") and before.get(key) != after.get(key):
                    return [f"STATE.json field changed after review: {key}"]
            if before.get("phase") != "review" or after.get("phase") not in ("ready", "closed"):
                return ["post-review STATE.json may only transition review -> ready/closed"]
    except OSError as exc:
        return [f"unable to verify reviewed Git state: {exc}"]
    return []


def validate_topic(root: Path, directory: Path) -> List[str]:
    errors: List[str] = []
    state_path = directory / "STATE.json"
    brief_path = directory / "BRIEF.md"
    if not brief_path.exists() or not brief_path.read_text(encoding="utf-8").strip():
        errors.append(f"{directory}: missing or empty BRIEF.md")
    try:
        state = _read_json(state_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return errors + [f"{state_path}: {exc}"]
    for name in ("slug", "title", "question", "owner", "phase"):
        _required_string(state, name, str(state_path), errors)
    if state.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"{state_path}: unsupported schema_version")
    if state.get("slug") != directory.name:
        errors.append(f"{state_path}: slug must match directory name")
    phase = state.get("phase")
    if phase not in PHASES:
        errors.append(f"{state_path}: invalid phase {phase!r}")
    if phase in PHASES[1:]:
        brief = brief_path.read_text(encoding="utf-8") if brief_path.exists() else ""
        remaining = [placeholder for placeholder in BRIEF_PLACEHOLDERS if placeholder in brief]
        if remaining:
            errors.append(f"{brief_path}: replace all scope, budget, and done-when placeholders before evidence")

    ledgers: Dict[str, List[Dict[str, Any]]] = {}
    for kind, filename in KINDS.items():
        records, ledger_errors = read_jsonl(directory / "ledger" / filename)
        ledgers[kind] = records
        errors.extend(ledger_errors)
        duplicates = _duplicates(records)
        if duplicates:
            errors.append(f"{directory}/ledger/{filename}: duplicate ids: {', '.join(duplicates)}")

    evidence_ids = {record.get("id") for record in ledgers["evidence"] if record.get("id")}
    for index, evidence in enumerate(ledgers["evidence"], 1):
        context = f"{directory}/ledger/evidence.jsonl record {index}"
        for name in ("id", "title", "source_type", "summary", "locator", "added_by"):
            _required_string(evidence, name, context, errors)
        if evidence.get("source_type") not in SOURCE_TYPES:
            errors.append(f"{context}: source_type must be one of: {', '.join(SOURCE_TYPES)}")
        if not _valid_source_url(evidence.get("source_url")):
            errors.append(f"{context}: source_url must be an http(s) URL")
        if not _valid_iso_datetime(evidence.get("retrieved_at")):
            errors.append(f"{context}: retrieved_at must be an ISO-8601 datetime")

    for index, claim in enumerate(ledgers["claim"], 1):
        context = f"{directory}/ledger/claims.jsonl record {index}"
        for name in ("id", "statement", "owner"):
            _required_string(claim, name, context, errors)
        status = claim.get("status")
        if status not in CLAIM_STATUSES:
            errors.append(f"{context}: invalid status {status!r}")
        references = claim.get("evidence_ids", [])
        if not isinstance(references, list) or not all(isinstance(item, str) for item in references):
            errors.append(f"{context}: evidence_ids must be a list of strings")
            references = []
        missing = sorted(set(references) - evidence_ids)
        if missing:
            errors.append(f"{context}: unknown evidence ids: {', '.join(missing)}")
        if status in ("supported", "refuted") and not references:
            errors.append(f"{context}: {status} claims require evidence_ids")

    for index, experiment in enumerate(ledgers["experiment"], 1):
        context = f"{directory}/ledger/experiments.jsonl record {index}"
        for name in ("id", "hypothesis", "owner"):
            _required_string(experiment, name, context, errors)
        status = experiment.get("status")
        if status not in EXPERIMENT_STATUSES:
            errors.append(f"{context}: invalid status {status!r}")
        if status == "completed":
            _required_string(experiment, "command", context, errors)
            if experiment.get("seed") is None:
                errors.append(f"{context}: completed experiments require seed")
            metrics = experiment.get("metrics")
            if not isinstance(metrics, dict) or not metrics:
                errors.append(f"{context}: completed experiments require non-empty metrics")
            artifacts = experiment.get("artifacts")
            if not isinstance(artifacts, list) or not artifacts:
                errors.append(f"{context}: completed experiments require artifact paths")
            else:
                for relative in artifacts:
                    if not isinstance(relative, str) or Path(relative).is_absolute():
                        errors.append(f"{context}: artifact paths must be relative strings")
                    else:
                        candidate = (directory / relative).resolve()
                        try:
                            candidate.relative_to(directory.resolve())
                        except ValueError:
                            errors.append(f"{context}: artifact escapes topic directory: {relative}")
                        else:
                            if not candidate.exists():
                                errors.append(f"{context}: missing artifact {relative}")
                            elif not candidate.is_file():
                                errors.append(f"{context}: artifact must be a file: {relative}")

    if phase in ("ready", "closed"):
        if not ledgers["claim"]:
            errors.append(f"{directory}: ready/closed topics require at least one claim")
        review_path = directory / "review.json"
        try:
            review = _read_json(review_path)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{review_path}: ready/closed topics require a valid review: {exc}")
        else:
            _required_string(review, "reviewer", str(review_path), errors)
            _required_string(review, "reviewed_commit", str(review_path), errors)
            authors = {state.get("owner")}
            authors.update(
                record.get("owner")
                for record in ledgers["experiment"]
                if record.get("status") == "completed" and record.get("owner")
            )
            if review.get("reviewer") in authors:
                errors.append(f"{review_path}: reviewer must differ from topic owner and completed-experiment authors")
            if review.get("verdict") != "pass":
                errors.append(f"{review_path}: ready/closed topics require verdict=pass")
            checks = review.get("checks")
            if not isinstance(checks, dict) or not all(checks.get(name) is True for name in REVIEW_CHECKS):
                errors.append(f"{review_path}: every required review check must pass")
            findings = review.get("blocking_findings")
            if not isinstance(findings, list) or findings:
                errors.append(f"{review_path}: blocking_findings must be an empty list")
            reviewed_commit = review.get("reviewed_commit")
            reviewed_paths = review.get("reviewed_paths")
            if not isinstance(reviewed_paths, list) or not reviewed_paths or not all(
                isinstance(path, str) and path for path in reviewed_paths
            ):
                errors.append(f"{review_path}: reviewed_paths must be a non-empty list of repository-relative paths")
                reviewed_paths = []
            else:
                try:
                    normalized_paths = _normalize_review_paths(root, directory, reviewed_paths)
                except ValueError as exc:
                    errors.append(f"{review_path}: {exc}")
                    reviewed_paths = []
                else:
                    if normalized_paths != reviewed_paths:
                        errors.append(f"{review_path}: reviewed_paths must be normalized and unique")
            if isinstance(reviewed_commit, str) and reviewed_commit.strip():
                if not COMMIT_PATTERN.fullmatch(reviewed_commit):
                    errors.append(f"{review_path}: reviewed_commit must be a full 40-character SHA")
                elif reviewed_paths:
                    errors.extend(_git_review_errors(root, directory, reviewed_commit, reviewed_paths))
        unresolved = [record.get("id", "<unknown>") for record in ledgers["claim"] if record.get("status") == "proposed"]
        if unresolved:
            errors.append(f"{directory}: ready/closed topics have proposed claims: {', '.join(unresolved)}")
    return errors


def validate_repository(root: Path, slug: Optional[str] = None) -> List[str]:
    topics = discover_topics(root, slug)
    if slug and not topics:
        return [f"unknown topic: {slug}"]
    errors: List[str] = []
    for directory in topics:
        errors.extend(validate_topic(root, directory))
    return errors

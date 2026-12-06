from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from .contract import (
    KINDS,
    PHASES,
    REVIEW_CHECKS,
    append_record,
    discover_topics,
    initialize_topic,
    set_phase,
    validate_repository,
    write_review,
)


def _root(value: Optional[str]) -> Path:
    return Path(value or ".").resolve()


def _load_record(args: argparse.Namespace) -> Dict[str, Any]:
    if bool(args.file) == bool(args.json):
        raise ValueError("provide exactly one of --file or --json")
    raw = Path(args.file).read_text(encoding="utf-8") if args.file else args.json
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("record must be a JSON object")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="researchctl", description="Validate Git-native autoresearch contracts")
    parser.add_argument("--root", help="repository root (default: current directory)")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="initialize a research topic")
    init.add_argument("--slug", required=True)
    init.add_argument("--title", required=True)
    init.add_argument("--question", required=True)
    init.add_argument("--owner", required=True)

    record = subparsers.add_parser("record", help="append a claim, evidence item, or experiment")
    record.add_argument("--slug", required=True)
    record.add_argument("--kind", required=True, choices=sorted(KINDS))
    source = record.add_mutually_exclusive_group(required=True)
    source.add_argument("--file")
    source.add_argument("--json")

    phase = subparsers.add_parser("set-phase", help="advance or roll back a topic phase")
    phase.add_argument("--slug", required=True)
    phase.add_argument("--phase", required=True, choices=PHASES)

    review = subparsers.add_parser("review", help="write an independent review receipt")
    review.add_argument("--slug", required=True)
    review.add_argument("--reviewer", required=True)
    review.add_argument("--reviewed-commit", required=True)
    review.add_argument(
        "--reviewed-path",
        action="append",
        default=[],
        help="additional repository-relative path covered by the review (repeatable; default: topic directory)",
    )
    review.add_argument("--verdict", required=True, choices=("pass", "changes_requested"))
    review.add_argument("--checks", default="", help="comma-separated checks")
    review.add_argument("--finding", action="append", default=[])

    validate = subparsers.add_parser("validate", help="validate one topic or the entire repository")
    validate.add_argument("--slug")

    status = subparsers.add_parser("status", help="show topic state")
    status.add_argument("--slug")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = _root(args.root)
    try:
        if args.command == "init":
            path = initialize_topic(root, args.slug, args.title, args.question, args.owner)
            print(f"initialized {path.relative_to(root)}")
        elif args.command == "record":
            path = append_record(root, args.slug, args.kind, _load_record(args))
            print(f"appended {path.relative_to(root)}")
        elif args.command == "set-phase":
            state = set_phase(root, args.slug, args.phase)
            print(json.dumps(state, ensure_ascii=False, indent=2))
        elif args.command == "review":
            checks = [item.strip() for item in args.checks.split(",") if item.strip()]
            path = write_review(
                root,
                args.slug,
                args.reviewer,
                args.reviewed_commit,
                args.verdict,
                checks,
                args.finding,
                args.reviewed_path,
            )
            print(f"wrote {path.relative_to(root)}")
        elif args.command == "validate":
            errors = validate_repository(root, args.slug)
            if errors:
                for error in errors:
                    print(f"ERROR: {error}", file=sys.stderr)
                return 1
            print("research contract valid")
        elif args.command == "status":
            topics = discover_topics(root, args.slug)
            payload = []
            for directory in topics:
                payload.append(json.loads((directory / "STATE.json").read_text(encoding="utf-8")))
            print(json.dumps(payload, ensure_ascii=False, indent=2))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from researchops.contract import (
    REVIEW_CHECKS,
    append_record,
    initialize_topic,
    set_phase,
    validate_repository,
    write_review,
)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.saved_git_config = {
            name: os.environ.get(name)
            for name in ("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0")
        }
        os.environ["GIT_CONFIG_COUNT"] = "1"
        os.environ["GIT_CONFIG_KEY_0"] = "gc.auto"
        os.environ["GIT_CONFIG_VALUE_0"] = "0"

    def tearDown(self):
        try:
            for attempt in range(5):
                try:
                    self.temporary.cleanup()
                    break
                except OSError:
                    if attempt == 4:
                        raise
                    time.sleep(0.05 * (attempt + 1))
        finally:
            for name, value in self.saved_git_config.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    def init(self):
        return initialize_topic(
            self.root,
            "test-topic",
            "Test topic",
            "Does the intervention improve the primary metric?",
            "lead-agent",
        )

    def complete_brief(self):
        path = self.root / "research" / "test-topic" / "BRIEF.md"
        text = path.read_text(encoding="utf-8")
        text = text.replace("Define the bounded scope before moving to `evidence`.", "Scope: one deterministic intervention; no deployment.")
        text = text.replace(
            "Document compute, time, data, safety, and publication constraints.",
            "Budget: one CPU minute; public synthetic data; no external publication.",
        )
        text = text.replace(
            "State observable acceptance criteria and the commands that verify them.",
            "Done when: the recorded command reproduces the metric and validator passes.",
        )
        path.write_text(text, encoding="utf-8")

    def test_initialize_topic_is_valid(self):
        directory = self.init()
        self.assertTrue((directory / "BRIEF.md").exists())
        self.assertEqual(validate_repository(self.root), [])

    def test_supported_claim_requires_existing_evidence(self):
        self.init()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {
                "id": "C1",
                "statement": "The intervention improves accuracy.",
                "status": "supported",
                "evidence_ids": ["E404"],
                "owner": "lead-agent",
            },
        )
        errors = validate_repository(self.root)
        self.assertTrue(any("unknown evidence ids: E404" in error for error in errors))

    def test_evidence_requires_locator_known_type_and_timezone(self):
        self.init()
        append_record(
            self.root,
            "test-topic",
            "evidence",
            {
                "id": "E1",
                "title": "Unlocatable source",
                "source_url": "https://example.org/source",
                "source_type": "rumor",
                "summary": "A claim without a precise locator.",
                "retrieved_at": "2026-12-06T12:00:00",
                "added_by": "scout-agent",
            },
        )
        errors = validate_repository(self.root)
        self.assertTrue(any("locator must be a non-empty string" in error for error in errors))
        self.assertTrue(any("source_type must be one of" in error for error in errors))
        self.assertTrue(any("retrieved_at must be an ISO-8601 datetime" in error for error in errors))

    def test_completed_experiment_requires_real_artifact(self):
        self.init()
        append_record(
            self.root,
            "test-topic",
            "experiment",
            {
                "id": "X1",
                "hypothesis": "The treatment improves the score.",
                "owner": "implementer-agent",
                "status": "completed",
                "command": "python experiment.py --seed 7",
                "seed": 7,
                "metrics": {"score": 0.91},
                "artifacts": ["artifacts/x1.json"],
            },
        )
        errors = validate_repository(self.root)
        self.assertTrue(any("missing artifact artifacts/x1.json" in error for error in errors))

    def test_ready_requires_independent_review(self):
        self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "evidence",
            {
                "id": "E1",
                "title": "Primary source",
                "source_url": "https://example.org/paper",
                "source_type": "paper",
                "locator": "Section 2, Table 1",
                "summary": "The primary study reports the relevant result.",
                "retrieved_at": "2026-12-06T00:00:00Z",
                "added_by": "scout-agent",
            },
        )
        append_record(
            self.root,
            "test-topic",
            "claim",
            {
                "id": "C1",
                "statement": "The primary source contains the relevant result.",
                "status": "supported",
                "evidence_ids": ["E1"],
                "owner": "lead-agent",
            },
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        write_review(
            self.root,
            "test-topic",
            "lead-agent",
            reviewed_commit,
            "pass",
            REVIEW_CHECKS,
            [],
        )
        set_phase(self.root, "test-topic", "ready")
        errors = validate_repository(self.root)
        self.assertTrue(any("reviewer must differ" in error for error in errors))

    def test_reviewer_cannot_be_completed_experiment_author(self):
        directory = self.init()
        self.complete_brief()
        artifact = directory / "artifacts" / "x1.json"
        artifact.write_text('{"score": 1}\n', encoding="utf-8")
        append_record(
            self.root,
            "test-topic",
            "claim",
            {"id": "C1", "statement": "The result is uncertain.", "status": "uncertain", "evidence_ids": [], "owner": "lead-agent"},
        )
        append_record(
            self.root,
            "test-topic",
            "experiment",
            {
                "id": "X1",
                "hypothesis": "The intervention changes score.",
                "owner": "implementer-agent",
                "status": "completed",
                "command": "python experiment.py --seed 1",
                "seed": 1,
                "metrics": {"score": 1},
                "artifacts": ["artifacts/x1.json"],
            },
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        write_review(self.root, "test-topic", "implementer-agent", reviewed_commit, "pass", REVIEW_CHECKS, [])
        set_phase(self.root, "test-topic", "ready")
        errors = validate_repository(self.root)
        self.assertTrue(any("completed-experiment authors" in error for error in errors))

    def test_completed_experiment_artifact_cannot_escape_topic(self):
        self.init()
        outside = self.root / "outside.json"
        outside.write_text("{}\n", encoding="utf-8")
        append_record(
            self.root,
            "test-topic",
            "experiment",
            {
                "id": "X1",
                "hypothesis": "The intervention changes score.",
                "owner": "implementer-agent",
                "status": "completed",
                "command": "python experiment.py --seed 1",
                "seed": 1,
                "metrics": {"score": 1},
                "artifacts": ["../outside.json"],
            },
        )
        errors = validate_repository(self.root)
        self.assertTrue(any("artifact escapes topic directory" in error for error in errors))

    def test_completed_experiment_artifact_must_be_file(self):
        self.init()
        append_record(
            self.root,
            "test-topic",
            "experiment",
            {
                "id": "X1",
                "hypothesis": "The intervention changes score.",
                "owner": "implementer-agent",
                "status": "completed",
                "command": "python experiment.py --seed 1",
                "seed": 1,
                "metrics": {"score": 1},
                "artifacts": ["artifacts"],
            },
        )
        errors = validate_repository(self.root)
        self.assertTrue(any("artifact must be a file" in error for error in errors))

    def test_ready_fails_closed_outside_git(self):
        self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {
                "id": "C1",
                "statement": "The current evidence is insufficient.",
                "status": "uncertain",
                "evidence_ids": [],
                "owner": "lead-agent",
            },
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        review_path = self.root / "research" / "test-topic" / "review.json"
        review_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "reviewer": "reviewer-agent",
                    "reviewed_commit": "d" * 40,
                    "reviewed_paths": ["research/test-topic"],
                    "verdict": "pass",
                    "checks": {name: True for name in REVIEW_CHECKS},
                    "blocking_findings": [],
                    "reviewed_at": "2026-12-06T00:00:00Z",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        set_phase(self.root, "test-topic", "ready")
        errors = validate_repository(self.root)
        self.assertTrue(any("require a Git worktree" in error for error in errors))

    def test_evidence_phase_rejects_template_brief(self):
        self.init()
        set_phase(self.root, "test-topic", "evidence")
        errors = validate_repository(self.root)
        self.assertTrue(any("replace all scope, budget, and done-when placeholders" in error for error in errors))

    def test_cli_json_files_are_plain_objects(self):
        directory = self.init()
        state = json.loads((directory / "STATE.json").read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], 1)
        self.assertEqual(state["phase"], "scoping")

    def test_git_review_allows_only_receipt_and_phase_transition(self):
        self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {
                "id": "C1",
                "statement": "The result remains uncertain.",
                "status": "uncertain",
                "evidence_ids": [],
                "owner": "lead-agent",
            },
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        write_review(self.root, "test-topic", "reviewer-agent", reviewed_commit, "pass", REVIEW_CHECKS, [])
        set_phase(self.root, "test-topic", "ready")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "review receipt"], cwd=self.root, check=True, env=env)
        self.assertEqual(validate_repository(self.root), [])

    def test_review_command_resolves_movable_ref_to_full_sha(self):
        self.init()
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        path = write_review(self.root, "test-topic", "reviewer-agent", "HEAD", "pass", REVIEW_CHECKS, [])
        review = json.loads(path.read_text(encoding="utf-8"))
        self.assertRegex(review["reviewed_commit"], r"^[0-9a-f]{40}$")
        self.assertNotEqual(review["reviewed_commit"], "HEAD")

    def test_git_review_rejects_content_changes_after_review(self):
        directory = self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {
                "id": "C1",
                "statement": "The result remains uncertain.",
                "status": "uncertain",
                "evidence_ids": [],
                "owner": "lead-agent",
            },
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        write_review(self.root, "test-topic", "reviewer-agent", reviewed_commit, "pass", REVIEW_CHECKS, [])
        set_phase(self.root, "test-topic", "ready")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "review receipt"], cwd=self.root, check=True, env=env)
        (directory / "BRIEF.md").write_text("changed after review\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "invalid post-review change"], cwd=self.root, check=True, env=env)
        errors = validate_repository(self.root)
        self.assertTrue(any("content changed after review" in error for error in errors))

    def test_git_review_rejects_dirty_tracked_and_untracked_topic_files(self):
        directory = self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {"id": "C1", "statement": "The result is uncertain.", "status": "uncertain", "evidence_ids": [], "owner": "lead-agent"},
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        write_review(self.root, "test-topic", "reviewer-agent", reviewed_commit, "pass", REVIEW_CHECKS, [])
        set_phase(self.root, "test-topic", "ready")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "review receipt"], cwd=self.root, check=True, env=env)
        (directory / "BRIEF.md").write_text("dirty tracked change\n", encoding="utf-8")
        (directory / "untracked.txt").write_text("dirty untracked change\n", encoding="utf-8")
        errors = validate_repository(self.root)
        self.assertTrue(any("BRIEF.md" in error and "untracked.txt" in error for error in errors))

    def test_unrelated_future_commit_does_not_invalidate_ready_topic(self):
        self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {"id": "C1", "statement": "The result is uncertain.", "status": "uncertain", "evidence_ids": [], "owner": "lead-agent"},
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        write_review(self.root, "test-topic", "reviewer-agent", reviewed_commit, "pass", REVIEW_CHECKS, [])
        set_phase(self.root, "test-topic", "ready")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "review receipt"], cwd=self.root, check=True, env=env)
        docs = self.root / "docs"
        docs.mkdir()
        (docs / "unrelated.md").write_text("unrelated future work\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "unrelated docs"], cwd=self.root, check=True, env=env)
        self.assertEqual(validate_repository(self.root), [])

    def test_explicit_reviewed_path_is_frozen(self):
        self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {"id": "C1", "statement": "The result is uncertain.", "status": "uncertain", "evidence_ids": [], "owner": "lead-agent"},
        )
        shared = self.root / "src" / "shared.py"
        shared.parent.mkdir()
        shared.write_text("VALUE = 1\n", encoding="utf-8")
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        review_path = write_review(
            self.root,
            "test-topic",
            "reviewer-agent",
            reviewed_commit,
            "pass",
            REVIEW_CHECKS,
            [],
            ["src/shared.py"],
        )
        review = json.loads(review_path.read_text(encoding="utf-8"))
        self.assertEqual(review["reviewed_paths"], ["research/test-topic", "src/shared.py"])
        set_phase(self.root, "test-topic", "ready")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "review receipt"], cwd=self.root, check=True, env=env)
        shared.write_text("VALUE = 2\n", encoding="utf-8")
        errors = validate_repository(self.root)
        self.assertTrue(any("src/shared.py" in error and "content changed after review" in error for error in errors))

    def test_git_pathspec_magic_cannot_exclude_topic_from_review(self):
        directory = self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {"id": "C1", "statement": "The result is uncertain.", "status": "uncertain", "evidence_ids": [], "owner": "lead-agent"},
        )
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        review_path = write_review(self.root, "test-topic", "reviewer-agent", reviewed_commit, "pass", REVIEW_CHECKS, [])
        set_phase(self.root, "test-topic", "ready")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "review receipt"], cwd=self.root, check=True, env=env)
        review = json.loads(review_path.read_text(encoding="utf-8"))
        review["reviewed_paths"].append(":(exclude)research/test-topic")
        review_path.write_text(json.dumps(review) + "\n", encoding="utf-8")
        (directory / "BRIEF.md").write_text("dirty after malicious pathspec\n", encoding="utf-8")
        errors = validate_repository(self.root)
        self.assertTrue(any("pathspec magic" in error for error in errors))

    def test_review_command_rejects_pathspec_magic(self):
        self.init()
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        with self.assertRaisesRegex(ValueError, "pathspec magic"):
            write_review(
                self.root,
                "test-topic",
                "reviewer-agent",
                reviewed_commit,
                "pass",
                REVIEW_CHECKS,
                [],
                [":(exclude)research/test-topic"],
            )

    def test_reviewed_path_manifest_cannot_be_rewritten_after_receipt(self):
        self.init()
        self.complete_brief()
        append_record(
            self.root,
            "test-topic",
            "claim",
            {"id": "C1", "statement": "The result is uncertain.", "status": "uncertain", "evidence_ids": [], "owner": "lead-agent"},
        )
        shared = self.root / "src" / "shared.py"
        shared.parent.mkdir()
        shared.write_text("VALUE = 1\n", encoding="utf-8")
        set_phase(self.root, "test-topic", "evidence")
        set_phase(self.root, "test-topic", "experiment")
        set_phase(self.root, "test-topic", "review")
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "author result"], cwd=self.root, check=True, env=env)
        reviewed_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()
        review_path = write_review(
            self.root,
            "test-topic",
            "reviewer-agent",
            reviewed_commit,
            "pass",
            REVIEW_CHECKS,
            [],
            ["src/shared.py"],
        )
        set_phase(self.root, "test-topic", "ready")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "review receipt"], cwd=self.root, check=True, env=env)
        review = json.loads(review_path.read_text(encoding="utf-8"))
        review["reviewed_paths"] = ["research/test-topic"]
        review_path.write_text(json.dumps(review, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        subprocess.run(["git", "add", str(review_path)], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "tamper manifest"], cwd=self.root, check=True, env=env)
        shared.write_text("VALUE = 2\n", encoding="utf-8")
        subprocess.run(["git", "add", str(shared)], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "tamper shared source"], cwd=self.root, check=True, env=env)
        errors = validate_repository(self.root)
        self.assertTrue(any("direct child of reviewed_commit" in error for error in errors))


if __name__ == "__main__":
    unittest.main()

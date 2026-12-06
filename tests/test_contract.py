import json
import os
import subprocess
import tempfile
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

    def tearDown(self):
        self.temporary.cleanup()

    def init(self):
        return initialize_topic(
            self.root,
            "test-topic",
            "Test topic",
            "Does the intervention improve the primary metric?",
            "lead-agent",
        )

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
        append_record(
            self.root,
            "test-topic",
            "evidence",
            {
                "id": "E1",
                "title": "Primary source",
                "source_url": "https://example.org/paper",
                "source_type": "paper",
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
        write_review(
            self.root,
            "test-topic",
            "lead-agent",
            "deadbeef",
            "pass",
            REVIEW_CHECKS,
            [],
        )
        set_phase(self.root, "test-topic", "ready")
        errors = validate_repository(self.root)
        self.assertTrue(any("reviewer must differ" in error for error in errors))

    def test_independent_review_can_make_topic_ready_outside_git(self):
        self.init()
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
        write_review(
            self.root,
            "test-topic",
            "reviewer-agent",
            "deadbeef",
            "pass",
            REVIEW_CHECKS,
            [],
        )
        set_phase(self.root, "test-topic", "ready")
        self.assertEqual(validate_repository(self.root), [])

    def test_cli_json_files_are_plain_objects(self):
        directory = self.init()
        state = json.loads((directory / "STATE.json").read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], 1)
        self.assertEqual(state["phase"], "scoping")

    def test_git_review_allows_only_receipt_and_phase_transition(self):
        self.init()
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

    def test_git_review_rejects_content_changes_after_review(self):
        directory = self.init()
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
        (directory / "BRIEF.md").write_text("changed after review\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "invalid post-review change"], cwd=self.root, check=True, env=env)
        errors = validate_repository(self.root)
        self.assertTrue(any("content changed after review" in error for error in errors))


if __name__ == "__main__":
    unittest.main()

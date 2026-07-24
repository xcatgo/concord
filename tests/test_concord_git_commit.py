import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
GIT_COMMIT_RUNTIME = ROOT / "runtime" / "concord_runtime" / "git_commit.py"


def load_runtime():
    spec = importlib.util.spec_from_file_location(
        "concord_runtime.git_commit", GIT_COMMIT_RUNTIME
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ConcordGitCommitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.runtime = load_runtime()
        self.git("init")
        self.git("config", "user.email", "concord@example.com")
        self.git("config", "user.name", "Concord Tests")
        (self.root / "owned.txt").write_text("base\n", encoding="utf-8")
        (self.root / "unrelated.txt").write_text("base\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-m", "chore: initial")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, check=True):
        return subprocess.run(
            ["git", *args],
            cwd=self.root,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=check,
        )

    def test_commit_message_uses_conventional_type_and_fifty_character_limit(self):
        self.runtime.validate_commit_message("fix: 修复状态锁并发覆盖")
        self.runtime.validate_commit_message("feat: add parallel reviewers")

        invalid = [
            "update workflow",
            "fix:   ",
            "fix: line one\nline two",
            "fix: ends with punctuation。",
            "feat: " + "x" * 45,
        ]
        for message in invalid:
            with self.subTest(message=message):
                with self.assertRaises(ValueError):
                    self.runtime.validate_commit_message(message)

    def test_fingerprint_changes_when_head_changes(self):
        (self.root / "owned.txt").write_text("reviewed\n", encoding="utf-8")
        before = self.runtime.inspect_commit_candidates(self.root, ["owned.txt"])
        (self.root / "unrelated.txt").write_text("new base\n", encoding="utf-8")
        self.git("add", "unrelated.txt")
        self.git("commit", "-m", "chore: move baseline")

        after = self.runtime.inspect_commit_candidates(self.root, ["owned.txt"])

        self.assertNotEqual(before["diff_fingerprint"], after["diff_fingerprint"])

    def test_fingerprint_includes_git_diff_metadata(self):
        (self.root / "owned.txt").write_text("same bytes\n", encoding="utf-8")
        files = [{"path": "owned.txt", "status": "M"}]

        def git_result(stdout):
            return subprocess.CompletedProcess(["git"], 0, stdout=stdout, stderr=b"")

        with mock.patch.object(
            self.runtime,
            "_git",
            side_effect=[git_result(b"head"), git_result(b"100644 100755")],
        ):
            regular = self.runtime._fingerprint(self.root, files)
        with mock.patch.object(
            self.runtime,
            "_git",
            side_effect=[git_result(b"head"), git_result(b"160000 160000")],
        ):
            changed_mode = self.runtime._fingerprint(self.root, files)

        self.assertNotEqual(regular, changed_mode)

    def test_fingerprint_includes_untracked_filesystem_mode(self):
        (self.root / "new.txt").write_text("same bytes\n", encoding="utf-8")
        files = [{"path": "new.txt", "status": "A"}]

        def git_result(stdout):
            return subprocess.CompletedProcess(["git"], 0, stdout=stdout, stderr=b"")

        with mock.patch.object(
            self.runtime, "_git", side_effect=[git_result(b"head"), git_result(b"")]
        ), mock.patch.object(self.runtime, "_filesystem_mode", return_value=b"file:000"):
            regular = self.runtime._fingerprint(self.root, files)
        with mock.patch.object(
            self.runtime, "_git", side_effect=[git_result(b"head"), git_result(b"")]
        ), mock.patch.object(self.runtime, "_filesystem_mode", return_value=b"file:111"):
            executable = self.runtime._fingerprint(self.root, files)

        self.assertNotEqual(regular, executable)

    def test_inspect_limits_candidates_and_reports_unrelated_staged_files(self):
        (self.root / "owned.txt").write_text("changed\n", encoding="utf-8")
        (self.root / "unrelated.txt").write_text("staged\n", encoding="utf-8")
        self.git("add", "unrelated.txt")

        proposal = self.runtime.inspect_commit_candidates(
            self.root, ["owned.txt"]
        )

        self.assertEqual([{"path": "owned.txt", "status": "M"}], proposal["files"])
        self.assertEqual(["unrelated.txt"], proposal["unrelated_staged"])
        self.assertEqual(64, len(proposal["diff_fingerprint"]))

    def test_candidate_paths_reject_windows_absolute_paths(self):
        with self.assertRaisesRegex(ValueError, "inside the repository"):
            self.runtime.inspect_commit_candidates(
                self.root, ["C:\\outside\\owned.txt"]
            )

    def test_execute_rejects_changed_diff_and_unrelated_staged_files(self):
        (self.root / "owned.txt").write_text("reviewed\n", encoding="utf-8")
        proposal = self.runtime.inspect_commit_candidates(self.root, ["owned.txt"])
        (self.root / "owned.txt").write_text("changed after review\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "changed after review"):
            self.runtime.execute_commit(
                self.root,
                ["owned.txt"],
                "fix: update owned file",
                proposal["diff_fingerprint"],
            )

        proposal = self.runtime.inspect_commit_candidates(self.root, ["owned.txt"])
        (self.root / "unrelated.txt").write_text("staged\n", encoding="utf-8")
        self.git("add", "unrelated.txt")
        with self.assertRaisesRegex(ValueError, "unrelated staged"):
            self.runtime.execute_commit(
                self.root,
                ["owned.txt"],
                "fix: update owned file",
                proposal["diff_fingerprint"],
            )

    def test_execute_commits_only_confirmed_candidates(self):
        (self.root / "owned.txt").write_text("reviewed\n", encoding="utf-8")
        (self.root / "unrelated.txt").write_text("dirty but unrelated\n", encoding="utf-8")
        proposal = self.runtime.inspect_commit_candidates(self.root, ["owned.txt"])

        result = self.runtime.execute_commit(
            self.root,
            ["owned.txt"],
            "fix: update owned file",
            proposal["diff_fingerprint"],
        )

        self.assertEqual(40, len(result["commit_hash"]))
        self.assertEqual("fix: update owned file", self.git("log", "-1", "--format=%s").stdout.strip())
        self.assertIn("unrelated.txt", self.git("status", "--short").stdout)

    def test_execute_treats_candidate_names_as_literal_git_paths(self):
        (self.root / "owned[1].txt").write_text("confirmed\n", encoding="utf-8")
        (self.root / "owned1.txt").write_text("must remain dirty\n", encoding="utf-8")
        proposal = self.runtime.inspect_commit_candidates(self.root, ["owned[1].txt"])

        self.runtime.execute_commit(
            self.root,
            ["owned[1].txt"],
            "fix: commit literal candidate",
            proposal["diff_fingerprint"],
        )

        committed = self.git("show", "--format=", "--name-only", "HEAD").stdout.splitlines()
        self.assertEqual(["owned[1].txt"], committed)
        self.assertIn("owned1.txt", self.git("status", "--short").stdout)

    def test_inspect_reports_rename_source_and_accepts_either_path(self):
        self.git("mv", "owned.txt", "renamed.txt")

        by_destination = self.runtime.inspect_commit_candidates(
            self.root, ["renamed.txt"]
        )
        by_source = self.runtime.inspect_commit_candidates(self.root, ["owned.txt"])

        expected = [
            {"path": "renamed.txt", "source": "owned.txt", "status": "R"}
        ]
        self.assertEqual(expected, by_destination["files"])
        self.assertEqual(expected, by_source["files"])
        self.assertEqual(
            by_destination["diff_fingerprint"], by_source["diff_fingerprint"]
        )

    def test_execute_commits_complete_rename_from_source_candidate(self):
        self.git("mv", "owned.txt", "renamed.txt")
        proposal = self.runtime.inspect_commit_candidates(self.root, ["owned.txt"])

        result = self.runtime.execute_commit(
            self.root,
            ["owned.txt"],
            "refactor: rename owned file",
            proposal["diff_fingerprint"],
        )

        self.assertEqual("R", result["files"][0]["status"])
        self.assertEqual(
            "R100\towned.txt\trenamed.txt",
            self.git("show", "--format=", "--name-status", "HEAD").stdout.strip(),
        )


if __name__ == "__main__":
    unittest.main()

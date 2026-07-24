import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REVIEW_RUNTIME = ROOT / "runtime" / "concord_runtime" / "review.py"


def load_runtime():
    spec = importlib.util.spec_from_file_location("concord_runtime.review", REVIEW_RUNTIME)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ConcordReviewAggregationTests(unittest.TestCase):
    def setUp(self):
        self.runtime = load_runtime()

    def test_duplicate_findings_merge_sources_and_keep_highest_severity(self):
        reviews = [
            {
                "reviewer": "reviewer-1",
                "status": "completed",
                "attempt": 1,
                "findings": [
                    {
                        "severity": "minor",
                        "title": "Revision race",
                        "body": "First explanation",
                        "file": "runtime/state.py",
                        "line": 42,
                    }
                ],
            },
            {
                "reviewer": "reviewer-2",
                "status": "completed",
                "attempt": 1,
                "findings": [
                    {
                        "severity": "major",
                        "title": "revision race",
                        "body": "More severe explanation",
                        "file": "runtime/state.py",
                        "line": 42,
                    }
                ],
            },
        ]

        result = self.runtime.aggregate_reviews(
            reviews, expected_reviewers=["reviewer-1", "reviewer-2"]
        )

        self.assertEqual("blocked", result["kind"])
        self.assertEqual(1, len(result["findings"]))
        self.assertEqual("major", result["findings"][0]["severity"])
        self.assertEqual(["reviewer-1", "reviewer-2"], result["findings"][0]["sources"])

    def test_failed_reviewer_retries_once_then_blocks_as_incomplete(self):
        retry = self.runtime.aggregate_reviews(
            [{"reviewer": "reviewer-2", "status": "failed", "attempt": 1, "findings": []}],
            expected_reviewers=["reviewer-2"],
        )
        self.assertEqual("retry", retry["kind"])
        self.assertEqual(["reviewer-2"], retry["retry_reviewers"])

        incomplete = self.runtime.aggregate_reviews(
            [{"reviewer": "reviewer-2", "status": "failed", "attempt": 2, "findings": []}],
            expected_reviewers=["reviewer-2"],
        )
        self.assertEqual("blocked", incomplete["kind"])
        self.assertEqual("incomplete_review", incomplete["reason"])

    def test_minor_only_reviews_pass_without_hiding_findings(self):
        result = self.runtime.aggregate_reviews(
            [
                {
                    "reviewer": "reviewer-1",
                    "status": "completed",
                    "attempt": 1,
                    "findings": [
                        {
                            "severity": "minor",
                            "title": "Missing edge-case test",
                            "body": "Add coverage later",
                            "file": "tests/test_api.py",
                            "line": 10,
                        }
                    ],
                }
            ],
            expected_reviewers=["reviewer-1"],
        )
        self.assertEqual("pass", result["kind"])
        self.assertEqual(1, len(result["findings"]))

    def test_expected_reviewer_set_must_be_complete(self):
        reviews = [
            {
                "reviewer": "reviewer-1",
                "status": "completed",
                "attempt": 1,
                "findings": [],
            }
        ]

        incomplete = self.runtime.aggregate_reviews(
            reviews, expected_reviewers=["reviewer-1", "reviewer-2"]
        )

        self.assertEqual("blocked", incomplete["kind"])
        self.assertEqual("incomplete_review", incomplete["reason"])
        self.assertEqual(["reviewer-2"], incomplete["missing_reviewers"])

        with self.assertRaisesRegex(ValueError, "unexpected reviewer"):
            self.runtime.aggregate_reviews(
                reviews, expected_reviewers=["reviewer-2"]
            )

    def test_retry_history_uses_latest_attempt(self):
        succeeded = self.runtime.aggregate_reviews(
            [
                {"reviewer": "reviewer-1", "status": "failed", "attempt": 1, "findings": []},
                {"reviewer": "reviewer-1", "status": "completed", "attempt": 2, "findings": []},
            ],
            expected_reviewers=["reviewer-1"],
        )
        exhausted = self.runtime.aggregate_reviews(
            [
                {"reviewer": "reviewer-1", "status": "failed", "attempt": 1, "findings": []},
                {"reviewer": "reviewer-1", "status": "failed", "attempt": 2, "findings": []},
            ],
            expected_reviewers=["reviewer-1"],
        )

        self.assertEqual("pass", succeeded["kind"])
        self.assertEqual("blocked", exhausted["kind"])
        self.assertEqual("incomplete_review", exhausted["reason"])

    def test_rejects_duplicate_attempts_and_invalid_finding_evidence(self):
        duplicate = [
            {"reviewer": "reviewer-1", "status": "completed", "attempt": 1, "findings": []},
            {"reviewer": "reviewer-1", "status": "completed", "attempt": 1, "findings": []},
        ]
        with self.assertRaisesRegex(ValueError, "duplicate reviewer attempt"):
            self.runtime.aggregate_reviews(
                duplicate, expected_reviewers=["reviewer-1"]
            )

        without_location = [{
            "reviewer": "reviewer-1",
            "status": "completed",
            "attempt": 1,
            "findings": [{"severity": "major", "title": "No evidence", "body": "Claim only"}],
        }]
        with self.assertRaisesRegex(ValueError, "file and positive line"):
            self.runtime.aggregate_reviews(
                without_location, expected_reviewers=["reviewer-1"]
            )


if __name__ == "__main__":
    unittest.main()

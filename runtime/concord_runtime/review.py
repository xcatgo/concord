"""Deterministic aggregation for parallel Concord review results."""

from __future__ import annotations

import re
from typing import Any, Iterable


SEVERITY_RANK = {"minor": 1, "major": 2, "blocker": 3}


def _finding_key(finding: dict[str, Any]) -> tuple[str, int, str]:
    file = str(finding.get("file") or "").replace("\\", "/").casefold()
    line = finding.get("line")
    if not isinstance(line, int) or line < 0:
        line = 0
    title = re.sub(r"\s+", " ", str(finding.get("title") or "").strip()).casefold()
    return file, line, title


def _validate_finding(finding: Any) -> dict[str, Any]:
    if not isinstance(finding, dict):
        raise ValueError("review findings must be mappings")
    severity = finding.get("severity")
    if severity not in SEVERITY_RANK:
        raise ValueError("finding severity must be blocker, major, or minor")
    if not str(finding.get("title") or "").strip():
        raise ValueError("finding title is required")
    if not str(finding.get("body") or "").strip():
        raise ValueError("finding body is required")
    if not str(finding.get("file") or "").strip() or not isinstance(finding.get("line"), int) or finding["line"] < 1:
        raise ValueError("finding evidence requires a file and positive line")
    return dict(finding)


def aggregate_reviews(
    reviews: Iterable[dict[str, Any]],
    expected_reviewers: Iterable[str],
) -> dict[str, Any]:
    expected_list = [str(value).strip() for value in expected_reviewers]
    if not expected_list or any(not value for value in expected_list):
        raise ValueError("expected reviewer ids must be non-empty")
    if len(set(expected_list)) != len(expected_list):
        raise ValueError("expected reviewer ids must be distinct")
    expected = set(expected_list)
    merged: dict[tuple[str, int, str], dict[str, Any]] = {}
    seen_reviewers: set[str] = set()
    seen_attempts: set[tuple[str, int]] = set()
    latest_results: dict[str, tuple[int, str]] = {}
    count = 0

    for review in reviews:
        count += 1
        if not isinstance(review, dict):
            raise ValueError("review results must be mappings")
        reviewer = str(review.get("reviewer") or "").strip()
        if not reviewer:
            raise ValueError("reviewer id is required")
        if reviewer not in expected:
            raise ValueError(f"unexpected reviewer result: {reviewer}")
        seen_reviewers.add(reviewer)
        status = review.get("status")
        attempt = review.get("attempt", 1)
        if not isinstance(attempt, int) or attempt not in {1, 2}:
            raise ValueError("review attempt must be 1 or 2")
        attempt_key = (reviewer, attempt)
        if attempt_key in seen_attempts:
            raise ValueError(f"duplicate reviewer attempt: {reviewer} attempt {attempt}")
        seen_attempts.add(attempt_key)
        if status == "failed":
            if attempt >= latest_results.get(reviewer, (0, ""))[0]:
                latest_results[reviewer] = (attempt, status)
            continue
        if status != "completed":
            raise ValueError("review status must be completed or failed")
        if attempt >= latest_results.get(reviewer, (0, ""))[0]:
            latest_results[reviewer] = (attempt, status)
        findings = review.get("findings", [])
        if not isinstance(findings, list):
            raise ValueError("review findings must be a list")
        for raw_finding in findings:
            finding = _validate_finding(raw_finding)
            key = _finding_key(finding)
            existing = merged.get(key)
            if existing is None:
                finding["sources"] = [reviewer]
                merged[key] = finding
                continue
            if reviewer not in existing["sources"]:
                existing["sources"].append(reviewer)
            if SEVERITY_RANK[finding["severity"]] > SEVERITY_RANK[existing["severity"]]:
                sources = existing["sources"]
                merged[key] = {**finding, "sources": sources}

    if count == 0:
        raise ValueError("at least one review result is required")
    findings = sorted(
        merged.values(),
        key=lambda item: (
            -SEVERITY_RANK[item["severity"]],
            str(item.get("file") or ""),
            int(item.get("line") or 0),
            str(item["title"]),
        ),
    )
    for finding in findings:
        finding["sources"].sort()
    missing_reviewers = sorted(expected - seen_reviewers)
    if missing_reviewers:
        return {
            "kind": "blocked",
            "reason": "incomplete_review",
            "missing_reviewers": missing_reviewers,
            "findings": findings,
        }
    retry_reviewers = sorted(
        reviewer
        for reviewer, (attempt, status) in latest_results.items()
        if status == "failed" and attempt == 1
    )
    exhausted_reviewers = sorted(
        reviewer
        for reviewer, (attempt, status) in latest_results.items()
        if status == "failed" and attempt == 2
    )
    completed_reviewers = sorted(
        reviewer
        for reviewer, (_, status) in latest_results.items()
        if status == "completed"
    )
    if retry_reviewers:
        return {
            "kind": "retry",
            "retry_reviewers": retry_reviewers,
            "findings": findings,
        }
    if exhausted_reviewers:
        return {
            "kind": "blocked",
            "reason": "incomplete_review",
            "failed_reviewers": exhausted_reviewers,
            "findings": findings,
        }
    blocking = any(item["severity"] in {"blocker", "major"} for item in findings)
    return {
        "kind": "blocked" if blocking else "pass",
        "completed_reviewers": completed_reviewers,
        "findings": findings,
    }

#!/usr/bin/env python3
"""Static checks for Concord runtime docs and helper scripts."""

from __future__ import annotations

import re
import sys
from pathlib import Path


IGNORED_DIRS = {
    ".git",
    ".cortexkit",
    ".workbuddy",
    "node_modules",
    "vendor",
}

TEMPLATE_LINK_EXCEPTIONS = {
    Path("references/requirement-doc-template.md"),
}

RUNTIME_DOCS = (
    "commands",
    "references",
    "agents",
    "skills",
)

PROTOCOL_TEXT_FILES = (
    Path("README.md"),
    Path("INSTALL.md"),
)

REQUIREMENT_DIR_PATTERN = re.compile(r"^\d{4}_(.+)_(?:UNCLASSIFIED|S|M|L|XL)$")
NUMBERED_DOC_PATTERN = re.compile(r"^\d{2}[^\\/]+\.md$")
NUMBERED_SECTION_PATTERN = re.compile(r"^\d{2}[^\\/]+$")
GENERIC_ENGLISH_DOC_NAMES = {
    "requirement.md",
    "requirements.md",
    "plan.md",
    "todo.md",
    "summary.md",
    "review.md",
}


def iter_markdown_files(root: Path):
    for path in root.rglob("*.md"):
        rel_parts = path.relative_to(root).parts
        if any(part in IGNORED_DIRS for part in rel_parts):
            continue
        yield path


def is_external_link(target: str) -> bool:
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target)) or target.startswith("#")


def strip_anchor(target: str) -> str:
    return target.split("#", 1)[0]


def strip_optional_title(target: str) -> str:
    target = target.strip()
    if " " not in target:
        return target
    if target.startswith("<"):
        end = target.find(">")
        if end != -1:
            return target[1:end]
    return target.split(None, 1)[0]


def check_markdown_links(root: Path) -> list[str]:
    findings: list[str] = []
    link_pattern = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for path in iter_markdown_files(root):
        rel = path.relative_to(root)
        text = path.read_text(encoding="utf-8")
        for match in link_pattern.finditer(text):
            target = strip_anchor(strip_optional_title(match.group(1)))
            if not target or is_external_link(target):
                continue
            if rel in TEMPLATE_LINK_EXCEPTIONS and target.startswith("./"):
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                line = text[: match.start()].count("\n") + 1
                findings.append(f"{rel}:{line}: broken link {match.group(1)}")
    return findings


def check_legacy_state_schema(root: Path) -> list[str]:
    findings: list[str] = []
    legacy_pattern = re.compile(
        r"(?m)^\s*(phase:\s*REQUIREMENT(?!_)|tier:\s*未判定|change:\s*未创建)"
    )
    for directory in RUNTIME_DOCS:
        base = root / directory
        if not base.exists():
            continue
        for path in base.rglob("*.md"):
            rel = path.relative_to(root)
            text = path.read_text(encoding="utf-8")
            match = legacy_pattern.search(text)
            if match:
                line = text[: match.start()].count("\n") + 1
                findings.append(f"{rel}:{line}: legacy state schema token `{match.group(1).strip()}`")
    return findings


def iter_protocol_text_files(root: Path):
    for rel in PROTOCOL_TEXT_FILES:
        path = root / rel
        if path.exists():
            yield path
    for directory in RUNTIME_DOCS:
        base = root / directory
        if base.exists():
            yield from base.rglob("*.md")


def check_legacy_protocol_text(root: Path) -> list[str]:
    findings: list[str] = []
    patterns = (
        re.compile(r"docs/concord/\d{4}-[A-Za-z0-9_-]+"),
        re.compile(r"docs/(?:lifecycle|requirement|model-mapping)\.md"),
        re.compile(r"OpenSpec 升级"),
    )
    for path in iter_protocol_text_files(root):
        rel = path.relative_to(root)
        text = path.read_text(encoding="utf-8")
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                line = text[: match.start()].count("\n") + 1
                findings.append(f"{rel}:{line}: legacy protocol text `{match.group(0)}`")
                break
    return findings


def check_git_trailer_scan(root: Path) -> list[str]:
    path = root / "commands" / "concord.md"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    findings: list[str] = []
    for match in re.finditer(r"git log[^`\n]*--format=\"%H %s\"[^`\n]*", text):
        line = text[: match.start()].count("\n") + 1
        findings.append(f"{path.relative_to(root)}:{line}: git trailer scan uses subject-only %s")
    return findings


def check_requirement_artifact_structure(root: Path) -> list[str]:
    findings: list[str] = []
    base = root / "docs" / "concord"
    if not base.exists():
        return findings
    for requirement_dir in sorted(path for path in base.iterdir() if path.is_dir()):
        rel_dir = requirement_dir.relative_to(root)
        match = REQUIREMENT_DIR_PATTERN.fullmatch(requirement_dir.name)
        if not match:
            continue
        display_name = match.group(1)
        root_doc = requirement_dir / f"{display_name}.md"
        if not root_doc.exists():
            findings.append(f"{rel_dir}: missing requirement root document {display_name}.md")
        for child in sorted(requirement_dir.iterdir()):
            rel = child.relative_to(root)
            if child.is_dir():
                if not NUMBERED_SECTION_PATTERN.fullmatch(child.name):
                    findings.append(f"{rel}: section directory must be two-digit number plus name")
                for doc in sorted(child.rglob("*.md")):
                    if doc.name.lower() in GENERIC_ENGLISH_DOC_NAMES:
                        findings.append(f"{doc.relative_to(root)}: generic English document name is not allowed")
                    if not NUMBERED_DOC_PATTERN.fullmatch(doc.name):
                        findings.append(f"{doc.relative_to(root)}: document name must be two-digit number plus name")
                continue
            if child.suffix.lower() != ".md":
                continue
            if child.name == f"{display_name}.md":
                continue
            if child.name.lower() in GENERIC_ENGLISH_DOC_NAMES:
                findings.append(f"{rel}: generic English document name is not allowed")
            findings.append(f"{rel}: top-level requirement document must be the root document or live in a numbered section")
    return findings


def run_all(root: Path) -> list[str]:
    findings: list[str] = []
    findings.extend(check_markdown_links(root))
    findings.extend(check_legacy_state_schema(root))
    findings.extend(check_legacy_protocol_text(root))
    findings.extend(check_git_trailer_scan(root))
    findings.extend(check_requirement_artifact_structure(root))
    return findings


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path.cwd().resolve()
    findings = run_all(root)
    if findings:
        print("Concord validation failed:")
        for finding in findings:
            print(f" - {finding}")
        return 1
    print("Concord validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#!/usr/bin/env python3
"""Release Changelog Guard - offline Conventional Commits & SemVer auditor.

100% YouraLabs-original, Python 3.9+ stdlib only, zero network access.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import date
import html
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

SEVERITY_ORDER = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")
SEVERITY_WEIGHTS = {
    "CRITICAL": 20,
    "HIGH": 12,
    "MEDIUM": 6,
    "LOW": 3,
    "INFO": 1,
}

COMMIT_TYPES = (
    "feat",
    "fix",
    "perf",
    "refactor",
    "docs",
    "test",
    "chore",
    "ci",
    "build",
    "style",
)

SECTION_ORDER = [
    ("breaking", "Breaking Changes"),
    ("feat", "Features"),
    ("fix", "Bug Fixes"),
    ("perf", "Performance"),
    ("refactor", "Refactoring"),
    ("docs", "Documentation"),
    ("test", "Tests"),
    ("build", "Build & CI"),
    ("ci", "Build & CI"),
    ("chore", "Chores"),
    ("style", "Style"),
    ("other", "Other"),
]

VAGUE_MESSAGES = {
    "wip",
    "fix",
    "fixes",
    "fixed",
    "update",
    "updates",
    "updated",
    "change",
    "changes",
    "changed",
    "temp",
    "tmp",
    "misc",
    "stuff",
    "test",
    "testing",
    "cleanup",
    "minor",
    "tweak",
    "tweaks",
    "done",
    "save",
    "checkpoint",
    "asdf",
    "todo",
    "bugfix",
    "hotfix",
    "commit",
    "init",
}

CONVENTIONAL_RE = re.compile(
    r"^(?P<type>" + "|".join(COMMIT_TYPES) + r")"
    r"(?:\((?P<scope>[a-zA-Z0-9._/-]+)\))?"
    r"(?P<bang>!)?:\s*(?P<desc>.*)$"
)
HASH_PREFIX_RE = re.compile(r"^[0-9a-fA-F]{7,40}\s+")
BULLET_PREFIX_RE = re.compile(r"^[-*+]\s+")
SEMVER_RE = re.compile(r"^v?(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:[-+][0-9A-Za-z.-]+)?$")
CHANGELOG_HEADING_RE = re.compile(
    r"^##\s+\[?v?(?P<ver>\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)\]?",
    re.MULTILINE,
)
BREAKING_TAG_RE = re.compile(r"\bBREAKING[- ]CHANGE\b", re.IGNORECASE)
BREAKING_NOTE_RE = re.compile(r"\bBREAKING[- ]CHANGE:\s*(.{15,})", re.IGNORECASE)
MIGRATION_NOTE_RE = re.compile(r"\bMIGRATION:\s*(.{10,})", re.IGNORECASE)
MIGRATION_WORD_RE = re.compile(
    r"\b(migrat\w*|replace\w*|switch\w*|rename\w*|remove\w*|instead|upgrade\w*|use\s+\S+)\b",
    re.IGNORECASE,
)


@dataclass
class CommitEntry:
    index: int
    subject: str
    body: str = ""
    footer: str = ""
    migration: str = ""
    commit_hash: str = ""
    commit_type: Optional[str] = None
    scope: Optional[str] = None
    description: str = ""
    is_conventional: bool = False
    is_breaking: bool = False
    has_migration_note: bool = False


@dataclass
class Finding:
    rule_id: str
    severity: str
    category: str
    message: str
    subject: str = ""
    line: int = 0
    remediation: str = ""


def parse_semver(value: str) -> Optional[Tuple[int, int, int]]:
    match = SEMVER_RE.match(value.strip())
    if not match:
        return None
    return (int(match.group("major")), int(match.group("minor")), int(match.group("patch")))


def normalize_version(value: str) -> str:
    cleaned = value.strip()
    if cleaned.startswith("v") and parse_semver(cleaned):
        return cleaned[1:]
    return cleaned


def bump_semver(current: str, bump: str) -> str:
    parsed = parse_semver(current)
    if parsed is None:
        parsed = (0, 1, 0)
    major, minor, patch = parsed
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    if bump == "patch":
        return f"{major}.{minor}.{patch + 1}"
    return f"{major}.{minor}.{patch}"


def read_manifest_version(path: Path) -> Tuple[Optional[str], Optional[str]]:
    """Extract version from package.json or pyproject.toml."""
    if not path.is_file():
        return None, f"Manifest file not found: {path}"
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    name = path.name.lower()

    if name == "package.json" or suffix == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            return None, f"Invalid JSON in manifest {path.name}: {exc}"
        version = data.get("version")
        if isinstance(version, str) and version.strip():
            return normalize_version(version), None
        return None, f"No 'version' field found in {path.name}"

    if name == "pyproject.toml" or suffix == ".toml":
        in_version_section = False
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip().lower()
                in_version_section = section in ("project", "tool.poetry")
                continue
            if in_version_section:
                match = re.match(r'^version\s*=\s*["\']([^"\']+)["\']', line)
                if match:
                    return normalize_version(match.group(1)), None
        return None, f"No [project]/[tool.poetry] version found in {path.name}"

    return None, f"Unsupported manifest type: {path.name}"


def read_changelog_versions(path: Path) -> Tuple[List[str], Optional[str]]:
    """Return SemVer headings from a changelog file in appearance order."""
    if not path.is_file():
        return [], f"Changelog file not found: {path}"
    text = path.read_text(encoding="utf-8")
    versions = [normalize_version(m.group("ver")) for m in CHANGELOG_HEADING_RE.finditer(text)]
    return versions, None


def _parse_single_commit(
    index: int,
    subject: str,
    body: str = "",
    footer: str = "",
    migration: str = "",
    commit_hash: str = "",
) -> CommitEntry:
    clean_subject = subject.strip()
    entry = CommitEntry(
        index=index,
        subject=clean_subject,
        body=body.strip(),
        footer=footer.strip(),
        migration=migration.strip(),
        commit_hash=commit_hash.strip(),
    )

    match = CONVENTIONAL_RE.match(clean_subject)
    if match:
        entry.is_conventional = True
        entry.commit_type = match.group("type")
        entry.scope = match.group("scope")
        entry.description = match.group("desc").strip()
        if match.group("bang") == "!":
            entry.is_breaking = True
    else:
        entry.description = clean_subject

    combined = "\n".join(part for part in (clean_subject, entry.body, entry.footer, entry.migration) if part)
    if BREAKING_TAG_RE.search(combined):
        entry.is_breaking = True

    if entry.is_breaking:
        if len(entry.migration) >= 10:
            entry.has_migration_note = True
        elif BREAKING_NOTE_RE.search(combined) or MIGRATION_NOTE_RE.search(combined):
            entry.has_migration_note = True
        elif entry.body and MIGRATION_WORD_RE.search(entry.body):
            entry.has_migration_note = True

    return entry


def load_commits(path: Path) -> List[CommitEntry]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        items: Any = data.get("commits", []) if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise ValueError("JSON commit file must be a list or an object with a 'commits' list.")
        commits: List[CommitEntry] = []
        for idx, item in enumerate(items, start=1):
            if isinstance(item, str):
                subj = HASH_PREFIX_RE.sub("", item.strip())
                if subj:
                    commits.append(_parse_single_commit(idx, subj))
            elif isinstance(item, dict):
                raw_subject = str(
                    item.get("subject")
                    or item.get("title")
                    or item.get("message")
                    or ""
                )
                lines = raw_subject.splitlines()
                subject = lines[0].strip() if lines else ""
                extra_body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
                body = "\n".join(p for p in (str(item.get("body") or "").strip(), extra_body) if p)
                footer = str(item.get("footer") or "")
                migration = str(item.get("migration") or "")
                commit_hash = str(item.get("hash") or item.get("sha") or "")
                if subject:
                    commits.append(
                        _parse_single_commit(idx, subject, body, footer, migration, commit_hash)
                    )
        return commits

    commits = []
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        stripped = BULLET_PREFIX_RE.sub("", stripped)
        commit_hash = ""
        hash_match = HASH_PREFIX_RE.match(stripped)
        if hash_match:
            commit_hash = hash_match.group(0).strip()
            stripped = stripped[hash_match.end():].strip()
        if stripped:
            commits.append(_parse_single_commit(line_no, stripped, commit_hash=commit_hash))
    return commits


def compute_bump(commits: Sequence[CommitEntry]) -> str:
    if any(c.is_breaking for c in commits):
        return "major"
    if any(c.commit_type == "feat" for c in commits):
        return "minor"
    if any(c.commit_type in ("fix", "perf", "refactor") for c in commits):
        return "patch"
    return "none"


def generate_draft_changelog(commits: Sequence[CommitEntry], next_version: str, release_date: str) -> str:
    lines = [f"## [{next_version}] - {release_date}"]
    if not commits:
        lines.append("")
        lines.append("_No commits found for this release._")
        return "\n".join(lines)

    buckets: Dict[str, List[str]] = {}
    for commit in commits:
        scope_prefix = f"**{commit.scope}:** " if commit.scope else ""
        text = commit.description if commit.is_conventional else commit.subject
        entry_line = f"- {scope_prefix}{text}"
        if commit.is_breaking:
            note = f" (migration: {commit.migration})" if commit.migration else ""
            buckets.setdefault("Breaking Changes", []).append(f"{entry_line}{note}")

        if commit.commit_type in ("build", "ci"):
            heading = "Build & CI"
        elif commit.commit_type == "feat":
            heading = "Features"
        elif commit.commit_type == "fix":
            heading = "Bug Fixes"
        elif commit.commit_type == "perf":
            heading = "Performance"
        elif commit.commit_type == "refactor":
            heading = "Refactoring"
        elif commit.commit_type == "docs":
            heading = "Documentation"
        elif commit.commit_type == "test":
            heading = "Tests"
        elif commit.commit_type == "chore":
            heading = "Chores"
        elif commit.commit_type == "style":
            heading = "Style"
        else:
            heading = "Other"

        buckets.setdefault(heading, []).append(entry_line)

    seen_headings: List[str] = []
    for _, heading in SECTION_ORDER:
        if heading in buckets and heading not in seen_headings:
            seen_headings.append(heading)
            lines.append("")
            lines.append(f"### {heading}")
            lines.extend(buckets[heading])

    return "\n".join(lines)


def _is_vague_message(text: str) -> bool:
    normalized = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
    if not normalized:
        return True
    if len(normalized) < 10:
        return True
    tokens = normalized.split()
    if len(tokens) == 1 and tokens[0] in VAGUE_MESSAGES:
        return True
    return False


def audit_release(
    commits_path: Path,
    current_version: Optional[str] = None,
    manifest_path: Optional[Path] = None,
    changelog_path: Optional[Path] = None,
    release_date: Optional[str] = None,
) -> Dict[str, Any]:
    commits = load_commits(commits_path)
    findings: List[Finding] = []

    manifest_version: Optional[str] = None
    manifest_error: Optional[str] = None
    if manifest_path is not None:
        manifest_version, manifest_error = read_manifest_version(manifest_path)

    changelog_versions: List[str] = []
    changelog_error: Optional[str] = None
    if changelog_path is not None:
        changelog_versions, changelog_error = read_changelog_versions(changelog_path)

    latest_changelog_version = changelog_versions[0] if changelog_versions else None

    effective_current = (
        normalize_version(current_version)
        if current_version
        else manifest_version
        or latest_changelog_version
        or "0.1.0"
    )

    bump = compute_bump(commits)
    next_version = bump_semver(effective_current, bump)
    effective_date = release_date or date.today().isoformat()

    # RCG-007: Empty commit batch
    if not commits:
        findings.append(
            Finding(
                rule_id="RCG-007",
                severity="HIGH",
                category="Batch",
                message="Empty commit batch: no commits found to include in release.",
                remediation="Verify the commit range or commit log input file before cutting a release.",
            )
        )

    seen_subjects: Dict[str, int] = {}
    for commit in commits:
        subj = commit.subject

        # RCG-001: Invalid non-conventional commit subject
        if not commit.is_conventional:
            findings.append(
                Finding(
                    rule_id="RCG-001",
                    severity="HIGH",
                    category="Format",
                    message=f"Commit subject does not follow Conventional Commits format: '{subj}'.",
                    subject=subj,
                    line=commit.index,
                    remediation="Rewrite as <type>(<scope>): <description> using a standard commit type.",
                )
            )
        else:
            # RCG-010: Missing scope warning (INFO)
            if not commit.scope:
                findings.append(
                    Finding(
                        rule_id="RCG-010",
                        severity="INFO",
                        category="Scope",
                        message=f"Conventional commit is missing an optional scope: '{subj}'.",
                        subject=subj,
                        line=commit.index,
                        remediation="Add a concise module scope such as feat(auth): or fix(cli):.",
                    )
                )

            # RCG-006: Uppercase description start or trailing period
            desc = commit.description
            style_issues: List[str] = []
            if desc and desc[0].isupper():
                style_issues.append("starts with an uppercase letter")
            if desc.endswith("."):
                style_issues.append("ends with a trailing period")
            if style_issues:
                findings.append(
                    Finding(
                        rule_id="RCG-006",
                        severity="LOW",
                        category="Style",
                        message=f"Commit description {' and '.join(style_issues)}: '{subj}'.",
                        subject=subj,
                        line=commit.index,
                        remediation="Use a lowercase imperative description without a trailing period.",
                    )
                )

        # RCG-002: Breaking change without migration note
        if commit.is_breaking and not commit.has_migration_note:
            findings.append(
                Finding(
                    rule_id="RCG-002",
                    severity="CRITICAL",
                    category="Breaking",
                    message=f"Breaking change is missing a migration note: '{subj}'.",
                    subject=subj,
                    line=commit.index,
                    remediation="Add a 'BREAKING CHANGE: <steps>' footer explaining how users migrate.",
                )
            )

        # RCG-005: Overly short or vague commit message
        check_target = commit.description if commit.is_conventional else subj
        if _is_vague_message(check_target):
            findings.append(
                Finding(
                    rule_id="RCG-005",
                    severity="MEDIUM",
                    category="Clarity",
                    message=f"Commit message is too short or vague: '{subj}'.",
                    subject=subj,
                    line=commit.index,
                    remediation="Replace with a specific description (>= 10 characters) of what changed.",
                )
            )

        # RCG-008: Duplicate commit subject
        norm_subj = subj.lower().strip()
        if norm_subj in seen_subjects:
            findings.append(
                Finding(
                    rule_id="RCG-008",
                    severity="MEDIUM",
                    category="Dedupe",
                    message=f"Duplicate commit subject (first seen at line {seen_subjects[norm_subj]}): '{subj}'.",
                    subject=subj,
                    line=commit.index,
                    remediation="Squash or rewrite duplicate commit messages before release.",
                )
            )
        else:
            seen_subjects[norm_subj] = commit.index

        # RCG-009: Subject exceeding 72 characters
        if len(subj) > 72:
            findings.append(
                Finding(
                    rule_id="RCG-009",
                    severity="LOW",
                    category="Length",
                    message=f"Commit subject is {len(subj)} characters (max 72): '{subj}'.",
                    subject=subj,
                    line=commit.index,
                    remediation="Shorten subject to 72 characters or fewer; move details to the commit body.",
                )
            )

    # RCG-003: Version drift between manifest, --current-version, and changelog
    drift_reasons: List[str] = []
    if manifest_error:
        drift_reasons.append(manifest_error)
    elif manifest_version and current_version and manifest_version != normalize_version(current_version):
        drift_reasons.append(
            f"manifest ({manifest_version}) != --current-version ({normalize_version(current_version)})"
        )

    if changelog_error:
        drift_reasons.append(changelog_error)
    elif latest_changelog_version:
        if latest_changelog_version not in (effective_current, next_version):
            drift_reasons.append(
                f"changelog latest ({latest_changelog_version}) != current ({effective_current})"
            )

    if drift_reasons:
        findings.append(
            Finding(
                rule_id="RCG-003",
                severity="HIGH",
                category="Versioning",
                message="Version drift detected: " + "; ".join(drift_reasons) + ".",
                remediation="Synchronize version across manifest, --current-version, and CHANGELOG.md.",
            )
        )

    # RCG-004: Missing CHANGELOG.md entry for next version
    if changelog_path is not None and not changelog_error and bump != "none":
        if next_version not in changelog_versions:
            findings.append(
                Finding(
                    rule_id="RCG-004",
                    severity="MEDIUM",
                    category="Changelog",
                    message=f"CHANGELOG.md is missing an entry for next version {next_version}.",
                    remediation=f"Add the generated '## [{next_version}] - {effective_date}' block to CHANGELOG.md.",
                )
            )

    counts = {sev: 0 for sev in SEVERITY_ORDER}
    penalty = 0
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
        penalty += SEVERITY_WEIGHTS.get(f.severity, 0)

    score = max(0, 100 - penalty)
    draft_changelog = generate_draft_changelog(commits, next_version, effective_date)

    return {
        "tool": "release-changelog-guard",
        "vendor": "YouraLabs",
        "input_file": str(commits_path),
        "commit_count": len(commits),
        "conventional_count": sum(1 for c in commits if c.is_conventional),
        "breaking_count": sum(1 for c in commits if c.is_breaking),
        "current_version": effective_current,
        "manifest_version": manifest_version,
        "changelog_latest_version": latest_changelog_version,
        "semver_bump": bump,
        "next_version": next_version,
        "release_date": effective_date,
        "score": score,
        "severity_counts": counts,
        "finding_count": len(findings),
        "findings": [asdict(f) for f in findings],
        "draft_changelog": draft_changelog,
    }


def _should_fail(report: Dict[str, Any], fail_on: Optional[str]) -> bool:
    if not fail_on:
        return False
    threshold = fail_on.upper()
    if threshold not in SEVERITY_ORDER:
        return False
    cutoff = SEVERITY_ORDER.index(threshold)
    counts = report["severity_counts"]
    return any(counts.get(sev, 0) > 0 for sev in SEVERITY_ORDER[: cutoff + 1])


def render_text(report: Dict[str, Any]) -> str:
    counts = report["severity_counts"]
    lines = [
        "Release Changelog Guard (YouraLabs)",
        f"Score: {report['score']}/100 | Commits: {report['commit_count']} | Conventional: {report['conventional_count']}",
        f"Version: {report['current_version']} -> {report['next_version']} (bump: {report['semver_bump']})",
        (
            "Findings: "
            f"CRITICAL={counts['CRITICAL']} HIGH={counts['HIGH']} "
            f"MEDIUM={counts['MEDIUM']} LOW={counts['LOW']} INFO={counts['INFO']}"
        ),
    ]
    if report["findings"]:
        lines.append("")
        lines.append("Issues:")
        for f in report["findings"]:
            loc = f"L{f['line']} " if f["line"] else ""
            lines.append(f"- [{f['severity']}] {f['rule_id']} {loc}{f['message']}")
    else:
        lines.append("")
        lines.append("No issues found. Release batch is clean.")

    lines.append("")
    lines.append("Draft Changelog:")
    lines.append(report["draft_changelog"])
    return "\n".join(lines) + "\n"


def render_markdown(report: Dict[str, Any]) -> str:
    counts = report["severity_counts"]
    lines = [
        "# Release Changelog Guard Report",
        "",
        f"- **Score:** `{report['score']}/100`",
        f"- **Commits Scanned:** `{report['commit_count']}` (`{report['conventional_count']}` conventional, `{report['breaking_count']}` breaking)",
        f"- **Current Version:** `{report['current_version']}`",
        f"- **SemVer Bump:** `{report['semver_bump']}`",
        f"- **Next Version:** `{report['next_version']}`",
        (
            f"- **Severity Counts:** CRITICAL=`{counts['CRITICAL']}` | HIGH=`{counts['HIGH']}` | "
            f"MEDIUM=`{counts['MEDIUM']}` | LOW=`{counts['LOW']}` | INFO=`{counts['INFO']}`"
        ),
        "",
        "## Findings",
        "",
    ]
    if report["findings"]:
        lines.append("| Rule | Severity | Line | Message | Remediation |")
        lines.append("| --- | --- | --- | --- | --- |")
        for f in report["findings"]:
            line_ref = str(f["line"]) if f["line"] else "-"
            msg = f["message"].replace("|", "\\|")
            rem = f["remediation"].replace("|", "\\|")
            lines.append(f"| `{f['rule_id']}` | `{f['severity']}` | {line_ref} | {msg} | {rem} |")
    else:
        lines.append("No release hygiene issues detected.")

    lines.extend(
        [
            "",
            "## Draft Changelog",
            "",
            "```markdown",
            report["draft_changelog"],
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def render_html(report: Dict[str, Any]) -> str:
    esc = html.escape
    counts = report["severity_counts"]
    score = report["score"]
    score_color = "#15803d" if score >= 85 else "#b45309" if score >= 60 else "#b91c1c"

    rows_html = []
    if report["findings"]:
        for f in report["findings"]:
            sev = f["severity"]
            badge_bg = {
                "CRITICAL": "#fee2e2",
                "HIGH": "#ffedd5",
                "MEDIUM": "#fef9c3",
                "LOW": "#e0f2fe",
                "INFO": "#f1f5f9",
            }.get(sev, "#f1f5f9")
            badge_fg = {
                "CRITICAL": "#991b1b",
                "HIGH": "#9a3412",
                "MEDIUM": "#854d0e",
                "LOW": "#075985",
                "INFO": "#334155",
            }.get(sev, "#334155")
            line_ref = str(f["line"]) if f["line"] else "-"
            rows_html.append(
                "<tr>"
                f"<td><code>{esc(f['rule_id'])}</code></td>"
                f"<td><span class='badge' style='background:{badge_bg};color:{badge_fg}'>{esc(sev)}</span></td>"
                f"<td>{esc(line_ref)}</td>"
                f"<td>{esc(f['message'])}</td>"
                f"<td>{esc(f['remediation'])}</td>"
                "</tr>"
            )
    else:
        rows_html.append(
            "<tr><td colspan='5' class='empty'>No release hygiene issues detected. Ready to release.</td></tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Release Changelog Guard Report</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 24px; }}
  .wrap {{ max-width: 1040px; margin: 0 auto; }}
  .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 20px; margin-bottom: 18px; }}
  h1 {{ margin: 0 0 6px; font-size: 22px; }}
  h2 {{ margin: 0 0 12px; font-size: 16px; color: #1e293b; }}
  .sub {{ color: #475569; font-size: 13px; margin: 0; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-top: 16px; }}
  .stat {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; }}
  .stat-label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: #64748b; }}
  .stat-value {{ font-size: 22px; font-weight: 700; margin-top: 4px; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; font-size: 12px; }}
  .pill {{ padding: 4px 10px; border-radius: 999px; background: #f1f5f9; color: #334155; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
  th {{ background: #f8fafc; color: #475569; font-weight: 600; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
  .empty {{ text-align: center; color: #15803d; padding: 18px; font-weight: 600; }}
  pre {{ background: #f1f5f9; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; overflow-x: auto; font-size: 13px; line-height: 1.5; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1>Release Changelog Guard</h1>
    <p class="sub">YouraLabs Offline Release Readiness Dashboard - {esc(report['release_date'])}</p>
    <div class="grid">
      <div class="stat">
        <div class="stat-label">Readiness Score</div>
        <div class="stat-value" style="color:{score_color}">{score}/100</div>
      </div>
      <div class="stat">
        <div class="stat-label">Version Transition</div>
        <div class="stat-value">{esc(report['current_version'])} -&gt; {esc(report['next_version'])}</div>
      </div>
      <div class="stat">
        <div class="stat-label">SemVer Bump</div>
        <div class="stat-value">{esc(report['semver_bump'].upper())}</div>
      </div>
      <div class="stat">
        <div class="stat-label">Commits Scanned</div>
        <div class="stat-value">{report['commit_count']}</div>
      </div>
    </div>
    <div class="pills">
      <span class="pill">CRITICAL: {counts['CRITICAL']}</span>
      <span class="pill">HIGH: {counts['HIGH']}</span>
      <span class="pill">MEDIUM: {counts['MEDIUM']}</span>
      <span class="pill">LOW: {counts['LOW']}</span>
      <span class="pill">INFO: {counts['INFO']}</span>
    </div>
  </div>

  <div class="card">
    <h2>Findings ({report['finding_count']})</h2>
    <table>
      <thead>
        <tr><th>Rule</th><th>Severity</th><th>Line</th><th>Message</th><th>Remediation</th></tr>
      </thead>
      <tbody>
        {''.join(rows_html)}
      </tbody>
    </table>
  </div>

  <div class="card">
    <h2>Draft Changelog</h2>
    <pre>{esc(report['draft_changelog'])}</pre>
  </div>
</div>
</body>
</html>
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit commit logs, CHANGELOG.md, and manifests for release readiness."
    )
    parser.add_argument("commits", help="Path to commit log file (.txt, .md, or .json).")
    parser.add_argument(
        "--current-version",
        dest="current_version",
        default=None,
        help="Current baseline SemVer (e.g., 1.2.0).",
    )
    parser.add_argument(
        "--manifest",
        default=None,
        help="Optional path to package.json or pyproject.toml for version-drift checks.",
    )
    parser.add_argument(
        "--changelog",
        default=None,
        help="Optional path to CHANGELOG.md for drift and missing-entry checks.",
    )
    parser.add_argument(
        "--date",
        dest="release_date",
        default=None,
        help="Optional ISO release date (YYYY-MM-DD) for draft changelog header.",
    )
    parser.add_argument(
        "--format",
        choices=("text", "md", "json", "html"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Write report to a UTF-8 file instead of stdout.",
    )
    parser.add_argument(
        "--fail-on",
        dest="fail_on",
        choices=("critical", "high", "medium", "low", "info"),
        default=None,
        help="Exit with code 1 if any finding meets or exceeds this severity.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    commits_path = Path(args.commits)
    if not commits_path.is_file():
        print(f"Error: commit log file not found: {commits_path}", file=sys.stderr)
        return 2

    manifest_path = Path(args.manifest) if args.manifest else None
    changelog_path = Path(args.changelog) if args.changelog else None

    try:
        report = audit_release(
            commits_path=commits_path,
            current_version=args.current_version,
            manifest_path=manifest_path,
            changelog_path=changelog_path,
            release_date=args.release_date,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        output = json.dumps(report, indent=2) + "\n"
    elif args.format == "md":
        output = render_markdown(report)
    elif args.format == "html":
        output = render_html(report)
    else:
        output = render_text(report)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)

    return 1 if _should_fail(report, args.fail_on) else 0


if __name__ == "__main__":
    raise SystemExit(main())

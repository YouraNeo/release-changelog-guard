---
name: release-changelog-guard
description: >-
  Audit commit logs, CHANGELOG.md, and manifest versions (package.json or
  pyproject.toml) for Conventional Commits compliance, breaking changes without
  migration notes, SemVer drift, and release readiness. Computes the next SemVer
  bump and generates a clean draft changelog block using a zero-dependency local
  Python scanner.
license: MIT
author: YouraLabs
version: 1.0.0
compatibility:
  - claude-code
  - antigravity
  - cursor
  - codex-cli
  - gemini-cli
  - deepseek
network_access: none
---

# Release Changelog Guard (`YouraLabs`)

Offline, zero-dependency release hygiene & Conventional Commits auditor.
Runs locally with Python 3.9+ standard library only - **zero external API hosts**,
**zero installs**, and **zero network calls**.

## When to Activate

- Preparing a tagged release, version bump, or `CHANGELOG.md` update.
- Auditing commit history (`.txt`, `.md`, or `.json`) before merging a release PR.
- Detecting version drift between `package.json` / `pyproject.toml`, `--current-version`, and `CHANGELOG.md`.
- Generating a clean, grouped draft changelog block and verifying breaking-change migration notes.

## Core Workflow

1. **Run the deterministic release auditor first:**
   ```bash
   python scripts/audit_release.py <commits-file> --current-version 1.2.0 --format md
   ```
   Options:
   - `--current-version <x.y.z>` (baseline SemVer for next-version calculation)
   - `--manifest <path>` (`package.json` or `pyproject.toml` for version-drift check)
   - `--changelog <path>` (`CHANGELOG.md` for drift and missing-entry checks)
   - `--format text` (compact terminal summary, default)
   - `--format md` (structured Markdown audit report + draft changelog)
   - `--format json` (machine-readable output for agents and CI)
   - `--format html --out release-report.html` (offline light-mode HTML dashboard)
   - `--out <file>` (write report to a UTF-8 file instead of stdout)
   - `--fail-on critical|high|medium|low|info` (exits `1` when threshold met)

2. **Remediate strictly by severity (`CRITICAL` -> `HIGH` -> `MEDIUM` -> `LOW` -> `INFO`):**
   - Load `references/conventional-commits.md` for commit types, scopes, breaking-change rules, and the SemVer bump matrix.
   - Load `references/release-checklist.md` for pre-tag verification, version syncing, and draft changelog editing steps.

3. **Re-run the auditor to confirm readiness:**
   ```bash
   python scripts/audit_release.py <commits-file> --manifest package.json --changelog CHANGELOG.md --fail-on high
   ```
   Report before/after Release Readiness Score (`0-100`), computed SemVer bump, next version, and resolved rules.

## Rule Coverage (`RCG-001` - `RCG-010`)

| Rule | Severity | Category | Check |
| --- | --- | --- | --- |
| `RCG-001` | HIGH | Format | Invalid non-conventional commit subject |
| `RCG-002` | CRITICAL | Breaking | Breaking change (`!:` or `BREAKING CHANGE`) without migration note |
| `RCG-003` | HIGH | Versioning | Version drift between manifest, `--current-version`, and changelog |
| `RCG-004` | MEDIUM | Changelog | Missing `CHANGELOG.md` entry for the computed next version |
| `RCG-005` | MEDIUM | Clarity | Overly short or vague commit message (e.g., `wip`, `fix`, `update`) |
| `RCG-006` | LOW | Style | Uppercase description start or trailing period in subject |
| `RCG-007` | HIGH | Batch | Empty commit batch (no commits to release) |
| `RCG-008` | MEDIUM | Dedupe | Duplicate commit subject in the same release batch |
| `RCG-009` | LOW | Length | Commit subject exceeding 72 characters |
| `RCG-010` | INFO | Scope | Missing optional `(scope)` on a conventional commit |

## Security & Portability Guarantee

- **Zero network access:** Python 3.9+ stdlib only (`re`, `json`, `html`, `pathlib`, `argparse`, `dataclasses`).
- **UTF-8 & CRLF safe:** Works identically on Windows PowerShell, macOS, and Linux.
- **100% YouraLabs-Original Edition:** MIT License - Copyright (c) 2026 YouraLabs.

# Changelog (YouraLabs Edition)

All notable changes to `release-changelog-guard` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-27

### Added
- Initial YouraLabs-original clean-slate release of `release-changelog-guard`.
- Zero-dependency Python 3.9+ auditor (`scripts/audit_release.py`) with Conventional Commits parsing, breaking-change detection, automatic SemVer bump calculation, manifest/changelog version-drift checks, and draft changelog generation.
- Rule coverage `RCG-001` through `RCG-010` with `0-100` Release Readiness Score.
- Four output formats: `text`, `md`, `json`, and self-contained offline light-mode `html` dashboard.
- Reference guides: `references/conventional-commits.md` and `references/release-checklist.md`.
- Sample fixtures (`assets/sample_messy_commits.txt`, `assets/sample_clean_commits.json`) and unit test suite (`tests/test_audit_release.py`).

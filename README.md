# Release Changelog Guard

100% YouraLabs-original, offline, zero-dependency skill that audits commit logs,
`CHANGELOG.md`, and manifest versions (`package.json` / `pyproject.toml`) before release.

## Features

- **Conventional Commits parser:** Supports `feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `chore`, `ci`, `build`, and `style`.
- **Automatic SemVer calculation:** Detects breaking changes (`!:` or `BREAKING CHANGE`), features, and fixes to compute the next `major`, `minor`, or `patch` version.
- **Version-drift detection:** Cross-checks `--current-version`, `--manifest` (`package.json` or `pyproject.toml`), and the latest heading in `--changelog`.
- **Draft changelog generator:** Outputs a clean Keep-a-Changelog Markdown block grouped by section.
- **10 release hygiene rules (`RCG-001` - `RCG-010`):** Scores every release `0-100`.
- **4 output formats:** `text`, `md`, `json`, and self-contained offline light-mode `html`.
- **CI-ready:** Supports `--out` and `--fail-on critical|high|medium|low|info`.

## Quick Start

```bash
# Audit a messy commit log
python scripts/audit_release.py assets/sample_messy_commits.txt --current-version 1.2.0 --format text

# Audit a clean commit batch (scores 100/100)
python scripts/audit_release.py assets/sample_clean_commits.json --current-version 1.2.0 --format md

# Generate offline HTML dashboard
python scripts/audit_release.py assets/sample_messy_commits.txt --current-version 1.2.0 --format html --out release-report.html

# Enforce release gate in CI
python scripts/audit_release.py assets/sample_messy_commits.txt --current-version 1.2.0 --fail-on high
```

## Input Formats

- **`.txt` / `.md`:** One commit per line (blank lines and `#` comment lines ignored; optional `- ` or `* ` bullet prefixes stripped; optional leading 7-40 char commit hash stripped).
- **`.json`:** Either a JSON array of commit strings/objects (`{"subject": "...", "body": "...", "hash": "..."}`) or an object containing a `"commits"` array.

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT License - Copyright (c) 2026 YouraLabs.

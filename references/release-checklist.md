# Pre-Release Checklist

Use this checklist after running `scripts/audit_release.py` and before cutting a release tag.

## 1. Commit Hygiene

- [ ] No empty release batch (`RCG-007`).
- [ ] Every commit follows `<type>(<scope>): <description>` (`RCG-001`).
- [ ] No vague or single-word subjects (`RCG-005`).
- [ ] No duplicate commit subjects (`RCG-008`).
- [ ] Subjects are 72 characters or fewer, lowercase description, no trailing period (`RCG-006`, `RCG-009`).

## 2. Breaking Changes

- [ ] Every breaking change uses `!:` or a `BREAKING CHANGE:` footer.
- [ ] Every breaking change includes a concrete migration note (`RCG-002`) with upgrade steps.
- [ ] Deprecation timelines and affected APIs or config keys are explicitly named.

## 3. Version Synchronization

- [ ] `--current-version` matches the manifest version in `package.json` or `pyproject.toml` (`RCG-003`).
- [ ] Latest heading in `CHANGELOG.md` matches the current version before bumping, or matches the target version after bumping.
- [ ] Manifest version is updated to the computed next SemVer version before tagging.

## 4. Changelog Update

- [ ] Draft changelog block from `audit_release.py` is reviewed and copied into `CHANGELOG.md` (`RCG-004`).
- [ ] Entries are grouped under clear headings (Breaking Changes, Features, Bug Fixes, Performance, Refactoring, Documentation, etc.).
- [ ] Release date uses ISO format (`YYYY-MM-DD`).

## 5. Final Gate

- [ ] Re-run: `python scripts/audit_release.py <commits> --manifest <manifest> --changelog CHANGELOG.md --fail-on high`.
- [ ] Run automated test suite and build checks.
- [ ] Tag release (`git tag -a vX.Y.Z -m "Release vX.Y.Z"`) and push tag only after all checks pass.

"""Unit tests for release-changelog-guard (scripts/audit_release.py)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import audit_release  # noqa: E402


class TestAuditRelease(unittest.TestCase):
    def _write_temp(self, directory: Path, name: str, content: str) -> Path:
        path = directory / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_clean_baseline_scores_100_with_zero_flags(self) -> None:
        clean_path = SKILL_ROOT / "assets" / "sample_clean_commits.json"
        report = audit_release.audit_release(clean_path, current_version="1.2.0", release_date="2026-12-27")
        self.assertEqual(report["score"], 100)
        self.assertEqual(report["finding_count"], 0)
        self.assertEqual(report["semver_bump"], "minor")
        self.assertEqual(report["next_version"], "1.3.0")
        self.assertIn("## [1.3.0] - 2026-12-27", report["draft_changelog"])
        self.assertIn("### Features", report["draft_changelog"])
        self.assertIn("### Bug Fixes", report["draft_changelog"])
        self.assertIn("### Performance", report["draft_changelog"])
        self.assertIn("### Documentation", report["draft_changelog"])

    def test_semver_bumps_major_minor_patch_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            major_file = self._write_temp(
                root,
                "major.json",
                json.dumps(
                    [
                        {
                            "subject": "feat(api)!: remove legacy token endpoint",
                            "body": "BREAKING CHANGE: Migrate all clients to /oauth/token instead.",
                        }
                    ]
                ),
            )
            minor_file = self._write_temp(root, "minor.txt", "feat(ui): add dark contrast toggle\n")
            patch_file = self._write_temp(root, "patch.txt", "fix(cli): handle empty input path\n")
            none_file = self._write_temp(root, "none.txt", "docs(readme): update install instructions\n")

            major_report = audit_release.audit_release(major_file, current_version="1.2.3")
            self.assertEqual(major_report["semver_bump"], "major")
            self.assertEqual(major_report["next_version"], "2.0.0")
            self.assertEqual(major_report["score"], 100)

            minor_report = audit_release.audit_release(minor_file, current_version="1.2.3")
            self.assertEqual(minor_report["semver_bump"], "minor")
            self.assertEqual(minor_report["next_version"], "1.3.0")

            patch_report = audit_release.audit_release(patch_file, current_version="1.2.3")
            self.assertEqual(patch_report["semver_bump"], "patch")
            self.assertEqual(patch_report["next_version"], "1.2.4")

            none_report = audit_release.audit_release(none_file, current_version="1.2.3")
            self.assertEqual(none_report["semver_bump"], "none")
            self.assertEqual(none_report["next_version"], "1.2.3")

    def test_all_rules_detected(self) -> None:
        messy_path = SKILL_ROOT / "assets" / "sample_messy_commits.txt"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self._write_temp(root, "package.json", json.dumps({"name": "demo", "version": "1.1.0"}))
            changelog = self._write_temp(root, "CHANGELOG.md", "# Changelog\n\n## [1.0.0] - 2026-01-01\n- initial\n")
            report = audit_release.audit_release(
                messy_path,
                current_version="1.2.0",
                manifest_path=manifest,
                changelog_path=changelog,
                release_date="2026-12-27",
            )
            rule_ids = {f["rule_id"] for f in report["findings"]}
            for expected in (
                "RCG-001",
                "RCG-002",
                "RCG-003",
                "RCG-004",
                "RCG-005",
                "RCG-006",
                "RCG-008",
                "RCG-009",
                "RCG-010",
            ):
                self.assertIn(expected, rule_ids, f"Missing expected rule {expected}")

            self.assertEqual(report["semver_bump"], "major")
            self.assertEqual(report["next_version"], "2.0.0")
            self.assertLess(report["score"], 50)

            empty_file = self._write_temp(root, "empty.txt", "# only comments\n\n")
            empty_report = audit_release.audit_release(empty_file, current_version="1.0.0")
            empty_ids = {f["rule_id"] for f in empty_report["findings"]}
            self.assertIn("RCG-007", empty_ids)

    def test_pyproject_version_drift_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            commits = self._write_temp(root, "commits.txt", "fix(core): guard against null config values\n")
            pyproject = self._write_temp(
                root,
                "pyproject.toml",
                '[project]\nname = "demo"\nversion = "2.4.1"\n',
            )
            drift_report = audit_release.audit_release(
                commits,
                current_version="2.4.0",
                manifest_path=pyproject,
            )
            self.assertEqual(drift_report["manifest_version"], "2.4.1")
            self.assertIn("RCG-003", {f["rule_id"] for f in drift_report["findings"]})

            synced_report = audit_release.audit_release(
                commits,
                current_version="2.4.1",
                manifest_path=pyproject,
            )
            self.assertNotIn("RCG-003", {f["rule_id"] for f in synced_report["findings"]})

    def test_output_formats_and_fail_on(self) -> None:
        messy_path = SKILL_ROOT / "assets" / "sample_messy_commits.txt"
        clean_path = SKILL_ROOT / "assets" / "sample_clean_commits.json"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            for fmt in ("text", "md", "json", "html"):
                out_file = root / f"report.{fmt}"
                rc = audit_release.main(
                    [str(messy_path), "--current-version", "1.2.0", "--format", fmt, "--out", str(out_file)]
                )
                self.assertEqual(rc, 0)
                content = out_file.read_text(encoding="utf-8")
                self.assertTrue(len(content) > 100)
                if fmt == "json":
                    parsed = json.loads(content)
                    self.assertEqual(parsed["next_version"], "2.0.0")
                elif fmt == "html":
                    self.assertIn("<!DOCTYPE html>", content)
                    self.assertIn("Release Changelog Guard", content)
                    self.assertIn("Draft Changelog", content)
                elif fmt == "md":
                    self.assertIn("# Release Changelog Guard Report", content)
                    self.assertIn("## Draft Changelog", content)
                else:
                    self.assertIn("Release Changelog Guard (YouraLabs)", content)

            self.assertEqual(
                audit_release.main([str(messy_path), "--current-version", "1.2.0", "--fail-on", "critical"]),
                1,
            )
            self.assertEqual(
                audit_release.main([str(clean_path), "--current-version", "1.2.0", "--fail-on", "info"]),
                0,
            )


if __name__ == "__main__":
    unittest.main()

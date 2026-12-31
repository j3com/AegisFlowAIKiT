"""Public CLI and workflow checks in disposable generated projects."""
import hashlib
import json
import sys
import unittest

import test_governance as fixtures


class Handoff(unittest.TestCase):
    def setUp(self):
        self.g = fixtures.Governance()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()

    def check(self, *args, error=None):
        output = self.g.exec(sys.executable, "-B", "scripts/context_check.py", "--json",
                             *args, ok=error is None)
        result = json.loads(output)
        if error:
            self.assertIn(error, {i["code"] for i in result["issues"]})
        else:
            self.assertEqual(result["status"], "PASS")
        return result

    def test_conflicting_focus(self):
        self.g.file("TASK_INDEX.md", "|任务|状态|记录|\n|---|---|---|\n|KIT-60|待执行|记录|")
        task = "- [ ] KIT-60 核对\n"
        self.g.file("TASK_CONTEXT.md", task + "- [x] [KIT-60](CONTEXT.md) 完成\n")
        self.check(error="completed_focus")
        self.g.file("TASK_CONTEXT.md", task + "- [x] KIT-61 依赖 KIT-60\n"
                    "```markdown\n- [x] KIT-60 示例\n```\n")
        self.check()

    def test_strict_and_legacy(self):
        result = self.check("--strict", "--expect-phase", "source")
        self.assertEqual((result["tasks"], result["phase"]), (1, "source"))
        self.g.file("CONTEXT.md", "# v5\n")
        self.g.file("TASK_INDEX.md", "# 旧项目\n")
        self.g.file("TASK_CONTEXT.md", "- [ ] 核实命令\n")
        self.check()
        self.check("--strict", error="missing_focus_id")
        self.check("--expect-phase", "released", error="missing_phase")

    def test_phase_and_version(self):
        self.g.file("CONTEXT.md", "<!-- handoff-phase: candidate -->")
        self.check(error="missing_version")
        candidate = "<!-- handoff-phase: candidate -->\n<!-- project-version: 1.0.0 -->\n"
        self.g.file("CONTEXT.md", candidate)
        self.check("--expect-phase", "candidate", "--expect-version", "1.0.0")
        self.check("--expect-phase", "released", error="phase_mismatch")
        self.check("--expect-version", "2.0.0", error="version_mismatch")
        self.g.file("TASK_CONTEXT.md", "- [ ] TASK-1\n<!-- handoff-phase: released -->")
        self.check(error="misplaced_marker")

    def test_release_evidence(self):
        sha = "a" * 40
        doc = "<!-- project-version: 1.0.0 -->\n<!-- handoff-phase: released -->\n"
        self.g.file("CONTEXT.md", doc)
        self.check(error="missing_evidence")
        path = "docs/verification/published.md"
        self.g.file("CONTEXT.md", doc + f"<!-- release-evidence: {path} -->")
        self.check(error="missing_evidence")
        report = f"<!-- project-version: 1.0.0 -->\n<!-- release-commit: {sha} -->\n已发布\n"
        self.g.file(path, report)
        digest = hashlib.sha256((self.g.root/path).read_bytes()).hexdigest()
        self.check("--expect-commit", sha, "--expect-evidence-sha256", digest)
        self.check("--expect-commit", "b"*40, error="commit_mismatch")
        self.g.file(path, report + "改动")
        self.check("--expect-evidence-sha256", digest, error="evidence_mismatch")
        self.g.file(path, report.replace("1.0.0", "1.0.1"))
        self.check(error="version_mismatch")
        self.g.file(path, report + report)
        self.check(error="duplicate_marker")
        self.g.file(path, report.replace(sha, "0"*40))
        self.check(error="invalid_commit")

    def test_invalid_claims(self):
        for value in ("other", "", "RELEASED"):
            self.g.file("CONTEXT.md", f"<!-- handoff-phase: {value} -->")
            self.check(error="invalid_phase")
        source = "<!-- handoff-phase: source -->\n"
        self.g.file("CONTEXT.md", source + source)
        self.check(error="duplicate_marker")
        self.g.file("CONTEXT.md", source + "<!-- release-evidence: docs/verification/test.md -->")
        self.check(error="unexpected_evidence")
        self.g.file("CONTEXT.md", source)
        self.check("--expect-commit", "a" * 40, error="phase_mismatch")
        doc = "<!-- handoff-phase: released -->\n<!-- project-version: 1.0.0 -->\n"
        for path in ("../secret.md", "docs/verification/%2e%2e/test.md", "https://example.invalid",
                     "docs/verification/TEMPLATE.md", "docs/verification/x.md#bad", "docs/tasks/report.md"):
            self.g.file("CONTEXT.md", doc + f"<!-- release-evidence: {path} -->")
            result = self.check(error="unsafe_evidence")
            self.assertNotIn(path, json.dumps(result))

    def test_workflow_and_read_only(self):
        workflow = (self.g.root/".github/workflows/ci-quality-gate.yml").read_text(encoding="utf-8")
        step = "python -B scripts/context_check.py --strict --json"
        self.assertLess(workflow.index(step), workflow.index("scripts/ci_check.py --install"))
        self.g.file("CONTEXT.md", "<!-- handoff-phase: released -->\n<!-- project-version: 1.0.0 -->")
        before = self.g.exec("git", "status", "--porcelain")
        self.check("--strict", error="missing_evidence")
        self.assertEqual(self.g.exec("git", "status", "--porcelain"), before)

    def test_marker_and_focus_boundaries(self):
        self.g.file("TASK_CONTEXT.md", "- [ ] 还需检查 TASK-1 所依赖的工作")
        self.check("--strict", error="missing_focus_id")
        self.g.file("TASK_CONTEXT.md", "- [ ] [TASK-1](CONTEXT.md) 核对构建")
        self.check("--strict")
        self.g.file("CONTEXT.md", "````markdown\n```\n<!-- handoff-phase: released -->\n```\n````")
        self.check("--strict", error="missing_phase")
        self.g.file("CONTEXT.md", "<!-- handoff-phase: source -->\n<!-- project-version: 1.0.0")
        self.check(error="invalid_marker")

    def test_empty_and_fenced_evidence(self):
        doc = ("<!-- project-version: 1.0.0 -->\n<!-- handoff-phase: released -->\n"
               "<!-- release-evidence: docs/verification/release.md -->")
        self.g.file("CONTEXT.md", doc)
        markers = f"<!-- project-version: 1.0.0 -->\n<!-- release-commit: {'b' * 64} -->\n"
        self.g.file("docs/verification/release.md", markers + "# 标题\n")
        self.check(error="empty_evidence")
        self.g.file("docs/verification/release.md", "```\n" + markers + "```\n说明\n")
        self.check(error="invalid_commit")
        self.g.file("docs/verification/release.md", markers + "记录\n")
        self.check("--expect-commit", "b" * 64)

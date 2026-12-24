"""Exercise the generated CI entry point against local Git objects."""
import json
from pathlib import Path
import sys
import textwrap
import unittest

import test_profiles


class CIEvents(unittest.TestCase):
    def setUp(self):
        lab = self.lab = test_profiles.Profiles()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        lab.env.pop("GITHUB_ACTIONS", None)
        lab.kit("--stack", "general")
        lab.env["GITHUB_EVENT_PATH"] = str(lab.root.parent / "event.json")
        self.base = lab.commit("chore: initialize project")
        self.zero = "0" * len(self.base)

    def git(self, *args):
        return self.lab.cmd("git", *args).strip()

    def commit(self, msg):
        self.git("add", ".")
        self.git("commit", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def event(self, name, payload, ok=True):
        self.lab.env["GITHUB_EVENT_NAME"] = name
        Path(self.lab.env["GITHUB_EVENT_PATH"]).write_text(json.dumps(payload), encoding="utf-8")
        result = self.lab.py("scripts/ci_check.py", "--github-event", ok=ok)
        return json.loads(result) if ok else result

    def push(self, head, *, ok=True, **kwargs):
        payload = dict(ref="refs/heads/main", before=self.base, after=head, created=False, deleted=False)
        return self.event("push", payload | kwargs, ok)

    def risk_plan(self, event, payload):
        lab = self.lab
        self.event(event, payload)
        output = lab.root.parent/"risk.env"
        output.write_bytes(b"")
        lab.env["GITHUB_ENV"] = str(output)
        lab.py("scripts/ci_check.py", "--github-event", "--export-risk")
        name, value = output.read_text(encoding="utf-8").strip().split("=", 1)
        self.assertEqual(name, "AI_KIT_RISK_EVENT")
        lab.env[name] = value
        return json.loads(lab.py("deploy/quality_gate.py", "--stage", "staging"))

    def test_event_extends_release_risk(self):
        lab = self.lab
        lab.save("motor_control/state.py", "ACTIVE = False")
        lab.save("src/Badge.kt", "@Composable fun Badge() = Unit")
        before = self.commit("feat: state and badge")
        (lab.root/"motor_control/state.py").rename(lab.root/"state.py")
        (lab.root/"src/Badge.kt").unlink()
        moved = self.commit("feat: relocate state")
        self.git("tag", "v2.0.0")
        lab.save("note.md", "after migration")
        tip = self.commit("docs: note")
        gate = ["deploy/quality_gate.py", "--stage", "staging"]
        self.assertNotEqual(json.loads(lab.py(*gate))["risk"], "L4")
        push = dict(ref="refs/heads/main", before=before, after=tip, created=False, deleted=False)
        pr = dict(pull_request=dict(base=dict(sha=before), head=dict(sha=tip)))
        for event, payload in (("push", push), ("pull_request", pr)):
            plan = self.risk_plan(event, payload)
            self.assertEqual(plan["base"], moved)
            self.assertEqual(plan["risk"], "L4")
            self.assertIn("visual", plan["required"])
            self.assertIn("simulation", lab.py(*gate, "--ready", ok=False))
        lab.env["AI_KIT_RISK_EVENT"] = ""
        self.assertIn("事件", lab.py(*gate, ok=False))
        workflow = (lab.root/".github/workflows/ci-quality-gate.yml").read_text(encoding="utf-8")
        self.assertIn("ci_check.py --github-event --export-risk", workflow)

    def test_merge_event_and_rewind_risk(self):
        lab = self.lab
        self.git("tag", "v1.0.0")
        lab.save("motor_control/driver.py", "ACTIVE = False")
        target = self.commit("feat: driver")
        self.git("checkout", "-q", "--detach", self.base)
        lab.save("page.vue", "<template/>")
        source = self.commit("feat: page")
        merge = self.git("commit-tree", "HEAD^{tree}", "-p", target, "-p", source, "-m", "Merge proposal")
        self.git("checkout", "-q", "--detach", merge)
        pr = dict(pull_request=dict(base=dict(sha=target), head=dict(sha=source)))
        plan = self.risk_plan("pull_request", pr)
        self.assertEqual(plan["risk"], "L4")
        self.assertIn("visual", plan["required"])
        self.git("checkout", "-q", "--detach", self.base)
        self.assertIn("事件", lab.py("deploy/quality_gate.py", ok=False))
        push = dict(ref="refs/heads/main", before=target, after=self.base, created=False, deleted=False)
        self.assertEqual(self.risk_plan("push", push)["risk"], "L4")

    def test_push_checks_intermediate_subject_and_changed_file(self):
        self.lab.save("src/demo.py", "value = 1")
        good = self.commit("feat: working change")
        result = self.push(good)
        self.assertEqual((result["files"], result["subjects"]), (1, 1))
        bad = self.commit("bad")
        tip = self.commit("fix: valid subject")
        self.assertIn(bad, self.push(tip, ok=False))
        self.lab.save("src/demo.py", "print(42)")
        debug = self.commit("fix: add trace")
        self.assertIn("src/demo.py:1", self.push(debug, before=tip, ok=False))

    def test_create_checks_root_and_every_reachable_subject(self):
        new = dict(created=True, before=self.zero)
        result = self.push(self.base, **new)
        self.assertEqual((result["mode"], result["subjects"]), ("create", 1))
        self.assertGreater(result["files"], 0)
        bad = self.commit("bad")
        tip = self.commit("feat: another change")
        self.assertIn(bad, self.push(tip, ok=False, **new))
        self.lab.save("demo.py", "print(42)")
        self.assertIn("demo.py:1", self.push(self.commit("fix: trace"), ok=False, **new))

    def test_rewind_and_divergence_compare_endpoint_trees(self):
        self.lab.save("demo.py", "print(42)")
        old = self.commit("feat: original")
        self.lab.save("demo.py", "n = 2")
        clean = self.commit("fix: remove debug")
        self.git("checkout", "-q", "--detach", old)
        self.assertIn("demo.py:1", self.push(old, before=clean, ok=False))
        side = self.commit("docs: side branch")
        self.assertIn("demo.py:1", self.push(side, before=clean, ok=False))
        self.git("checkout", "-q", "--detach", self.base)
        result = self.push(self.base, before=clean)
        self.assertEqual((result["subjects"], result["removed"]), (0, 2))

    def test_pr_merge_and_missing_range(self):
        target = self.commit("bad base only")
        self.git("checkout", "-q", "--detach", self.base)
        good = self.commit("feat: valid source")
        merge = self.git("commit-tree", "HEAD^{tree}", "-p", target, "-p", good, "-m", "Merge proposal")
        self.git("checkout", "-q", "--detach", merge)
        pr = dict(pull_request=dict(base=dict(sha=target), head=dict(sha=good)))
        result = self.event("pull_request", pr)
        self.assertEqual((result["mode"], result["subjects"], result["checkout"]), ("pr", 1, merge))
        self.assertIn("PR", self.event("pull_request", {}, False))
        pr["pull_request"]["head"]["sha"] = ""
        self.assertIn("head", self.event("pull_request", pr, False))
        self.assertIn("一致", self.event("pull_request", dict(pull_request=dict(
            base=dict(sha=self.base), head=dict(sha=target))), False))

    def test_tags_are_bound_to_checkout(self):
        self.git("tag", "light")
        self.git("tag", "-a", "ann", "-m", "release")
        for tag in ("light", "ann"):
            result = self.push(self.git("rev-parse", tag), ref="refs/tags/"+tag, created=True, before=self.zero)
            self.assertEqual((result["mode"], result["head"], result["subjects"]), ("tag", self.base, None))
        self.assertIn("提交", self.push(self.git("rev-parse", "HEAD^{tree}"), ref="refs/tags/tree", ok=False))
        self.assertIn("一致", self.push(self.commit("fix: new tip"), ref="refs/tags/light", ok=False))
        self.assertIn("一致", self.push(self.base, ref="refs/tags/light", ok=False))

    def test_invalid_events_and_missing_objects(self):
        for opts, reason in [({"before":"f"*40}, "before"), ({"before":self.zero}, "标志"),
                             ({"created":True}, "标志"), ({"deleted":True}, "标志"),
                             ({"ref":"refs/other/x"}, "ref"), ({"before":"f"*64}, "before")]:
            with self.subTest(opts=opts):
                self.assertIn(reason, self.push(self.base, ok=False, **opts))
        tip = self.commit("fix: new tip")
        self.assertIn("一致", self.push(self.base, ok=False))
        self.assertIn("未知", self.event("other", {}, False))
        (self.lab.root/".git/shallow").write_bytes((tip+"\n").encode())
        self.assertIn("浅克隆", self.push(tip, ok=False))

    def test_first_physical_line_and_legacy_calls(self):
        bad = self.commit("fix: a\nsecond line")
        self.assertIn(bad, self.push(bad, ok=False))
        self.lab.py("scripts/ci_check.py")
        self.lab.py("scripts/ci_check.py", "--base", "", "--head", "")
        self.lab.py("scripts/ci_check.py", "--base", self.base, "--head", bad)
        self.assertIn("不接受", self.lab.py("scripts/ci_check.py", "--github-event", "--base", bad, ok=False))

    def pr_job(self):
        workflow = (self.lab.root/".github/workflows/ci-quality-gate.yml").read_text(encoding="utf-8")
        self.assertIn("\n  pr-required:\n", workflow)
        return workflow.split("\n  pr-required:\n", 1)[1]

    def test_pr_check_name_is_not_published_by_push(self):
        job = self.pr_job()
        self.assertIn("    name: ${{ github.event_name == 'pull_request' && "
                      "'ai-kit-pr-verify' || 'ai-kit-non-pr' }}\n", job)
        self.assertIn("    if: always() && github.event_name == 'pull_request'\n", job)
        self.assertIn("    needs: verify\n", job)
        self.assertIn("    permissions: {}\n", job)
        self.assertNotIn("uses:", job)
        self.assertNotIn("continue-on-error", job)

    def test_pr_check_accepts_only_success_from_its_own_verify(self):
        job = self.pr_job()
        self.assertIn("VERIFY_RESULT: ${{ needs.verify.result }}", job)
        self.assertIn("shell: python", job)
        code = textwrap.dedent(job.split("run: |\n", 1)[1])
        for result in ("success", "failure", "cancelled", "skipped", "neutral", "", "unknown", None):
            with self.subTest(result=result):
                if result is None:
                    self.lab.env.pop("VERIFY_RESULT", None)
                else:
                    self.lab.env["VERIFY_RESULT"] = result
                output = self.lab.py("-c", code, ok=result == "success")
                if result != "success":
                    self.assertIn("PR verification did not succeed", output)

    def test_passing_incremental_push_can_fail_pr_history(self):
        bad = self.commit("invalid earlier title")
        tip = self.commit("fix: valid follow-up")
        self.assertEqual(self.push(tip, before=bad)["subjects"], 1)
        pr = dict(pull_request=dict(base=dict(sha=self.base), head=dict(sha=tip)))
        self.assertIn(bad, self.event("pull_request", pr, ok=False))

    def test_syncing_target_can_fail_push_but_pass_pr(self):
        target = self.commit("invalid target title")
        self.git("checkout", "-q", "--detach", self.base)
        before = self.commit("feat: source change")
        tip = self.git("commit-tree", "HEAD^{tree}", "-p", before, "-p", target, "-m", "Merge target")
        self.git("checkout", "-q", "--detach", tip)
        self.assertIn(target, self.push(tip, before=before, ok=False))
        pr = dict(pull_request=dict(base=dict(sha=target), head=dict(sha=tip)))
        self.assertEqual(self.event("pull_request", pr)["subjects"], 1)

    def test_workflow_routes_deleted_refs_before_checkout(self):
        workflow = (self.lab.root/".github/workflows/ci-quality-gate.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/ci_check.py --github-event", workflow)
        self.assertNotIn('ci_check.py --base', workflow)
        self.assertIn("github.event.deleted != true", workflow)
        self.assertIn("github.event.deleted == true", workflow)
        self.assertIn("fetch-depth: 0", workflow)

    def test_deletion_step_validates_payload_without_checkout(self):
        workflow = (self.lab.root/".github/workflows/ci-quality-gate.yml").read_text(encoding="utf-8")
        deletion = workflow.split("  deleted-ref:\n")[1].split("\n  verify:")[0]
        self.assertNotIn("actions/checkout", deletion)
        code = textwrap.dedent(deletion.split("run: |\n")[1])
        payload = dict(before=self.base, after=self.zero, deleted=True, created=False)
        for ref in ("refs/heads/topic", "refs/tags/release"):
            for extra in ({}, {"after":self.base}, {"before":self.zero}, {"created":True}, {"ref":"refs/bad"}):
                Path(self.lab.env["GITHUB_EVENT_PATH"]).write_text(json.dumps(payload | {"ref":ref} | extra))
                self.lab.cmd(sys.executable, "-B", "-c", code, ok=not extra)

    def test_actions_rechecks_event_payload(self):
        lab = self.lab
        lab.env["GITHUB_ACTIONS"] = "true"
        tip = self.commit("feat: introduce topic")
        push = dict(ref="refs/heads/main", before=self.base, after=tip, created=False, deleted=False)
        plan = self.risk_plan("push", push)
        event = plan["scope"]["event"]
        for replacement in (dict(event, base=tip), dict(event, mode="tag", base=None)):
            with self.subTest(replacement=replacement):
                lab.env["AI_KIT_RISK_EVENT"] = json.dumps(replacement)
                result = lab.py("deploy/quality_gate.py", "--stage", "staging", "--require-event", ok=False)
                self.assertIn("事件", result)

    def test_missing_event_in_actions(self):
        lab = self.lab
        lab.env.update(GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="push")
        gate = ["deploy/quality_gate.py", "--stage", "staging"]
        self.assertIn("事件", lab.py(*gate, ok=False))
        lab.env.pop("GITHUB_ACTIONS")
        self.assertIn("事件", lab.py(*gate, "--require-event", ok=False))
        self.assertEqual(self.risk_plan("push", dict(ref="refs/heads/topic", created=True,
                         deleted=False, before=self.zero, after=self.base))["scope"]["event"]["mode"], "create")
        self.git("tag", "v1.0.0")
        self.assertEqual(self.risk_plan("push", dict(ref="refs/tags/v1.0.0", created=True,
                         deleted=False, before=self.zero, after=self.base))["scope"]["event"]["mode"], "tag")

    def test_old_workflow_cannot_silently_skip_new_checks(self):
        self.lab.env["GITHUB_ACTIONS"] = "true"
        self.lab.env["GITHUB_EVENT_NAME"] = "push"
        result = self.lab.py("scripts/ci_check.py", "--base", "", "--head", "", ok=False)
        self.assertIn("--github-event", result)
        self.lab.py("scripts/ci_check.py", "--python-plan")
        self.lab.py("scripts/ci_check.py")
        self.lab.save(".githooks/check.py", "def check_index(): return []")
        self.assertIn("配套升级", self.push(self.base, ok=False, created=True, before=self.zero))

    def test_sha256_repository(self):
        self.lab.root = self.lab.root.parent/"sha256"
        self.lab.root.mkdir()
        self.git("init", "--object-format=sha256", "-q")
        self.lab.kit("--stack", "general")
        self.base = self.commit("chore: seed repository")
        self.assertEqual(len(self.base), 64)
        self.assertEqual(self.push(self.commit("docs: add notes"))["subjects"], 1)
        self.assertIn("before", self.push(self.base, before="0"*40, created=True, ok=False))

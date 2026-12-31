"""Local, deterministic decision support. No network, external tools or model requests."""
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from kit_sandbox import workspace
from templates import lifecycle as lc


KIT = Path(__file__).resolve().parents[1]
SCRIPT = KIT / "templates/lifecycle.py"


class Advice(unittest.TestCase):
    def setUp(self):
        self.root = workspace(self)
        self.seed = (KIT/"templates/roadmap.md").read_text("utf8")
        self.route = "|1.0.0|REQ-1|TASK-1|verified|returns value|main.py|TEST-1|test.py#test_ok|\n"
        self.write("ROADMAP.md", self.seed + self.route)
        self.write("AGENTS.md", "rules")
        self.write("CONTEXT.md", "<!-- handoff-phase: source -->\n<!-- project-version: 1.0.0 -->")
        self.write("TASK_INDEX.md", "|Task|Status|\n|---|---|\n|TASK-1|active|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 verify")
        self.write("main.py", "value=1")
        self.write("test.py", "def test_ok(): pass")
        self.write("VERSION", "1.0.0")
        self.now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        self.notice = ".ai-kit/quality-signals.json"

    def write(self, name, data):
        p = self.root/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((data if isinstance(data, str) else json.dumps(data)).encode())
        return dict(file=name, sha256=lc.sha(p.read_bytes()))

    def signals(self, *rows, at=None, task="TASK-1"):
        return self.write(self.notice, dict(task=task, checked_utc=(at or self.now).strftime(
            "%Y-%m-%dT%H:%M:%SZ"), findings=list(rows)))

    def call(self, cmd, *args, code=0, gate_error=False):
        p = subprocess.run([sys.executable, "-B", str(SCRIPT), cmd, *args],
                           cwd=self.root, capture_output=True, timeout=30)
        self.assertEqual(p.returncode, code, (p.stdout, p.stderr))
        result = json.loads(p.stdout)
        if gate_error:
            self.assertEqual(set(result), {"status", "reason"})
            self.assertEqual(result["status"], "FAIL")
            warning = json.loads(p.stderr)["advice"]
            self.assertEqual((warning["kind"], warning["priority"]), ("gate", "P0"))
            self.assertTrue(warning["choose"] and warning["first"] != warning["alternative"])
        else:
            self.assertFalse(p.stderr, p.stderr)
        return result

    def test_quiet(self):
        report = self.call("advise")
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["external"], "not_supplied")
        self.assertNotIn("advice", self.call("brief"))
        self.assertNotIn("advice", self.call("check"))
        self.assertFalse((self.root/".ai-kit").exists())

    def test_order_and_choices(self):
        self.signals(dict(kind="rework", priority="P2"), dict(kind="security", priority="P0"),
                     dict(kind="security", priority="P1"))
        before = (self.root/self.notice).read_bytes()
        for cmd in ("brief", "check", "status"):
            card = self.call(cmd)["advice"]
            self.assertEqual((card["total"], card["priority"], card["kind"]), (2, "P0", "security"))
            self.assertNotEqual(card["first"], card["alternative"])
            self.assertTrue(card["question"] and card["verify"] and card["why"])
            self.assertTrue(card["choose"])
        self.assertEqual(before, (self.root/self.notice).read_bytes())

    def test_since(self):
        old = self.call("brief")
        self.signals(dict(kind="security", priority="P0"))
        first = self.call("brief", "--since", old["fingerprint"])
        self.assertNotIn("unchanged", first)
        again = self.call("brief", "--since", first["fingerprint"])
        self.assertTrue(again["unchanged"])
        self.assertEqual(again["advice"]["priority"], "P0")
        self.assertNotIn("first", again["advice"])
        self.assertLess(len(json.dumps(again)), len(json.dumps(first)))

    def test_untrusted_evidence(self):
        for bad in ('{"task":"private","task":"TASK-1"}', 'not json', "x"*65537):
            self.write(self.notice, bad)
            row = self.call("brief")["advice"]
            self.assertEqual(row["kind"], "invalid_report")
            self.assertNotIn("private", str(row))
        self.signals(dict(kind="security", priority="P0", detail="private"))
        self.assertEqual(self.call("check")["advice"]["kind"], "invalid_report")
        self.signals(dict(kind="incident", priority="P9"))
        self.assertEqual(self.call("advise")["external"], "invalid")

    def test_scope_and_time(self):
        for when in (self.now - dt.timedelta(days=2), self.now + dt.timedelta(hours=2)):
            self.signals(dict(kind="security", priority="P0"), at=when)
            self.assertEqual(self.call("advise")["external"], "stale")
        self.signals(dict(kind="security", priority="P0"), task="TASK-10")
        self.assertEqual(self.call("brief")["advice"]["kind"], "invalid_report")

    def test_feedback_and_recurrence(self):
        first = dict(id="FIX-1", symptom="failed", owner="dev", test="TEST-1", state="open",
                     before=self.write("before.md", "failed"), run_id="a")
        self.write("IMPROVEMENTS.json", [first])
        self.assertEqual(self.call("advise")["items"][0]["kind"], "open")
        first.update(state="review", cause="drift", prevention="test", rollback="restore",
                     result="PASS", after=self.write("after.md", "test_ok PASS"))
        self.write("IMPROVEMENTS.json", [first])
        self.assertEqual(self.call("advise")["items"][0]["kind"], "review")
        first.update(state="closed", reviewer="peer", review=self.write("review.md", "reviewed"))
        self.write("IMPROVEMENTS.json", [first])
        self.assertEqual(self.call("advise")["total"], 0)
        second = dict(first, id="FIX-2", state="open", run_id="b", recurrence_of="FIX-1")
        self.write("IMPROVEMENTS.json", [first, second])
        self.assertEqual(self.call("brief")["advice"]["kind"], "recurrence")

    def test_budget_and_pages(self):
        self.signals(*[dict(kind=k, priority="P1") for k in ("test", "dependency", "security", "rework")])
        first = self.call("advise", "--budget", "512")
        self.assertLessEqual(len(json.dumps(first, ensure_ascii=False, separators=(",", ":"))), 512)
        self.assertTrue(first["next_offset"])
        again = self.call("advise", "--budget", "512", "--since", first["fingerprint"])
        self.assertTrue(again["unchanged"])
        offset = str(first["next_offset"])
        other = self.call("advise", "--budget", "512", "--since", first["fingerprint"], "--offset", offset)
        self.assertNotEqual(first["items"][0]["kind"], other["items"][0]["kind"])
        self.signals(dict(kind="incident", priority="P0"))
        self.assertEqual(self.call("advise", "--budget", "512", "--since", first["fingerprint"],
                                   "--offset", offset, code=1)["status"], "FAIL")

    def test_coverage(self):
        self.write("ROADMAP.md", self.seed + self.route.replace("verified", "blocked"))
        self.assertEqual(self.call("brief")["advice"]["kind"], "blocked")
        self.write("ROADMAP.md", self.seed + self.route)
        self.write("scope.json", {"files": ["main.py", "new.py"]})
        self.assertEqual(self.call("advise", "--input", "scope.json")["items"][0]["kind"], "unmapped")
        self.write("test.py", "def other(): pass")
        self.assertEqual(self.call("advise", "--input", "scope.json")["items"][0]["kind"], "missing_case")
        self.assertEqual(self.call("check", code=1, gate_error=True)["status"], "FAIL")

    def test_no_gate_override(self):
        self.signals(dict(kind="rework", priority="P2"))
        self.write("ROADMAP.md", self.seed + self.route.replace("verified", "active"))
        self.assertEqual(self.call("check", "--release", "current", code=1, gate_error=True)["reason"], "outstanding_TEST-1")
        self.assertNotIn("advice", lc.gate(self.root))
        self.assertEqual(self.call("brief")["advice"]["kind"], "pending")

    def test_verifier_boundary(self):
        # Only the outer process may print advice. Keep the existing counter protocol intact.
        from templates import verify
        for code in (0, 1, 3):
            with patch.object(verify, "main", return_value=code), patch.object(sys, "stderr") as err:
                self.assertEqual(verify.run_with_advice([]), code)
                self.assertEqual(err.write.called, bool(code))
        for flag in ("--unittest=.", "--native-case=x", "--list", "--unitt=.", "--native-c=x", "--lis"):
            with patch.object(verify, "main", return_value=1), patch.object(sys, "stderr") as err:
                self.assertEqual(verify.run_with_advice([flag]), 1)
                err.write.assert_not_called()

    def test_isolated_check(self):
        self.write("scripts/lifecycle.py", SCRIPT.read_text("utf8"))
        self.write("scripts/context_check.py", "raise SystemExit(43)")
        self.write("TASK_CONTEXT.md", "~~~\n- [ ] TASK-2 example\n~~~\n- [ ] TASK-1 verify")
        self.signals(dict(kind="incident", priority="P1", test="TEST-1"))
        for cmd in ("check", "advise"):
            p = subprocess.run([sys.executable, "-B", "scripts/lifecycle.py", cmd],
                               cwd=self.root, capture_output=True, timeout=30)
            self.assertEqual(p.returncode, 0)
            self.assertIn(b"incident", p.stdout)
        (self.root/"TASK_CONTEXT.md").unlink()
        (self.root/self.notice).unlink()
        self.assertNotIn("advice", self.call("check"))

    def test_gate_priority(self):
        self.signals(dict(kind="rework", priority="P2"))
        self.write("TASK_INDEX.md", "|Task|Status|\n|---|---|\n|TASK-1|closed|")
        report = self.call("status", code=1)
        self.assertEqual((report["status"], report["advice"]["priority"]), ("FAIL", "P0"))
        self.write("ROADMAP.md", self.seed + self.route.replace("verified", "active"))
        failure = self.call("--root", ".", "check", "--release", "current", code=1, gate_error=True)
        self.assertEqual(failure, {"status": "FAIL", "reason": "outstanding_TEST-1"})

    def test_report_limits(self):
        self.signals(*[dict(kind="test", priority="P0")] * 129)
        self.assertEqual(self.call("advise")["external"], "invalid")
        self.signals(dict(kind="test", priority="P0", test="TEST-10"))
        self.assertEqual(self.call("advise")["external"], "invalid")
        self.signals()
        self.assertEqual(self.call("advise")["total"], 0)
        self.write("scope.json", "null")
        self.assertEqual(self.call("advise", "--input", "scope.json", code=1)["status"], "FAIL")
        (self.root/"link").hardlink_to(self.root/self.notice)
        self.assertEqual(self.call("check")["advice"]["kind"], "invalid_report")

    def test_scope_identity(self):
        self.signals(dict(kind="security", priority="P0"))
        first = self.call("advise")
        self.signals(dict(kind="security", priority="P0"), at=self.now-dt.timedelta(seconds=1))
        self.assertNotIn("unchanged", self.call("advise", "--since", first["fingerprint"]))
        self.signals(dict(kind="test", priority="P1"))
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 verify\n- [ ] TASK-2 verify")
        self.assertEqual(self.call("advise")["external"], "invalid")
        self.assertEqual(self.call("advise", "--budget", "511", code=1)["reason"], "budget_range")

    def test_cli_receipt(self):
        (self.root/"test.py").unlink()
        self.write("deploy/test_counts.py", (KIT/"templates/deploy/test_counts.py").read_text("utf8"))
        self.write("scripts/verify.py", (KIT/"templates/verify.py").read_text("utf8").replace("__STACK__", "general"))
        for args, code in ((["--allow-missing"], 3), ([], 1), (["--list"], 0)):
            p = subprocess.run([sys.executable, "-B", "scripts/verify.py", *args],
                               cwd=self.root, capture_output=True, timeout=30)
            self.assertEqual(p.returncode, code, p.stderr)
            self.assertEqual(p.stderr.count(b"[P0]"), int(code == 1))
            self.assertEqual(p.stderr.count(b"[P1]"), int(code == 3))
            self.assertNotIn(b"AI_KIT_TEST_RESULT", p.stdout)

    def test_evidence_refresh(self):
        self.signals(dict(kind="incident", priority="P2"), dict(kind="rework", priority="P2"))
        note = dict(id="FIX-1", symptom="failed", owner="dev", test="TEST-1", state="open",
                    before=self.write("before.md", "failure A"), run_id="a")
        self.write("IMPROVEMENTS.json", [note])
        old = self.call("brief")
        page = self.call("advise", "--budget", "512")
        self.assertTrue(page["next_offset"])
        note.update(run_id="b", before=self.write("before.md", "failure B"))
        self.write("IMPROVEMENTS.json", [note])
        self.assertNotIn("unchanged", self.call("brief", "--since", old["fingerprint"]))
        self.assertEqual(self.call("advise", "--since", page["fingerprint"], "--offset", "1",
                                   code=1)["reason"], "advice_page_changed")
        page = self.call("advise")
        self.write("ROADMAP.md", self.seed + self.route.replace("returns value", "changed"))
        self.assertNotIn("unchanged", self.call("advise", "--since", page["fingerprint"]))

    def test_linked_task(self):
        self.write("TASK_CONTEXT.md", "- [ ] [TASK-1](TASK_INDEX.md) verify")
        self.signals(dict(kind="security", priority="P0"))
        for cmd in ("brief", "check", "status"):
            self.assertEqual(self.call(cmd)["advice"]["kind"], "security")
        self.assertEqual(self.call("advise")["external"], "current")
        self.write("TASK_CONTEXT.md", "- [x] [TASK-1](TASK_INDEX.md) done\n- [ ] TASK-1 retry")
        self.assertEqual(self.call("brief", code=1)["reason"], "completed_focus")

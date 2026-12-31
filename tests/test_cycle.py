"""Project iteration, with real project files and no external services."""
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import unittest

from kit_sandbox import workspace
from templates import lifecycle as lc


KIT = Path(__file__).resolve().parents[1]


class Cycle(unittest.TestCase):
    def write(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((data if isinstance(data, str) else json.dumps(data)).encode())
        return dict(file=name, sha256=lc.sha(p.read_bytes()))

    def setUp(self):
        self.root = workspace(self)
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8") +
                   "|1.0.0|REQ-1|TASK-1|verified|returns value|main.py|TEST-1|test.py#test_ok|\n")
        self.write("AGENTS.md", "rules")
        self.write("CONTEXT.md", "<!-- handoff-phase: source -->\n<!-- project-version: 1.0.0 -->")
        self.write("TASK_INDEX.md", "|Task|Status|\n|---|---|\n|TASK-1|active|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 verify")
        self.write("main.py", "value=1")
        self.write("test.py", "def test_ok(): pass")
        self.write("VERSION", "1.0.0")
        self.write("notes.md", "optional"*256)
        self.policy = "deploy/config/governance.json"
        self.conf = dict(format=52, stack="web", mode="standard", minimum_risk="L0")
        self.write(self.policy, self.conf)
        self.data = dict(files=["main.py"], risk="L0", required=[], optional=["notes.md"])
        self.signals = ".ai-kit/quality-signals.json"
        self.log = "IMPROVEMENTS.json"
        self.item = dict(id="FIX-1", owner="author", test="TEST-1", run_id="run1",
                         state="open", symptom="wrong", before=self.write("before.txt", "FIX-1 run1\ntest_ok FAIL"))

    def signal(self, findings, hours=0):
        now = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
        self.write(self.signals, dict(task="TASK-1", checked_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                      findings=findings))

    def test_cycle_profile(self):
        self.write(self.policy, dict(self.conf, stack="robot"))
        first = self.cycle()
        self.assertEqual(first["risk"], "L3")
        again = self.cycle(since=first["fingerprint"], same_session=True)
        self.assertEqual(again["reading"]["mode"], "full")
        self.assertTrue(again["full_gate_required"])
        self.assertFalse(again.get("unchanged"))
        self.write(self.policy, dict(self.conf, mode="strict"))
        self.assertEqual(self.cycle()["local"], "full")

    def cycle(self, since=None, compare=None, **extra):
        return lc.cycle(self.root, dict(self.data, **extra), since, compare)

    def start(self):
        self.write(self.log, [self.item])
        self.start_report = self.cycle()
        self.write("start.json", self.start_report)
        self.pin = self.start_report["fingerprint"]

    def compare(self, choice="first"):
        return self.cycle(self.pin, "start.json", choice=choice)["comparison"]["next_step"]

    def finish(self, state="closed", choice="first", **changes):
        binding = "FIX-1 run1 " + choice + " " + self.pin + " " + self.cycle()["snapshot"]["work"]
        item = dict(self.item, state=state, after=self.write("after.txt", binding + "\ntest_ok PASS"),
                    result="PASS", cause="off by one", prevention="boundary", rollback="restore snapshot")
        if state == "closed":
            item.update(reviewer="peer", review=self.write("review.txt", binding + " APPROVE"))
        item.update(changes)
        self.write(self.log, [item])
        return item

    def test_cycle_priority(self):
        self.signal([dict(kind="dependency", priority="P2"), dict(kind="test", priority="P0")])
        r = self.cycle()
        self.assertEqual(r["next_step"], "choose")
        a = r["advice"]
        self.assertEqual((a["kind"], a["total"]), ("test", 2))
        self.assertTrue(a["question"] and a["why"] and a["verify"])
        self.assertNotEqual(a["first"], a["alternative"])

    def test_cycle_compact(self):
        a = self.cycle()
        b = self.cycle(a["fingerprint"], same_session=True)
        self.assertTrue(b["unchanged"])
        self.assertEqual(b["reading"]["deferred_chars"], 2048)
        self.assertLess(len(json.dumps(b)), len(json.dumps(a)))
        self.assertNotIn("unchanged", self.cycle(a["fingerprint"]))
        for name in ("notes.md", "main.py", "AGENTS.md"):
            self.write(name, "changed")
            self.assertNotIn("unchanged", self.cycle(a["fingerprint"], same_session=True))
            a = self.cycle()

    def test_cycle_p0(self):
        self.signal([dict(kind="test", priority="P0")])
        r = self.cycle(self.cycle()["fingerprint"], same_session=True)
        self.assertEqual(r["advice"]["priority"], "P0")
        self.assertEqual(r["reading"]["mode"], "full")
        self.write(self.signals, "private text")
        self.assertNotIn("private text", str(self.cycle()))

    def test_cycle_review(self):
        self.start()
        self.assertEqual(self.compare(), "reproduce")
        self.finish("review")
        self.assertEqual(self.compare(), "independent_review")
        with self.assertRaises(ValueError):
            self.compare("alternative")
        self.finish()
        result = self.cycle(self.pin, "start.json", choice="first")
        self.assertEqual(result["next_step"], "full_gate")
        self.assertTrue(result["full_gate_required"])
        self.assertEqual(result["status"], "ADVISORY")

    def test_cycle_choice(self):
        self.start()
        self.assertEqual(self.compare("defer"), "deferred")
        for choice in ("yes", None, True, "execute"):
            with self.assertRaises(ValueError):
                self.compare(choice)
        with self.assertRaises(ValueError):
            self.cycle(self.pin, "start.json")
        self.finish(choice="alternative")
        self.assertEqual(self.compare("alternative"), "full_gate")
        with self.assertRaises(ValueError):
            self.compare("defer")

    def test_cycle_anchor(self):
        self.start()
        with self.assertRaises(ValueError):
            self.cycle("0"*64, "start.json", choice="first")
        with self.assertRaises(ValueError):
            self.cycle(self.pin, "start.json", choice="first", optional=[])
        self.start_report["snapshot"]["count"] = 0
        self.write("start.json", self.start_report)
        with self.assertRaises(ValueError):
            self.compare()

    def test_cycle_identity(self):
        self.start()
        for change in (dict(run_id="run2"), dict(id="FIX-2"), dict(owner="other"),
                       dict(before=self.write("else.txt", "different"))):
            self.finish(**change)
            with self.assertRaises(ValueError):
                self.compare()

    def test_cycle_receipt(self):
        self.start()
        for change in (dict(reviewer="AUTHOR"), dict(after=self.write("bad", "test_ok FAIL")),
                       dict(review=self.write("other", "FIX-1 run2 APPROVE")),
                       dict(after=self.write("old", "FIX-1 run2\ntest_ok PASS"))):
            self.write(self.log, [self.item])
            self.finish(**change)
            with self.assertRaises(ValueError):
                self.compare()

    def test_cycle_recurrence(self):
        self.start()
        closed = self.finish()
        self.write(self.log, [closed, dict(self.item, id="FIX-2", recurrence_of="FIX-1", run_id="run2")])
        result = self.cycle(self.pin, "start.json", choice="first")
        self.assertEqual(result["next_step"], "reassess")
        self.assertEqual(result["advice"]["kind"], "recurrence")
        self.write(self.log, [closed])
        self.signal([dict(kind="test", priority="P0")])
        self.assertEqual(self.compare(), "reassess")

    def invoke(self, *args):
        return subprocess.run([sys.executable, "-B", str(KIT/"templates/lifecycle.py"), "cycle",
                               "--input", "input.json", *args], cwd=self.root, capture_output=True, timeout=30)

    def test_cycle_input(self):
        for text in ('{"risk":"L0","risk":"L1"}', dict(self.data, command="unused")):
            self.write("input.json", text)
            self.assertEqual(self.invoke().returncode, 1)
        self.write("input.json", self.data)
        self.assertEqual(self.invoke("--budget", "5000").returncode, 1)

    def test_cycle_cli(self):
        self.write("input.json", self.data)

        def disk():
            return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        before = disk()
        p = self.invoke()
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual(json.loads(p.stdout)["status"], "ADVISORY")
        self.assertEqual(before, disk())

    def test_cycle_scope(self):
        self.start()
        self.write("TASK_INDEX.md", "|Task|Status|Note|\n|---|---|---|\n|TASK-1|blocked|resume_when: ready|")
        self.assertEqual(self.compare(), "wait_for_resume")
        self.write("TASK_INDEX.md", "|Task|Status|\n|---|---|\n|TASK-1|active|")
        self.write(self.policy, dict(self.conf, minimum_risk="L3"))
        with self.assertRaises(ValueError):
            self.compare()
        self.write(self.policy, self.conf)
        self.write("TASK_CONTEXT.md", "- [ ] TASK-2 verify")
        with self.assertRaises(ValueError):
            self.compare()

    def test_cycle_drift(self):
        self.write(self.log, [self.item, dict(self.item, run_id="run2", id="FIX-2")])
        self.assertIsNone(self.cycle()["snapshot"]["target"])
        self.start()
        prior = self.finish()
        prior.update(id="FIX-old", run_id="old")
        self.write(self.log, [prior, self.item])
        self.start_report = self.cycle()
        self.pin = self.start_report["fingerprint"]
        self.write("start.json", self.start_report)
        self.write(self.log, [self.item])
        with self.assertRaises(ValueError):
            self.compare()
        self.write(self.log, [])
        with self.assertRaises(ValueError):
            self.compare()

    def test_cycle_change_after_review(self):
        self.start()
        self.write("main.py", "value=2")
        self.finish()
        self.assertEqual(self.compare(), "full_gate")
        self.write("main.py", "value=3")
        with self.assertRaisesRegex(ValueError, "cycle_result"):
            self.compare()
        self.write("AGENTS.md", "new rules")
        with self.assertRaisesRegex(ValueError, "cycle_scope"):
            self.compare()

    def test_cycle_interrupt(self):
        self.start()
        self.signal([dict(kind="test", priority="P0")])
        self.assertEqual(self.compare(), "reassess")
        self.finish("review")
        self.assertEqual(self.compare(), "reassess")
        (self.root/self.signals).unlink()
        self.item["before"] = self.write("before.txt", "FIX-1 run1\ntest_ok PASS")
        self.start()
        with self.assertRaisesRegex(ValueError, "cycle_before"):
            self.compare()

    def test_cycle_concurrent_policy(self):
        from unittest.mock import patch
        from templates import evolution
        evolve = evolution.evolve

        def changed(*args):
            result = evolve(*args)
            self.write(self.policy, dict(self.conf, stack="robot"))
            return result

        with patch.object(evolution, "evolve", changed), self.assertRaisesRegex(ValueError, "cycle_drift"):
            self.cycle()

    def test_cycle_missing(self):
        self.signal([])
        self.start()
        self.finish()
        (self.root/self.signals).unlink()
        self.assertEqual(self.compare(), "reassess")
        self.signal([], hours=25)
        self.assertEqual(self.compare(), "reassess")

"""Offline lifecycle scenarios. No external projects or services."""
import datetime as dt
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch
from kit_sandbox import workspace
from templates import lifecycle as lc, portfolio as p
from pathlib import Path


KIT = Path(__file__).resolve().parents[1]


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.root = workspace(self)
        self.seed = (KIT/"templates/roadmap.md").read_text("utf8")
        self.route = self.seed+"|1.0.0|REQ-1|TASK-1|verified|returns value|main.py|TEST-1|test.py#test_ok|\n"
        self.write("ROADMAP.md", self.route)
        self.write("main.py", "value=1")
        self.write("test.py", "def test_ok(): pass")
        self.write("VERSION", "1.0.0")
        self.rows = lc.roadmap(self.root)
        self.record = self.write("result.txt", "test_ok PASS")
        self.data = dict(version="1.0.0", revision="123", events=[])

    def write(self, name, data):
        f = self.root/name
        f.parent.mkdir(parents=True, exist_ok=True)
        s = data if isinstance(data, str) else json.dumps(data)
        f.write_bytes(s.encode())
        return dict(file=name, sha256=lc.sha(f.read_bytes()))

    def git(self, root):
        def run(*args):
            return subprocess.check_output(["git", "-c", "user.name=Lab", "-c", "user.email=t@example.invalid",
                                            *args], cwd=root).decode().strip()
        run("init", "-q")
        run("add", "VERSION")
        run("commit", "-qm", "chore: initial version")
        run("add", "main.py")
        if root == self.root:
            run("add", "ROADMAP.md", "test.py")
        run("commit", "-qm", "feat: REQ-1 TASK-1")
        return run("rev-parse", "HEAD")

    def test_evolution_trace(self):
        self.git(self.root)
        def git(*args):
            subprocess.check_call(["git", "-c", "user.name=Lab", "-c", "user.email=t@example.invalid",
                                   *args], cwd=self.root)
        self.write(".gitignore", "test.py\n*.local\n")
        self.write("notes.local", "unrelated")
        git("rm", "--cached", "-q", "test.py")
        git("add", ".gitignore")
        git("commit", "-qm", "test: TASK-1 omit case")
        plan = dict(vcs="git", version="1.0.0", check=True)
        self.assertIn("test.py", p.trace(self.root, plan)["dirty_inputs"])
        git("add", "-f", "test.py")
        self.write("main.py", "value=2")
        git("commit", "-qam", "fix: TASK-1 restore case")
        self.assertEqual(p.trace(self.root, plan)["status"], "PASS")
        git("update-index", "--assume-unchanged", "test.py")
        self.write("test.py", "def test_ok(): assert False")
        self.assertEqual(p.trace(self.root, plan)["status"], "FAIL")

    def test_evolution_dependencies(self):
        key = "node_modules/demo"
        entry = dict(version="1", license="MIT", resolved="https://example.invalid/a", integrity="abc")
        self.write("old", dict(lockfileVersion=3, packages={key:entry}))
        for change in ({}, dict(version="2"), dict(resolved="https://example.invalid/b"),
                       dict(integrity="def"), dict(hasInstallScript=True), dict(optional=True),
                       dict(dependencies={"other": "1"})):
            with self.subTest(change=change):
                lock = self.write("new", dict(lockfileVersion=3, packages={key:dict(entry, **change)}))
                scan = dict(lock=lock["sha256"], tool="offline", result="PASS", findings=[])
                data = dict(lock="new", previous="old", licenses=["MIT"], scan=self.write("scan", scan))
                if change:
                    with self.assertRaisesRegex(ValueError, "dependency_review"):
                        p.dependencies(self.root, data)
                    review = dict(lock="0"*64, changes=[key], result="approved", reviewer="QA")
                    data["approval"] = self.write("approval", review)
                    with self.assertRaisesRegex(ValueError, "dependency_review"):
                        p.dependencies(self.root, data)
                    data["approval"] = self.write("approval", dict(review, lock=lock["sha256"]))
                result = p.dependencies(self.root, data)
                self.assertEqual(result["changes"], [key] if change else [])
                self.assertNotIn("example.invalid", json.dumps(result))

    def test_evolution_recurrence(self):
        data = dict(owner="dev", before=self.write("failure", "test_ok FAIL"), run_id="run-1")
        first, = lc.propose(self.root, data)["drafts"]
        self.assertEqual(first["run_id"], "run-1")
        self.write("IMPROVEMENTS.json", [first])
        other = dict(data, run_id="run-2")
        self.assertFalse(lc.propose(self.root, other)["drafts"])
        first.update(state="closed", after=self.record, cause="drift", prevention="pin",
                     rollback="restore", result="PASS", reviewer="qa", review=self.write("review", "seen"))
        self.write("IMPROVEMENTS.json", [first])
        self.assertFalse(lc.propose(self.root, data)["drafts"])
        with self.subTest(replay="no run_id"):
            self.assertFalse(lc.propose(self.root, dict(owner="dev", before=data["before"]))["drafts"])
        again, = lc.propose(self.root, other)["drafts"]
        self.assertEqual(again["recurrence_of"], first["id"])
        self.assertNotEqual(again["id"], first["id"])
        self.assertEqual(lc.load(self.root, "IMPROVEMENTS.json"), [first])
        for bad in ("", "a/b", None, 1):
            with self.assertRaisesRegex(ValueError, "run_id"):
                lc.propose(self.root, dict(data, run_id=bad))
        with self.assertRaisesRegex(ValueError, "run_conflict"):
            lc.propose(self.root, dict(data, before=self.write("different", "test_ok FAIL again")))

        self.write("ROADMAP.md", self.route.replace("TEST-1", "TEST-7.1"))
        self.write("IMPROVEMENTS.json", [])
        dotted, = lc.propose(self.root, data)["drafts"]
        self.write("IMPROVEMENTS.json", [dotted])
        self.assertFalse(lc.propose(self.root, data)["drafts"])

    def test_trace_dirty_source(self):
        self.git(self.root)
        plan = dict(vcs="git", version="1.0.0")
        self.write("main.py", "value=0")
        result = p.trace(self.root, plan)
        self.assertIn("main.py", result["changes"])
        self.assertEqual(result["dirty_inputs"], ["main.py"])
        self.write("main.py", "value=1")
        self.write("test.py", "def test_ok(): assert False")
        self.assertEqual(p.trace(self.root, plan)["dirty_inputs"], ["test.py"])
        self.assertEqual(result["status"], "FAIL")

    def test_svn_revision_identity(self):
        self.write("info.xml", '<info><entry revision="21"/></info>')
        self.write("status.xml", '<status><target path="."/></status>')
        data = dict(vcs="svn", info="info.xml", status="status.xml", log="log.xml",
                    version="1.0.0", prefix="/app", check=True)
        row = '<logentry revision="21"><paths><path>/app/main.py</path></paths><msg>fix: TASK-1</msg></logentry>'
        self.write("log.xml", "<log>"+row+row+"</log>")
        with self.assertRaisesRegex(ValueError, "svn_revision"):
            p.trace(self.root, data)
        self.write("log.xml", "<log>"+row+"</log>")
        self.write("status.xml", '<status><target path="."><entry path="main.py"/></target></status>')
        self.assertEqual(p.trace(self.root, data)["status"], "FAIL")

    def test_feedback_negative_verdict(self):
        tap = self.write("tap.txt", "not ok 1 - test_ok")
        self.assertEqual(len(lc.propose(self.root, dict(owner="dev", before=tap))["drafts"]), 1)
        for verdict in ("not ok 1 - test_ok", "test_ok NOT PASS", "test_ok NO PASS", "test_ok FAIL\ntest_ok ok"):
            with self.subTest(verdict=verdict):
                item = dict(id="FIX-1", owner="dev", test="TEST-1", before=self.write("before", "FAIL"),
                            symptom="error", state="closed", after=self.write("after", verdict),
                            cause="wrong", prevention="check", rollback="restore", result="PASS",
                            reviewer="qa", review=self.write("review", "reviewed"))
                self.write("IMPROVEMENTS.json", [item])
                with self.assertRaisesRegex(ValueError, "feedback_regression"):
                    lc.gate(self.root, "1.0.0")

    def test_evidence_guard_feedback(self):
        item = dict(id="FIX-1", owner="dev", test="TEST-1", before=self.write("before", "FAIL"),
                    symptom="error", state="closed", cause="wrong", prevention="check",
                    rollback="restore", result="PASS", reviewer="qa", review=self.write("review", "seen"))
        good = ("test_ok PASS", "test_ok ok", "- test_ok PASS",
                "test_ok (suite.Case.test_ok) ... ok", "test_ok PASS\ntest_other FAIL")
        bad = ("test_ok PASS，尚待执行。", "test_ok PASS，结果作废。", "test_ok PASS，执行中断。",
               "test_ok PASS，实际没有通过。", "test_ok PASS，已略过。", "test_ok PASS=0", "test_ok PASS: 1", "test_ok ok=0", "test_ok NOT\tOK",
               "test_ok NOT PASS", "test_ok and test_other PASS", "test_ok_old PASS",
               "test_ok PASS\ntest_ok未执行", "test_ok PASS，未通过", "test_ok PASS，FAIL", "test_ok PASS，PASS=0",
               "test_ok (suite.Case.test_other) ... ok", "test_other (suite.Case.test_ok) ... ok")
        for verdict in (*good, *bad, *("test_ok PASS\ntest_ok "+result for result in
                                      ("not tested", "NOT\tRUN", "FAIL", "SKIPPED", "PASS=0", "UNKNOWN"))):
            with self.subTest(verdict=verdict):
                self.write("IMPROVEMENTS.json", [dict(item, after=self.write("after", verdict))])
                if verdict in good:
                    self.assertEqual(lc.gate(self.root, "1.0.0")["lessons"]["FIX-1"]["state"], "closed")
                else:
                    with self.assertRaisesRegex(ValueError, "feedback_regression"):
                        lc.gate(self.root, "1.0.0")

    def test_evidence_guard_events(self):
        self.rows["TEST-2"] = dict(self.rows["TEST-1"], version="2.0.0")
        for kind in (*lc.PHASES, "risk", "incident", "correct"):
            self.data["events"] = []
            self.event(kind)
            event = self.data["events"][0]
            for tests in (None, {}, {"TEST-1": False}, "TEST-1", 1, [], [False], [[]], [{}],
                          [""], ["TEST-1", "TEST-1"], ["TEST-2"], ["TEST-9"], ["TEST-1", 1]):
                with self.subTest(kind=kind, tests=tests):
                    event["tests"] = tests
                    with self.assertRaisesRegex(ValueError, "event_scope"):
                        lc.state(self.root, self.rows, self.data)
            del event["tests"]
            with self.assertRaisesRegex(ValueError, "event_scope"):
                lc.state(self.root, self.rows, self.data)

    def test_evidence_guard_trace(self):
        self.write("info.xml", '<info><entry revision="21"/></info>')
        self.write("status.xml", '<status><target path="."/></status>')
        svn = dict(vcs="svn", info="info.xml", status="status.xml", log="log.xml",
                   version="1.0.0", prefix="/app", check=True)
        self.git(self.root)
        for i, (task, message, passed) in enumerate((
                ("TASK-7", "TASK-7", True), ("TASK-7.1", "TASK-7.1", True),
                ("TASK-7", "TASK-7.1", False), ("TASK-7.1", "TASK-7.1.", True),
                ("TASK-7.1", "TASK-7.10", False), ("TASK-7.1", "TASK-7", False),
                ("TASK-7", "TASK-7，KIT-2。", True), ("TASK-7", "TASK-7-aux", False),
                ("TASK-7.1", "[TASK-7.1], TEST-9", True), ("TASK-7", "REQ-2 X-TASK-7", False),
                ("TASK-7", "REQ-2 TASK-7..1", False), ("TASK-7", "TASK-8", False))):
            self.write("ROADMAP.md", self.route.replace("TASK-1", task))
            self.write("main.py", "value="+str(i))
            subprocess.check_call(["git", "-c", "user.name=Lab", "-c", "user.email=t@example.invalid",
                                   "commit", "-qam", "fix: "+message], cwd=self.root)
            self.write("log.xml", '<log><logentry revision="21"><paths><path>/app/main.py</path></paths>'
                       '<msg>fix: '+message+'</msg></logentry></log>')
            for plan in (dict(vcs="git", version="1.0.0", check=True), svn):
                with self.subTest(task=task, message=message, vcs=plan["vcs"]):
                    result = p.trace(self.root, plan)
                    self.assertEqual(result["status"], "PASS" if passed else "FAIL")
                    self.assertEqual(result["gaps"], [] if passed else ["TEST-1"])
        for task in ("TASK-7.", "TASK-.1", "TASK-7..1"):
            self.write("ROADMAP.md", self.route.replace("TASK-1", task))
            with self.subTest(task=task), self.assertRaisesRegex(ValueError, "roadmap_row"):
                lc.roadmap(self.root)

    def test_evidence_guard_helpers(self):
        for name in ("lifecycle", "context_check"):
            self.write(name+".py", (KIT/"templates"/(name+".py")).read_text("utf8"))
        self.write("portfolio.py", "def trace(root, data): return {'status': 'PASS'}")
        self.write("plan.json", {})
        for cmd in ("trace", "revisions", "system"):
            proc = subprocess.run([sys.executable, "-B", "lifecycle.py", cmd, "--input", "plan.json"],
                                  cwd=self.root, capture_output=True)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(json.loads(proc.stdout)["reason"], "trace_helper_upgrade_required")
        with patch.object(p, "ROUTE_ID", None), self.assertRaisesRegex(ValueError, "trace_helper_upgrade"):
            p.revisions(self.root, dict(vcs="git"))

    def test_brief_index_parity(self):
        self.write("AGENTS.md", "rules")
        self.write("CONTEXT.md", "<!-- handoff-phase: source -->")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 repair\n```\n- [ ] TASK-2 example\n```")
        self.write("TASK_INDEX.md", "|编号|目标|状态|详情|\n|TASK-1|done|active|docs|")
        self.assertIn("repair", lc.brief(self.root, None, 512, None)["summary"])
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 repair")
        self.write("TASK_INDEX.md", "|编号|目标|状态|详情|\n|TASK-1|repair|Completed|docs|")
        with self.assertRaisesRegex(ValueError, "closed_task"):
            lc.brief(self.root, None, 512, None)
        self.write("TASK_INDEX.md", "|编号|目标|状态|详情|\n|TASK-1|repair|active|docs|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 repair\n- [ ] another task")
        with self.assertRaisesRegex(ValueError, "focus_count"):
            lc.brief(self.root, None, 512, None)

    def test_roadmap(self):
        self.assertEqual(lc.gate(self.root, "1.0.0")["items"], 1)
        for bad in (self.seed, self.route*2, self.route.replace("verified", "active"),
                    self.route.replace("main.py", "../main.py"), self.route.replace("test_ok", "test_missing")):
            self.write("ROADMAP.md", bad)
            with self.assertRaises(ValueError):
                lc.gate(self.root, "1.0.0")

    def test_install(self):
        target = self.root/"sample"
        cmd = [sys.executable, "-B", KIT/"init_ai_kit.py", "--project-root", target,
               "--stack", "general", "--json", "--skill-policy", "local"]
        subprocess.check_output(cmd)
        self.assertTrue((target/".agents/skills/roadmap/SKILL.md").exists())
        self.assertIn("lifecycle.py check", (target/".github/workflows/ci-quality-gate.yml").read_text("utf8"))
        self.write("sample/ROADMAP.md", "personal")
        subprocess.check_output(cmd)
        self.assertEqual((target/"ROADMAP.md").read_bytes(), b"personal")
        self.assertNotEqual(subprocess.run([sys.executable, "-B", "scripts/lifecycle.py", "check"],
                                           cwd=target, capture_output=True).returncode, 0)

    def test_brief(self):
        self.write("AGENTS.md", "rules"*500)
        self.write("CONTEXT.md", "history"*500)
        self.write("TASK_INDEX.md", "|TASK-1|x|\n|TASK-2|unrelated|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 continue")
        first = lc.brief(self.root, None, 512, None)
        self.assertNotIn("unrelated", first["summary"])
        self.assertLess(len(first["summary"]), first["input_chars"])
        self.assertTrue(lc.brief(self.root, None, 512, first["fingerprint"])["unchanged"])
        self.write("AGENTS.md", "new")
        self.assertNotIn("unchanged", lc.brief(self.root, None, 512, first["fingerprint"]))

    def test_adopt(self):
        before = p.adopt(self.root, dict(mode="light"))
        self.assertIn("ROADMAP.md", before["preserve"])
        self.assertFalse((self.root/".ai-kit").exists())
        self.write("AGENTS.md", "rules")
        after = p.adopt(self.root, dict(mode="strict", before=before["inventory"]))
        self.assertIn("AGENTS.md", after["changed"])
        self.assertIn("deploy/config/trace.json", after["missing"])

    def test_modules(self):
        self.write("AGENTS.md", "parent")
        self.write("api/AGENTS.md", "child")
        item = dict(path="api")
        data = dict(mode="standard", modules=[item])
        self.assertEqual(len(p.modules(self.root, data)["modules"]["api"]["rules"]), 2)
        item["independent"] = True
        self.assertEqual(p.modules(self.root, data)["modules"]["api"]["rules"], ["api/AGENTS.md"])
        item["mode"] = "light"
        with self.assertRaises(ValueError):
            p.modules(self.root, data)

    def test_module_fingerprints(self):
        for n in ("AGENTS.md", "apps/AGENTS.md", "apps/api/AGENTS.md", "tools/api/AGENTS.md"):
            self.write(n, "private rule")
        a = dict(path="apps/api", mode="strict")
        b = dict(path="tools/api", mode="strict", independent=True)
        data = dict(mode="standard", modules=[a, b])
        legacy = p.modules(self.root, data)
        self.assertEqual(legacy, {"modules":{
            "apps/api":dict(mode="strict", rules=["AGENTS.md", "apps/api/AGENTS.md"], verify=["--module", "apps/api"]),
            "tools/api":dict(mode="strict", rules=["tools/api/AGENTS.md"], verify=["--module", "tools/api"])}})
        first = p.modules(self.root, data, fingerprints=True)
        self.assertEqual(first["scope"], "module_rules_v1")
        self.assertNotIn("private rule", json.dumps(first))
        self.assertNotIn(str(self.root), str(first))
        api = first["modules"]["apps/api"]
        self.assertEqual(api["rules"], ["AGENTS.md", "apps/AGENTS.md", "apps/api/AGENTS.md"])
        self.assertRegex(api["fingerprint"], "^[0-9a-f]{64}$")
        data["modules"].reverse()
        self.assertEqual(p.modules(self.root, data, previous=first)["changed"], [])
        (self.root/"apps/AGENTS.md").unlink()
        self.assertEqual(p.modules(self.root, data, previous=first)["changed"], ["apps/api"])
        self.write("apps/AGENTS.md", "new parent")
        delta = p.modules(self.root, data, previous=first)
        self.assertEqual(delta["changed"], ["apps/api"])
        self.assertEqual(delta["reread"], api["rules"])
        self.assertTrue(delta["full_gate_required"])
        self.write("apps/AGENTS.md", "private rule")
        self.write("AGENTS.md", "root changed")
        self.assertEqual(p.modules(self.root, data, previous=first)["changed"], ["apps/api"])
        self.write("AGENTS.md", "private rule")
        self.write("tools/api/AGENTS.md", "other child")
        self.assertEqual(p.modules(self.root, data, previous=first)["changed"], ["tools/api"])
        self.write("tools/api/AGENTS.md", "private rule")
        a["independent"] = True
        self.assertEqual(p.modules(self.root, data, previous=first)["reread"], ["apps/api/AGENTS.md"])
        a["independent"] = False
        a["mode"] = "standard"
        self.assertEqual(p.modules(self.root, data, previous=first)["changed"], ["apps/api"])
        a["mode"] = "strict"
        data["mode"] = "strict"
        self.assertEqual(p.modules(self.root, data, previous=first)["changed"], ["apps/api", "tools/api"])

    def test_module_snapshot_boundaries(self):
        self.write("AGENTS.md", "parent")
        for name in ("left/api", "right/api"):
            (self.root/name).mkdir(parents=True)
        data = dict(mode="standard", modules=[dict(path=x) for x in ("left/api", "right/api")])
        with patch.object(p, "raw", wraps=p.raw) as reads:
            snap = p.modules(self.root, data, fingerprints=True)
            reads.assert_called_once_with(self.root, "AGENTS.md")
        left, right = snap["modules"].values()
        self.assertNotEqual(left["fingerprint"], right["fingerprint"])
        self.write("AGENTS.md", "changed")
        self.assertEqual(p.modules(self.root, data, previous=snap)["reread"], ["AGENTS.md"])
        self.write("AGENTS.md", "parent")
        data["modules"].pop()
        self.write("third/api/AGENTS.md", "third")
        data["modules"].append(dict(path="third/api"))
        delta = p.modules(self.root, data, previous=snap)
        self.assertEqual(delta["changed"], ["third/api"])
        self.assertEqual(delta["removed"], ["right/api"])
        self.assertNotIn("modules", delta)
        for bad in (delta, {}, dict(snap, scope="handoff_only"), dict(snap, modules={}),
                    dict(snap, modules={"../outside":left}), dict(snap, modules={"left/api":{}}),
                    dict(snap, modules={"left/api":dict(left, rules=["../AGENTS.md"])}),
                    dict(snap, modules={"left/api":dict(left, fingerprint="bad")})):
            with self.assertRaises(ValueError):
                p.modules(self.root, data, previous=bad)
        self.write("left/AGENTS.md", "   ")
        with self.assertRaises(ValueError):
            p.modules(self.root, data, previous=snap)
        for c in (dict(path="../tmp"), dict(path="third/api", mode="light"),
                  dict(path="third/api", independent="false"), dict(path="left/api", independent=True)):
            with self.assertRaises(ValueError):
                p.modules(self.root, dict(data, modules=[c]), fingerprints=True)

    def test_module_snapshot_cli(self):
        self.write("AGENTS.md", "root")
        self.write("api/AGENTS.md", "do not print")
        self.write("modules.json", dict(mode="standard", modules=[dict(path="api")]))
        def call(command, *args, ok=True):
            result = subprocess.run([sys.executable, "-B", KIT/"templates/lifecycle.py", command,
                                     "--input", "modules.json", *args], cwd=self.root, capture_output=True)
            self.assertEqual(result.returncode, int(not ok), result.stderr)
            self.assertNotIn(b"do not print", result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)
            return json.loads(result.stdout)
        # A project may have kept a customized two-argument pre-snapshot helper.
        argv = ["lifecycle.py", "modules", "--root", str(self.root), "--input", "modules.json"]
        with patch.object(sys, "argv", argv), patch.object(p, "modules", lambda root, data: {"modules":{}}):
            self.assertEqual(lc.main(), {"modules":{}})
        self.assertEqual(set(call("modules")), {"modules"})
        snap = call("modules", "--fingerprints")
        self.write("snapshot.json", snap)
        self.assertFalse(call("modules", "--compare", "snapshot.json")["changed"])
        self.write("api/AGENTS.md", "changed")
        self.assertEqual(call("modules", "--compare", "snapshot.json")["changed"], ["api"])
        self.write("bad.json", None)
        for value in ("bad.json", "missing.json", "../snapshot.json"):
            self.assertEqual(call("modules", "--compare", value, ok=False)["status"], "FAIL")
        call("brief", "--fingerprints", ok=False)
        call("modules", "--fingerprints", "--compare", "snapshot.json", ok=False)

    def test_revisions(self):
        oid = self.git(self.root)
        self.assertEqual(p.revisions(self.root, dict(vcs="git", check=True))["revision"], oid)
        self.write("log.xml", '<log><logentry revision="21"><paths><path>/app/main.py</path></paths>'
                   '<msg>fix: TASK-1</msg></logentry></log>')
        for rev in ("21", "22"):
            with patch.object(p, "call", side_effect=['<info><entry revision="'+rev+'"/></info>',
                                                     '<status><entry path="main.py"/></status>']):
                data = dict(vcs="svn", check=True, log="log.xml")
                if rev == "22":
                    with self.assertRaises(ValueError):
                        p.revisions(self.root, data)
                else:
                    self.assertEqual(p.revisions(self.root, data)["changes"], ["main.py"])

    def test_svn_export(self):
        self.write("info.xml", '<info><entry revision="21"/></info>')
        self.write("status.xml", '<status><target path="."/></status>')
        self.write("log.xml", '<log><logentry revision="21"><paths><path>/app/main.py</path></paths>'
                   '<msg>fix: TASK-1</msg></logentry></log>')
        data = dict(vcs="svn", info="info.xml", status="status.xml", log="log.xml",
                    version="1.0.0", prefix="/app", check=True)
        self.assertEqual(p.trace(self.root, data)["status"], "PASS")
        data["prefix"] = "/other"
        self.assertEqual(p.trace(self.root, data)["status"], "FAIL")

    def test_system(self):
        repos = []
        for name in ("api", "ui"):
            self.write(name+"/VERSION", "1.0.0")
            self.write(name+"/main.py", "value=1")
            pin = self.git(self.root/name)
            old = subprocess.check_output(["git", "rev-parse", "HEAD^"], cwd=self.root/name).decode().strip()
            repos.append(dict(id=name, path=name, version="1.0.0", pin=pin, vcs="git", rollback=old,
                              needs=[], accepts={}))
        repos[1].update(needs=["api"], accepts={"api":["1.0.0"]})
        data = dict(repos=repos, joint=self.write("joint.json", dict(
            pins={r["id"]:r["pin"] for r in repos}, result="PASS")))
        self.assertEqual(p.system(self.root, data)["rollback"][0][0], "ui")
        with self.assertRaisesRegex(ValueError, "rollback_contract_missing"):
            p.system(self.root, dict(data, rollback_mode="online"))
        repos[1]["accepts"]["api"] = ["0.9.0"]
        with self.assertRaises(ValueError):
            p.system(self.root, data)

    def test_review_pairing(self):
        from templates import evolution as ev
        task = dict(id="a", needs=[], owner="dev", branch="work/a", paths=["src"],
                    state="reviewed", reviewer="qa", review=self.record)
        self.write("request.json", dict(tasks=[task]))
        self.write("scope.json", dict(files=["main.py"]))

        def command(name, file):
            with patch.object(sys, "argv", ["lifecycle.py", name, "--root", str(self.root), "--input", file]):
                return lc.main()

        for old in (None, 1):
            for helper, name, file in ((p, "claims", "request.json"), (ev, "evolve", "scope.json")):
                with patch.object(helper, "REVIEW_PROTOCOL", old, create=True):
                    with self.assertRaisesRegex(ValueError, "review_upgrade_required"):
                        command(name, file)
                    self.assertEqual(lc.gate(self.root)["items"], 1)
            with patch.object(lc, "REVIEW_PROTOCOL", old, create=True):
                with self.assertRaisesRegex(ValueError, "review_upgrade_required"):
                    p.claims(self.root, {"tasks":[task]})
                with self.assertRaisesRegex(ValueError, "review_upgrade_required"):
                    ev.evolve(self.root, {})
        self.assertEqual(command("claims", "request.json")["ready"], ["a"])
        self.assertEqual(command("evolve", "scope.json")["signals"][0]["input_count"], 0)

    def test_review_names(self):
        item = dict(id="FIX-1", owner="dev", test="TEST-1", symptom="early return",
                    before=self.write("bad", "test_ok FAIL"), after=self.record, cause="drift",
                    prevention="test bounds", rollback="restore", result="PASS", state="closed",
                    reviewer="qa", review=self.write("review", "reviewed"))
        task = dict(id="a", needs=[], branch="work/a", paths=["src"], state="reviewed", review=self.record)
        self.write("EXCHANGE.json", {})
        topic = dict(action="adopt", version="1.0.0", test="TEST-1", pattern="test-verdict",
                     previous=lc.sha((self.root/"EXCHANGE.json").read_bytes()))
        result = self.write("exchange-case", dict(topic, verdict="test_ok PASS"))
        proposal = dict(schema=1, pattern=topic["pattern"])
        for owner, reviewer in (("dev", "ＤＥＶ"), ("de\u200bv", "qa"), ("dev", "d\ufe0fev"),
                                ("Café", "CAFE\u0301"), ("qa one", " QA\u3000 One  "),
                                ("dev", "qa + Dev"), ("dev", "qa + QA"), ("dev", "\u034f"),
                                ("dev", "dev + "), ("dev", " + dev"), ("dev", "qa + + dev"),
                                ("dev", "dev +qa"), ("dev", "qa+ dev"), ("dev", "qa +qa"),
                                ("dev", "\u0345"), ("dev", "qa + \u0345"),
                                ("\u2800", "qa"), ("dev", "\uffa0"), ("dev", "qa\nlead")):
            pair = dict(owner=owner, reviewer=reviewer)
            self.write("IMPROVEMENTS.json", [dict(item, **pair)])
            with self.assertRaisesRegex(ValueError, "feedback_review|feedback_identity"):
                lc.gate(self.root, "1.0.0")
            with self.assertRaisesRegex(ValueError, "self_review|claim"):
                p.claims(self.root, dict(tasks=[dict(task, **pair)]))
            review = self.write("exchange-review", dict(topic, **pair, regression=result["sha256"],
                                                         decision="approved"))
            with self.assertRaisesRegex(ValueError, "self_review"):
                lc.exchange(self.root, dict(action="adopt", consent=True, proposal=proposal, review=review,
                                            regression=result))
        for name in ("运营二组", "Ame\u0301lie", "李-明 + Zoë", "qa+lab@example.invalid"):
            self.write("IMPROVEMENTS.json", [dict(item, reviewer=name)])
            self.assertFalse(lc.gate(self.root, "1.0.0")["pending"])
            self.assertEqual(p.claims(self.root, dict(tasks=[dict(task, owner="dev", reviewer=name)]))["ready"], ["a"])

    def test_claims(self):
        first = dict(id="a", needs=[], owner="A", branch="work/a", paths=["src"], state="reviewed",
                     reviewer="B", review=self.record)
        other = dict(id="b", needs=["a"], owner="B", branch="work/b", paths=["ui"], state="claimed")
        data = dict(tasks=[other, first])
        self.assertEqual(p.claims(self.root, data)["ready"], ["a"])
        other["paths"] = ["src/main"]
        with self.assertRaises(ValueError):
            p.claims(self.root, data)
        other["paths"] = ["ui"]
        first["reviewer"] = "A"
        with self.assertRaises(ValueError):
            p.claims(self.root, data)

    def test_dependencies(self):
        key = "node_modules/demo"
        lock = self.write("package-lock.json", dict(packages={key:dict(version="1", license="MIT")}))
        scan = dict(lock=lock["sha256"], tool="offline", result="PASS", findings=[])
        review = dict(lock=lock["sha256"], changes=[key], result="approved", reviewer="QA")
        data = dict(licenses=["MIT"], lock=lock["file"], scan=self.write("scan.json", scan),
                    approval=self.write("approval.json", review))
        self.assertEqual(p.dependencies(self.root, data)["sbom"]["components"][0]["name"], "demo")
        data["scan"] = self.write("scan.json", dict(scan, findings=["high"]))
        with self.assertRaises(ValueError):
            p.dependencies(self.root, data)

    def recovery_case(self, when):
        backup = self.write("backup.dat", "business")
        restored = when.isoformat()
        receipt = dict(site="lab", reviewer="QA", result="PASS", sha256=backup["sha256"],
                       restored=restored)
        data = dict(backup=backup, restored_data=self.write("restore.dat", "business"),
                    custodian="ops", rpo=5, rto=60, restored=restored,
                    checkpoint=(when - dt.timedelta(seconds=65)).isoformat(),
                    failure=(when - dt.timedelta(seconds=60)).isoformat(),
                    retain_until=(when + dt.timedelta(days=3)).isoformat())
        return data, receipt

    def test_recovery_clock(self):
        fixed = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc)
        calls = []

        class Clock(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                calls.append(tz)
                return fixed.astimezone(tz)

        with patch("datetime.datetime", Clock):
            for us, offset in [(-1, 14), (0, 0), (0, -8), (1, 0), (1, -8), (1000000, 0)]:
                with self.subTest(us=us, offset=offset):
                    calls.clear()
                    when = (fixed + dt.timedelta(microseconds=us)).astimezone(
                        dt.timezone(dt.timedelta(hours=offset)))
                    data, receipt = self.recovery_case(when)
                    data.update(receipt=self.write("receipt.json", receipt), now=data["retain_until"])
                    if us > 0:
                        with self.assertRaisesRegex(ValueError, "drill_time"):
                            p.recovery(self.root, data)
                    else:
                        self.assertEqual(p.recovery(self.root, data),
                                         dict(rpo=5, rto=60, checked="records_only"))
                    self.assertEqual(calls, [dt.timezone.utc])
            data, receipt = self.recovery_case(fixed)
            data["receipt"] = self.write("receipt.json", receipt)
            for key, value in [("retain_until", fixed), ("retain_until", fixed - dt.timedelta(seconds=1)),
                               ("failure", fixed - dt.timedelta(seconds=66)),
                               ("checkpoint", fixed.replace(tzinfo=None))]:
                with self.subTest(field=key), self.assertRaisesRegex(ValueError, "drill_time"):
                    p.recovery(self.root, {**data, key: value.isoformat()})
            for suffix in (".0000001+00:00", ",00000001+00:00", "-00:00:00.5", "+00:60"):
                with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, "drill_time"):
                    stamp = ("2026-12-21T01:00:00" if suffix == "+00:60" else "2026-12-21T00:00:00") + suffix
                    ref = self.write("precision.json", dict(receipt, restored=stamp))
                    p.recovery(self.root, dict(data, restored=stamp, receipt=ref))
            stamp = "2026-12-21T00:00:00.000000000+00:00"
            ref = self.write("precision.json", dict(receipt, restored=stamp))
            self.assertEqual(p.recovery(self.root, dict(data, restored=stamp, receipt=ref))["rto"], 60)
            receipt["restored"] = receipt["restored"].replace("+00:00", "Z")
            with self.assertRaisesRegex(ValueError, "site_receipt"):
                p.recovery(self.root, dict(data, receipt=self.write("receipt.json", receipt)))

    def test_recovery_fraction_format(self):
        for stamp in ("2026-12-21:00:00.5+00:00", "2026-12-2101234.5Z",
                      "2026-12-21T00:00.5Z", "2026-12-21T00.5Z"):
            with self.subTest(stamp=stamp), self.assertRaisesRegex(ValueError, "drill_time"):
                p.recovery_time(stamp)
        expected = dt.datetime(2026, 12, 21, microsecond=500000, tzinfo=dt.timezone.utc)
        for stamp in ("2026-12-21T00:00:00.5Z", "2026-12-21 01:00:00,500+01:00"):
            with self.subTest(stamp=stamp):
                self.assertEqual(p.recovery_time(stamp), expected)

    def test_recovery_purpose(self):
        data, receipt = self.recovery_case(dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1))
        for request_fields in ({}, {"purpose": "completed"}):
            for receipt_fields in ({}, {"purpose": "completed"}):
                ref = self.write("receipt.json", {**receipt, **receipt_fields})
                self.assertEqual(p.recovery(self.root, dict(data, receipt=ref, **request_fields))["checked"], "records_only")
        for value in ("plan", "unknown", "Completed", "completed ", "", None, 1, False, [], {}):
            for request_use, receipt_use in [(value, "completed"), ("completed", value), (value, value)]:
                with self.subTest(request=request_use, receipt=receipt_use):
                    ref = self.write("receipt.json", dict(receipt, purpose=receipt_use))
                    with self.assertRaisesRegex(ValueError, "recovery_purpose"):
                        p.recovery(self.root, dict(data, purpose=request_use, receipt=ref))

    def test_recovery_cli(self):
        cases = [(-1, {}, {}, None),
                 (-1, {"purpose": "completed"}, {"purpose": "completed"}, None),
                 (1, {}, {}, "drill_time"),
                 (-1, {"purpose": "plan"}, {}, "recovery_purpose"),
                 (-1, {}, {"purpose": "plan"}, "recovery_purpose")]
        for days, request_fields, receipt_fields, error in cases:
            with self.subTest(days=days, request=request_fields, receipt=receipt_fields):
                data, receipt = self.recovery_case(dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days))
                ref = self.write("receipt.json", {**receipt, **receipt_fields})
                self.write("case.json", dict(data, receipt=ref, **request_fields))
                run = subprocess.run([sys.executable, "-B", str(KIT/"templates/lifecycle.py"),
                                      "recovery", "--input", "case.json"], cwd=self.root,
                                     capture_output=True, text=True, encoding="utf8")
                self.assertEqual(run.returncode, int(bool(error)), run.stdout + run.stderr)
                expected = (dict(status="FAIL", reason=error) if error else
                            dict(rpo=5, rto=60, checked="records_only"))
                self.assertEqual(json.loads(run.stdout), expected)

    def test_recovery(self):
        backup = self.write("backup.dat", "business")
        restored = "2026-01-01T10:01:00+00:00"
        receipt = dict(site="lab", reviewer="QA", result="PASS", sha256=backup["sha256"], restored=restored)
        data = dict(backup=backup, restored_data=self.write("restored.dat", "business"),
                    receipt=self.write("receipt.json", receipt), custodian="ops", rpo=5, rto=60,
                    restored=restored, checkpoint="2026-01-01T09:59:55+00:00",
                    failure="2026-01-01T10:00:00+00:00", retain_until="2099-01-01T00:00:00+00:00")
        self.assertEqual(p.recovery(self.root, data)["rpo"], 5)
        data["rto"] = 59
        with self.assertRaises(ValueError):
            p.recovery(self.root, data)

    def event(self, kind, **kw):
        self.data["events"].append(dict(id=kind, kind=kind, version="1.0.0", owner="ops",
                                        revision=self.data["revision"], tests=["TEST-1"], proof=self.record, **kw))

    def test_stage_receipts(self):
        for kind in ("build", "release", "deploy", "accept", "operate"):
            self.event(kind)
            event = self.data["events"][-1]
            for fields in ({}, {"purpose": "completed"}, {"result": "PASS"},
                           {"purpose": "completed", "result": "PASS"}):
                event.update(fields)
                self.assertEqual(lc.state(self.root, self.rows, self.data)["phase"], kind)
                for key in fields:
                    del event[key]
            for key, bad in (("purpose", "planned"), ("result", "FAIL"), ("result", "NOT_RUN"),
                             ("purpose", None), ("result", False), ("result", None), ("purpose", 1)):
                with self.subTest(kind=kind, key=key, bad=bad):
                    event[key] = bad
                    with self.assertRaisesRegex(ValueError, "stage_receipt"):
                        lc.state(self.root, self.rows, self.data)
                del event[key]
        self.event("incident", result="FAIL")
        self.assertEqual(lc.state(self.root, self.rows, self.data)["risks"], ["incident"])

    def test_stage_receipt_commands(self):
        self.data.update(vcs="git", revision=self.git(self.root), check=True)
        self.event("build")
        for fields in ({"purpose": "planned"}, {"result": "FAIL"}):
            self.write("LIFECYCLE.json", dict(self.data, events=[dict(self.data["events"][0], **fields)]))
            for args in [("status",), ("trace",), ("check", "--release", "current")]:
                with self.subTest(args=args, fields=fields):
                    self.contract_command(*args, error="stage_receipt")

    def test_npm_previous_identity(self):
        entry = dict(version="1", license="MIT", resolved="https://example.invalid/new")
        lock = self.write("lock.json", dict(packages={"node_modules/a": entry}))
        scan = dict(lock=lock["sha256"], tool="offline", result="PASS", findings=[])
        data = dict(licenses=["MIT"], lock=lock["file"], scan=self.write("scan.json", scan))
        os.link(self.root/"lock.json", self.root/"alias.json")
        for previous in ("lock.json", "alias.json"):
            with self.subTest(previous=previous), self.assertRaisesRegex(ValueError, "dependency_baseline"):
                p.dependencies(self.root, dict(data, previous=previous))
        data["previous"] = "previous.json"
        self.write("previous.json", dict(packages={"node_modules/a": entry}))
        self.assertEqual(p.dependencies(self.root, data)["changes"], [])
        entry["resolved"] = "https://example.invalid/old"
        self.write("previous.json", dict(packages={"node_modules/a": entry}))
        with self.assertRaisesRegex(ValueError, "dependency_review"):
            p.dependencies(self.root, data)

    def test_state(self):
        self.event("build")
        self.event("risk")
        self.assertEqual(lc.state(self.root, self.rows, self.data)["risks"], ["risk"])
        self.event("release")
        with self.assertRaises(ValueError):
            lc.state(self.root, self.rows, self.data)

    def test_release_history(self):
        self.event("build")
        self.write("LIFECYCLE.json", self.data)
        self.assertEqual(lc.gate(self.root, "1.0.0")["items"], 1)
        self.event("risk")
        self.write("LIFECYCLE.json", self.data)
        with self.assertRaisesRegex(ValueError, "release_history"):
            lc.gate(self.root, "1.0.0")

    def retired(self):
        for kind in lc.PHASES[:-1]:
            self.event(kind)
        keys = ["migration", "revocation", "archive", "notification"]
        receipt = dict(actions=keys, purpose="completed", result="PASS",
                       version=self.data["version"], revision=self.data["revision"])
        shared = self.write("complete.json", receipt)
        self.event("retire", **dict.fromkeys(keys, shared))
        return receipt

    def test_retirement_receipts(self):
        receipt = self.retired()
        def check():
            return lc.state(self.root, self.rows, self.data)
        self.assertEqual(check()["phase"], "retire")
        event = self.data["events"][-1]
        for key in receipt["actions"]:
            event[key] = self.write(key+".json", dict(receipt, actions=[key]))
        self.assertEqual(check()["phase"], "retire")
        for bad in (dict(actions=["migration"]), dict(actions=["revocation"]*2),
                    dict(actions=["revocation", "unknown"]), dict(actions="revocation"),
                    dict(version="2.0.0"), dict(revision="234"), dict(purpose="plan"),
                    dict(result="FAIL"), dict(result=True), dict(actions=[{}]), dict(extra="plan")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                event["revocation"] = self.write("bad.json", dict(receipt, **bad))
                check()
        for bad in ("legacy text", '{"actions":[],"actions":["revocation"]}', {}, []):
            event["revocation"] = self.write("bad.json", bad)
            with self.assertRaises(ValueError):
                check()
        event["revocation"] = dict(self.record, sha256="0"*64)
        with self.assertRaisesRegex(ValueError, "evidence_drift"):
            check()

    def contract_command(self, command, *args, error=None):
        run = subprocess.run([sys.executable, "-B", str(KIT/"templates/lifecycle.py"), command,
                              *args], cwd=self.root, capture_output=True, timeout=60)
        self.assertEqual(run.returncode, int(bool(error)), (run.stdout, run.stderr))
        response = json.loads(run.stdout)
        if error:
            self.assertEqual(response, dict(status="FAIL", reason=error))
        return response

    def test_retirement_boundaries(self):
        receipt = self.retired()
        event = self.data["events"][-1]
        for pair in (receipt["actions"][:2], receipt["actions"][2:]):
            ref = self.write(pair[0]+".json", dict(receipt, actions=pair))
            event.update(dict.fromkeys(pair, ref))
        with self.assertRaisesRegex(ValueError, "retirement_receipt"):
            lc.state(self.root, self.rows, self.data)
        event.update(dict.fromkeys(receipt["actions"], self.write("shared", receipt)))
        for key, value in (("purpose", "plan"), ("result", "FAIL")):
            event[key] = value
            with self.assertRaisesRegex(ValueError, "retirement_receipt"):
                lc.state(self.root, self.rows, self.data)
            del event[key]

    def test_retirement_commands(self):
        self.data.update(vcs="git", revision=self.git(self.root), check=True)
        receipt = self.retired()
        self.write("LIFECYCLE.json", self.data)
        self.contract_command("check", "--release", "current", error="release_history")
        self.assertEqual(self.contract_command("trace")["status"], "PASS")
        for bad, reason in [(dict(receipt, purpose="plan"), "retirement_receipt"),
                            (dict(receipt, result="FAIL"), "retirement_receipt"),
                            ("legacy text", "retirement_manual_review")]:
            self.data["events"][-1]["archive"] = self.write("attachment", bad)
            self.write("LIFECYCLE.json", self.data)
            for cmd in [("status",), ("trace",), ("check", "--release", "current")]:
                with self.subTest(cmd=cmd, reason=reason):
                    self.contract_command(*cmd, error=reason)

    def rollback_fixture(self, accepted):
        repos = []
        for name in ("api", "ui"):
            wd = self.root/name
            wd.mkdir()
            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=Lab",
                                                "-c", "user.email=t@example.invalid", *args],
                                               cwd=wd).decode().strip()
            git("init", "-q")
            pins = []
            for v in ("1.0.0", "1.1.0"):
                deps = {} if name == "api" else {"api": accepted if v == "1.0.0" else [v]}
                self.write(name+"/VERSION", v)
                self.write(name+"/rollback-contract.json", dict(id=name, version=v, accepts=deps))
                git("add", "VERSION", "rollback-contract.json")
                git("commit", "-qm", "test: TASK-1 pin contract")
                pins.append(git("rev-parse", "HEAD"))
            repos.append(dict(id=name, path=name, version=v, vcs="git", pin=pins[1],
                              rollback=pins[0], needs=list(deps), accepts=deps))
        joint = self.write("joint.json", dict(pins={r["id"]:r["pin"] for r in repos}, result="PASS"))
        return dict(repos=repos, joint=joint)

    def test_online_rollback(self):
        data = self.rollback_fixture(["1.0.0", "1.1.0"])
        self.assertEqual(p.system(self.root, data)["rollback_check"], "unverified")
        self.write("input.json", dict(data, rollback_mode="online"))
        report = self.contract_command("system", "--input", "input.json", "--require-contracts")
        self.assertEqual(report["rollback_check"], "online_compatible")
        self.assertEqual([x[0] for x in report["rollback"]], ["ui", "api"])
        for r in data["repos"]:
            self.assertEqual(p.revisions(self.root/r["id"], r)["revision"], r["pin"])
        data["repos"][1]["accepts"]["api"].append("1.0.0")
        with self.assertRaisesRegex(ValueError, "rollback_current"):
            p.system(self.root, dict(data, rollback_mode="online"))

    def test_rollback_full_pin(self):
        wd = self.root/"api"
        wd.mkdir()
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Lab",
                                            "-c", "user.email=t@example.invalid", *args], cwd=wd).decode().strip()
        git("init", "--object-format=sha256", "-q")
        self.write("api/VERSION", "1.0.0")
        self.write("api/rollback-contract.json", dict(id="api", version="1.0.0", accepts={}))
        git("add", "VERSION", "rollback-contract.json")
        git("commit", "-qm", "test: TASK-1 pin")
        pin = git("rev-parse", "HEAD")
        self.assertEqual(len(pin), 64)
        repo = dict(id="api", path="api", version="1.0.0", vcs="git", pin=pin,
                    rollback=pin[:40], needs=[], accepts={})
        joint = self.write("joint.json", dict(pins={"api": pin}, result="PASS"))
        for mode in ("online", "order"):
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, "rollback_pin"):
                p.system(self.root, dict(repos=[repo], joint=joint, rollback_mode=mode))

    def test_rollback_graph(self):
        data = self.rollback_fixture(["1.0.0"])
        with self.assertRaisesRegex(ValueError, "rollback_transition"):
            p.system(self.root, dict(data, rollback_mode="online"))
        current = {"api": ("1.1.0", {}), "ui": ("1.1.0", {"api":["1.1.0"]}),
                   "client": ("1.1.0", {"ui":["1.1.0"]})}
        target = {"api": ("1.0.0", {}), "ui": ("1.0.0", {"api":["1.1.0"]}),
                  "client": ("1.0.0", {"ui":["1.1.0", "1.0.0"]})}
        for issue, change in [("rollback_target", {}),
                              ("cycle_or_missing_dependency", {"api":("1.0.0", {"ui":["1.0.0"]})}),
                              ("cycle_or_missing_dependency", {"api":("1.0.0", {"absent":["1.0.0"]})}),
                              ("rollback_transition", {"ui":("1.0.0", {"api":["1.0.0"]})})]:
            with self.subTest(issue=issue), self.assertRaisesRegex(ValueError, issue):
                p.check_transitions(list(reversed(current)), current, {**target, **change})

    def python_lock(self, **change):
        entry = dict(name="Demo_Lib", version="1.0.0", source="internal", sha256="a"*64, license="MIT")
        return dict(format="python", distributions=[{**entry, **change}])

    def inventory_input(self, current):
        digest = self.write("current.json", current)["sha256"]
        scan = dict(lock=digest, tool="offline", findings=[], result="PASS")
        review = dict(lock=digest, changes=["demo-lib"], reviewer="QA", result="approved")
        return dict(format="python", lock="current.json", licenses=["MIT"],
                    scan=self.write("scan", scan), approval=self.write("approval", review))

    def test_python_inventory(self):
        data = self.inventory_input(self.python_lock())
        result = p.dependencies(self.root, data)
        self.assertEqual(result["changes"], ["demo-lib"])
        self.assertNotIn("internal", json.dumps(result))
        for bad in (dict(version=">=1"), dict(version="latest"), dict(version=""),
                    dict(name="-invalid"), dict(license="other"), dict(source=""),
                    dict(source="user:password@host"), dict(sha256="no"), dict(extra=True)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                p.dependencies(self.root, self.inventory_input(self.python_lock(**bad)))
        duplicate = self.python_lock()
        duplicate["distributions"] += self.python_lock(name="demo.lib")["distributions"]
        with self.assertRaises(ValueError):
            p.dependencies(self.root, self.inventory_input(duplicate))

    def test_python_independent_baseline(self):
        data = self.inventory_input(self.python_lock())
        del data["approval"]
        os.link(self.root/data["lock"], self.root/"alias.json")
        for prior in (data["lock"], "alias.json"):
            with self.subTest(prior=prior), self.assertRaisesRegex(ValueError, "dependency_baseline"):
                p.dependencies(self.root, dict(data, previous=prior))

    def test_python_review(self):
        self.write("old", self.python_lock())
        for change in (dict(source="mirror"), dict(sha256="b"*64), dict(version="1.0.1")):
            data = dict(self.inventory_input(self.python_lock(**change)), previous="old")
            self.assertEqual(p.dependencies(self.root, data)["changes"], ["demo-lib"])
            with self.assertRaisesRegex(ValueError, "scan_failed"):
                scan = dict(lc.load(self.root, "scan"), lock="0"*64)
                p.dependencies(self.root, dict(data, scan=self.write("bad", scan)))
            with self.assertRaisesRegex(ValueError, "dependency_review"):
                approval = dict(lc.load(self.root, "approval"), lock="0"*64)
                p.dependencies(self.root, dict(data, approval=self.write("bad", approval)))
            del data["approval"]
            with self.assertRaisesRegex(ValueError, "dependency_review"):
                p.dependencies(self.root, data)
        unchanged = dict(self.inventory_input(self.python_lock()), previous="old")
        del unchanged["approval"]
        self.assertEqual(p.dependencies(self.root, unchanged)["changes"], [])

    def test_contract_guard(self):
        data = self.inventory_input(self.python_lock())
        self.write("input.json", data)
        args = ("dependencies", "--input", "input.json", "--require-contracts")
        self.assertEqual(self.contract_command(*args)["changes"], ["demo-lib"])
        self.write("input.json", dict(data, format="unknown"))
        self.contract_command(*args, error="dependency_format")
        for name in ("portfolio.py", "lifecycle.py"):
            self.write(name, (KIT/"templates"/name).read_text("utf8"))
        self.write("portfolio.py", "def dependencies(root, data): return {'changes': []}")
        run = subprocess.run([sys.executable, "-B", "lifecycle.py", *args], cwd=self.root, capture_output=True)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stdout)["reason"], "contract_upgrade_required")

    def test_retire(self):
        for kind in lc.PHASES[:-1]:
            self.event(kind)
        self.event("incident")
        self.event("correct", ref="incident", cause="stale", action="refresh", result="PASS")
        actions = ["migration", "revocation", "archive", "notification"]
        receipt = self.write("retire.json", dict(version="1.0.0", revision="123", actions=actions,
                                                 result="PASS", purpose="completed"))
        self.event("retire", **dict.fromkeys(actions, receipt))
        self.assertEqual(lc.state(self.root, self.rows, self.data)["phase"], "retire")
        del self.data["events"][2]
        with self.assertRaises(ValueError):
            lc.state(self.root, self.rows, self.data)

    def test_trace(self):
        self.data.update(revision=self.git(self.root), vcs="git")
        self.event("build")
        result = p.trace(self.root, self.data)
        self.assertEqual(result["reverse"]["build"], ["TEST-1"])
        self.assertEqual(result["status"], "PASS")
        self.write("ROADMAP.md", self.route.replace("main.py", "test.py"))
        self.assertEqual(p.trace(self.root, self.data)["gaps"], ["TEST-1"])

    def test_feedback_pin(self):
        def check(*args, expected=0):
            p = subprocess.run([sys.executable, "-B", KIT/"templates/lifecycle.py",
                                "check", "--root", self.root, *args], capture_output=True)
            self.assertEqual(p.returncode, expected, p.stdout)
            return json.loads(p.stdout)

        name = "IMPROVEMENTS.json"
        failure = self.write("before.txt", "test_ok FAIL")
        data = dict(id="FIX-1", owner="dev", test="TEST-1", before=failure,
                    symptom="private symptom", state="open")
        pin = self.write(name, [data])["sha256"]
        args = ("--expect-feedback-sha256", pin)
        self.assertEqual(check(*args)["lessons"], {"FIX-1": "open"})
        self.assertEqual(check(*args, "--release", "1.0.0", expected=1)["reason"], "unresolved_feedback")
        self.event("build")
        self.event("release")
        self.write("LIFECYCLE.json", self.data)
        self.assertEqual(check("--expect-feedback-sha256", "0"*64, "--release", "1.0.0",
                               expected=1)["reason"], "feedback_digest_mismatch")
        self.write(name, [])
        self.assertEqual(check(*args, expected=1)["reason"], "feedback_digest_mismatch")
        (self.root/name).unlink()
        self.assertEqual(check("--release", "1.0.0")["lessons"], {})
        self.assertEqual(check(*args, "--release", "1.0.0", expected=1)["reason"], "missing_feedback")

    def test_feedback_pin_boundaries(self):
        name = "IMPROVEMENTS.json"
        pin = self.write(name, "\ufeff[\r\n]\r\n")["sha256"]
        self.assertEqual(lc.gate(self.root, "1.0.0", expect_feedback_sha256=pin)["lessons"], {})
        self.write(name, "[\n]\n")
        for bad in ("", "1"*63, "Z"*64, pin):
            with self.assertRaisesRegex(ValueError, "feedback_digest"):
                lc.gate(self.root, expect_feedback_sha256=bad)
        pin = self.write(name, '[{"id":1,"id":2}]')["sha256"]
        with self.assertRaisesRegex(ValueError, "duplicate_field"):
            lc.gate(self.root, expect_feedback_sha256=pin)
        p = subprocess.run([sys.executable, "-B", KIT/"templates/lifecycle.py", "brief",
                            "--root", self.root, "--expect-feedback-sha256", pin], capture_output=True)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout)["reason"], "feedback_digest_option")

    def test_improve(self):
        before = self.write("before.txt", "test_ok FAIL")
        data = dict(id="FIX-1", owner="dev", test="TEST-1", before=before, symptom="failure", state="open")
        self.write("IMPROVEMENTS.json", [data])
        with self.assertRaises(ValueError):
            lc.gate(self.root, "1.0.0")
        data.update(after=self.record, cause="drift", prevention="pin", rollback="restore", result="PASS",
                    state="closed", reviewer="qa", review=self.write("review.txt", "accepted"))
        self.write("IMPROVEMENTS.json", [data])
        self.assertEqual(lc.gate(self.root, "1.0.0")["lessons"]["FIX-1"]["hint"], "pin")
        self.write("result.txt", "FAIL")
        with self.assertRaises(ValueError):
            lc.gate(self.root)

    def test_propose(self):
        before = self.write("failure.txt", "test_ok FAIL")
        data = dict(owner="dev", before=before)
        drafts = lc.propose(self.root, data)["drafts"]
        self.assertEqual(drafts[0]["test"], "TEST-1")
        self.write("IMPROVEMENTS.json", drafts)
        self.assertFalse(lc.propose(self.root, data)["drafts"])

    def test_efficiency_rules(self):
        target = self.root/"sample"
        subprocess.check_output([sys.executable, "-B", KIT/"init_ai_kit.py", "--project-root", target,
                                 "--stack", "general", "--all", "--skill-policy", "local"])
        rules = (target/"AGENTS.md").read_text("utf8")
        for marker in ("CONTEXT.md", "TASK_CONTEXT.md", "TASK_INDEX.md", "ARCHITECTURE.md",
                       "VERIFICATION_CHEATSHEET.md", "ROADMAP.md", "L4", "授权", "手改", "恢复",
                       "不得", "阈值", "客户签收", "Conventional Commits", "降级", "最小权限",
                       "deploy/README_DEPLOY.md", "证据", "未执行", "按需", "强制"):
            self.assertIn(marker, rules)
        for skill in (target/".agents/skills").iterdir():
            self.assertIn("$"+skill.name, rules)
        self.assertLessEqual(len(rules), 2200)

    def test_efficiency_fingerprint(self):
        for name in ("AGENTS", "CONTEXT", "ARCHITECTURE"):
            self.write(name+".md", "old")
        self.write("TASK_INDEX.md", "|TASK-1|x|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 continue")
        first = lc.brief(self.root, None, 512, None)
        self.write("ARCHITECTURE.md", "new")
        updated = lc.brief(self.root, None, 512, first["fingerprint"])
        self.assertNotIn("unchanged", updated)
        self.assertTrue(lc.brief(self.root, None, 512, updated["fingerprint"])["unchanged"])
        (self.root/"ARCHITECTURE.md").unlink()
        self.assertNotIn("unchanged", lc.brief(self.root, None, 512, updated["fingerprint"]))

    def test_efficiency_select(self):
        self.write("test.py", "def test_ok_old(): pass")
        def select():
            result = lc.select_tests(self.root, {"files":["main.py", "main.py"]})
            self.assertTrue(result["full_gate_required"])
            return result
        self.assertEqual(select()["local"], "full")
        self.write("test.py", "def test_ok(): pass")
        self.write("ROADMAP.md", self.route+self.route.splitlines()[-1].replace("TEST-1", "TEST-2")+"\n")
        self.assertEqual(select()["cases"], ["test.py#test_ok"])
        self.assertEqual(len(select()["focus"]), 2)
        for change in (self.route.replace("verified", "blocked"),
                       self.route.replace("test.py", "gone.py"), self.route.replace("test.py", "../x")):
            self.write("ROADMAP.md", change)
            self.assertEqual(select()["local"], "full")
        with self.assertRaises(ValueError):
            lc.select_tests(self.root, {"files":"main.py"})

    def metrics_pair(self):
        point = dict(input_tokens=20, output_tokens=8, minutes=2, reads=1, passed=True,
                     model="demo", scope="fixture", acceptance="case-v1")
        return dict(task=" CASE-1 ", before=point, after=dict(point, input_tokens=15))

    def test_metrics_point_source(self):
        for source in ("measured", "synthetic", "unspecified"):
            pair = self.metrics_pair()
            data = dict(source=source, samples=[pair])
            expected = lc.metrics(data)
            pair["source"] = pair["before"]["source"] = pair["after"]["source"] = source
            self.assertEqual(lc.metrics(data), expected)
            for side in ("before", "after"):
                for invalid in ("synthetic" if source == "measured" else "measured", None, "", 1):
                    bad = dict(pair, **{side: dict(pair[side], source=invalid)})
                    with self.subTest(source=source, side=side, invalid=invalid):
                        with self.assertRaisesRegex(ValueError, "mixed_source"):
                            lc.metrics(dict(source=source, samples=[bad]))
        legacy = self.metrics_pair()
        legacy["before"]["source"] = "measured"
        with self.assertRaisesRegex(ValueError, "mixed_source"):
            lc.metrics(dict(samples=[legacy]))

    def test_metrics_point_task(self):
        pair = self.metrics_pair()
        expected = lc.metrics(dict(samples=[pair]))
        pair["before"]["task"] = "CASE-1"
        pair["after"]["task"] = " CASE-1"
        self.assertEqual(lc.metrics(dict(samples=[pair])), expected)
        for side in ("before", "after"):
            for invalid in ("CASE-2", "case-1", "CASE-1.1", None, " ", 1):
                bad = dict(pair, **{side: dict(pair[side], task=invalid)})
                with self.subTest(side=side, invalid=invalid):
                    with self.assertRaisesRegex(ValueError, "sample_tasks"):
                        lc.metrics(dict(samples=[bad]))
        for invalid in ("CASE-2", None, 1):
            with self.assertRaisesRegex(ValueError, "sample_tasks"):
                lc.metrics(dict(samples=[dict(pair, task=invalid)]))

    def test_metrics_identity_cli(self):
        first = self.metrics_pair()
        second = dict(self.metrics_pair(), task="CASE-2")
        for field, value, reason in [("source", "synthetic", "mixed_source"),
                                     ("task", "CASE-1", "sample_tasks")]:
            bad = dict(second, after=dict(second["after"], **{field: value}))
            self.write("batch.json", dict(source="measured", samples=[first, bad]))
            result = subprocess.run([sys.executable, "-B", KIT/"templates/lifecycle.py", "metrics",
                                     "--input", "batch.json"], cwd=self.root, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout), dict(status="FAIL", reason=reason))

    def test_efficiency_metrics(self):
        point = dict(input_tokens=200, output_tokens=100, minutes=5, reads=4, cached_input_tokens=20,
                     rework=1, passed=True, model="test", scope="same", acceptance="suite-v1")
        sample = dict(before=point, after=dict(point, input_tokens=100, output_tokens=220,
                      rework=2, cached_input_tokens=60), task="TASK-1")
        result = lc.metrics(dict(samples=[sample], source="synthetic"))
        self.assertEqual(result["source"], "synthetic")
        self.assertEqual(result["saved"]["total_tokens"], -20)
        self.assertEqual(result["saved"]["uncached_input_tokens"], 140)
        self.assertEqual(result["saved"]["rework"], -1)
        self.assertEqual(lc.metrics(dict(samples=[]))["saved"], None)
        self.assertEqual(lc.metrics(dict(samples=[sample]))["source"], "unspecified")
        self.assertEqual(lc.metrics(dict(samples=[sample], source="measured"))["source"], "measured")
        for change in (dict(acceptance="different"), dict(scope="changed"), dict(model="other"),
                       dict(cached_input_tokens=101), dict(rework=True), dict(acceptance=" ")):
            with self.assertRaises(ValueError):
                lc.metrics(dict(source="measured", samples=[dict(sample, after=dict(sample["after"], **change))]))
        with self.assertRaises(ValueError):
            lc.metrics(dict(source="measured", samples=[dict(sample, source="synthetic")]))
        with self.assertRaises(ValueError):
            legacy = {k:v for k,v in point.items() if k != "acceptance"}
            lc.metrics(dict(source="measured", samples=[dict(sample, before=legacy, after=legacy)]))
        for field in ("rework", "cached_input_tokens", "acceptance"):
            after = sample["after"].copy()
            del after[field]
            with self.assertRaises(ValueError):
                lc.metrics(dict(source="measured", samples=[dict(sample, after=after)]))
        with self.assertRaises(ValueError):
            lc.metrics(dict(samples=[dict(sample, task=" ")]))
        with self.assertRaises(ValueError):
            lc.metrics(dict(samples=[sample, dict(sample, task="TASK-1 ")]))

    def test_evolution_study(self):
        point = dict(model="fixture", scope="start-a", acceptance="suite-v1", passed=True,
                     input_tokens=100, output_tokens=20, cached_input_tokens=60, minutes=15, reads=5, rework=1)
        pair = dict(task="T1", before=point, after=dict(point, input_tokens=70, minutes=10))
        plan = dict(source="synthetic", cohort="kit", samples=[pair,
                    dict(pair, task="T2", after=dict(point, input_tokens=110, minutes=20)),
                    dict(pair, task="T3", after=dict(point, passed=False, rework=3)),
                    dict(pair, task="T4", before=None)])
        report = lc.study(plan)
        self.assertEqual((report["included"], report["excluded"], report["unpaired"]), (2, 2, 1))
        self.assertEqual(report["failed"], {"before":0, "after":1})
        self.assertEqual(report["observed"]["after"]["rework"], 6)
        self.assertEqual(report["paired"]["saved"]["total_tokens"], 20)
        self.assertEqual(report["median_saved"]["total_tokens"], 10)
        self.assertEqual(report["median_saved"]["minutes"], 0)
        self.assertEqual(report["paired"]["before"]["cached_input_tokens"], 120)
        self.assertEqual(report["benefit"], "unknown")
        for cohort in ("kit", "project"):
            empty = lc.study(dict(source="measured", cohort=cohort, samples=[]))
            self.assertEqual(empty["benefit"], "unknown")
            self.assertIsNone(empty["median_saved"])
        for bad in (dict(pair, source="measured"), dict(pair, cohort="project"),
                    dict(pair, after=dict(point, model="different")),
                    dict(pair, before=dict(point, cached_input_tokens=150)),
                    dict(pair, after=dict(point, passed=0)), dict(pair, after=dict(point, rework=None)),
                    dict(pair, after=dict(point, passed=False, task="other"))):
            with self.assertRaises(ValueError):
                lc.study(dict(plan, samples=[bad]))
        with self.assertRaisesRegex(ValueError, "sample_tasks"):
            lc.study(dict(plan, samples=[pair, pair]))

    def timed_pair(self, task="CASE-1", before=1250, after=750):
        pair = dict(self.metrics_pair(), task=task)
        for side, ms in (("before", before), ("after", after)):
            pair[side].update(elapsed_ms=ms, minutes=0, cached_input_tokens=5, rework=0)
        return pair

    def test_metrics_elapsed(self):
        pair = self.timed_pair(before=1, after=300)
        second = self.timed_pair("CASE-2", 99, 0)
        result = lc.metrics(dict(samples=[pair, second]))
        for side, ms in (("before", 100), ("after", 300), ("saved", -200)):
            self.assertEqual(result[side]["elapsed_ms"], ms)
            self.assertEqual(result[side]["elapsed_seconds"], ms / 1000)
        self.assertEqual(result["saved"]["minutes"], 0)
        self.assertEqual(result["saved"]["total_tokens"], 10)
        for samples in ([self.metrics_pair(), second], [second, self.metrics_pair()]):
            with self.assertRaisesRegex(ValueError, "counter"):
                lc.metrics(dict(samples=samples))
        for value in (True, None, -1, "100", 1.0):
            with self.assertRaisesRegex(ValueError, "counter"):
                lc.metrics(dict(samples=[self.timed_pair(after=value)]))

    def test_study_elapsed(self):
        rows = [self.timed_pair("P1", 1, 300), self.timed_pair("P2", 100, 0),
                self.timed_pair("F", 240, 560), self.timed_pair("U", 1, 12)]
        rows[2]["after"]["passed"] = False
        rows[3]["before"] = None
        report = lc.study(dict(cohort="project", source="synthetic", samples=rows))
        self.assertEqual((report["included"], report["excluded"], report["unpaired"]), (2, 2, 1))
        self.assertEqual(report["failed"], {"before": 0, "after": 1})
        self.assertEqual(report["observed"]["before"]["elapsed_ms"], 341)
        self.assertEqual(report["observed"]["after"]["elapsed_seconds"], 0.872)
        self.assertEqual(report["paired"]["saved"]["elapsed_ms"], -199)
        self.assertEqual(report["median_saved"]["elapsed_ms"], -99.5)
        self.assertEqual(report["median_saved"]["elapsed_seconds"], -0.0995)
        self.assertEqual(report["benefit"], "unknown")
        only = lc.study(dict(cohort="kit", source="measured", samples=rows[3:]))
        self.assertIsNone(only["median_saved"])
        self.assertIsNone(only["paired"]["saved"])
        self.assertEqual(only["observed"]["before"]["points"], 0)
        self.assertEqual(only["observed"]["before"]["elapsed_ms"], 0)
        self.assertEqual(only["observed"]["after"]["elapsed_ms"], 12)

    def test_study_elapsed_invalid(self):
        for side, other in (("before", "after"), ("after", "before")):
            for missing_side in (True, False):
                for invalid in ("absent", None, True, 1.5, -1, "1"):
                    bad = self.timed_pair("bad")
                    if missing_side:
                        bad[other] = None
                    else:
                        bad[side]["passed"] = False
                    if invalid == "absent":
                        del bad[side]["elapsed_ms"]
                    else:
                        bad[side]["elapsed_ms"] = invalid
                    for rows in ([bad, self.timed_pair()], [self.timed_pair(), bad]):
                        with self.subTest(side=side, missing=missing_side, invalid=invalid):
                            with self.assertRaisesRegex(ValueError, "counter"):
                                lc.study(dict(cohort="kit", source="measured", samples=rows))
        # Only the unpaired observation declares timing. Earlier rows must still provide it.
        old = self.timed_pair()
        for side in ("before", "after"):
            del old[side]["elapsed_ms"]
        only = dict(self.timed_pair("last"), before=None)
        with self.assertRaisesRegex(ValueError, "counter"):
            lc.study(dict(cohort="kit", source="synthetic", samples=[old, only]))
        for rows in ([self.timed_pair(before=10**1000)],
                     [self.timed_pair(before=10**15), self.timed_pair("B", 1, 1)]):
            for fn in (lc.metrics, lc.study):
                with self.assertRaisesRegex(ValueError, "elapsed_range"):
                    fn(dict(cohort="kit", source="synthetic", samples=rows))

    def test_elapsed_cli(self):
        def run(cmd, data, code=0, strict=True):
            self.write("input.json", data)
            args = [sys.executable, "-B", str(KIT/"templates/lifecycle.py"), cmd, "--input", "input.json"]
            result = subprocess.run(args + (["--require-elapsed-ms"] if strict else []),
                                    cwd=self.root, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, code, result.stderr)
            return json.loads(result.stdout)
        batch = dict(samples=[self.timed_pair()], source="measured", cohort="kit")
        measured = run("metrics", batch)
        self.assertEqual(run("study", batch)["paired"], measured)
        self.assertEqual(measured["saved"]["elapsed_seconds"], 0.5)
        for side in ("before", "after"):
            del batch["samples"][0][side]["elapsed_ms"]
        for cmd in ("metrics", "study"):
            legacy = run(cmd, batch, strict=False)
            self.assertNotIn("elapsed_", json.dumps(legacy))
            self.assertEqual(run(cmd, batch, 1)["reason"], "elapsed_required")
            self.assertEqual(run(cmd, dict(batch, samples=[]), 1)["reason"], "elapsed_required")
        self.assertEqual(run("brief", batch, 1)["reason"], "elapsed_option")

    def test_time_basis_metrics(self):
        rows = [self.timed_pair(), self.timed_pair("B")]
        for side in ("before", "after"):
            rows[1][side]["scope"] = "other-task"
        batch = dict(samples=rows, source="synthetic", cohort="kit")
        old = lc.metrics(batch)
        self.assertNotIn("time_basis", old)
        for basis in ("machine", "human"):
            rows[0]["before"]["time_basis"] = rows[1]["time_basis"] = basis
            data = dict(batch, time_basis=basis)
            self.assertEqual(lc.metrics(data), dict(old, time_basis=basis))
            report = lc.study(data, require_time_basis=True)
            self.assertEqual(report["time_basis"], basis)
            self.assertEqual(report["paired"], lc.metrics(data))
            self.assertEqual(report["median_saved"]["elapsed_ms"], 500)
        rows[1]["time_basis"] = "machine"
        for command in (lc.metrics, lc.study):
            with self.assertRaisesRegex(ValueError, "time_basis"):
                command(data)

    def test_time_basis_study(self):
        for side, other in (("after", "before"), ("before", "after")):
            for single in (True, False):
                row = self.timed_pair("B")
                if single:
                    row[other] = None
                else:
                    row[side]["passed"] = False
                row[side]["time_basis"] = "human"
                data = dict(cohort="project", source="synthetic", time_basis="human", samples=[row])
                report = lc.study(data)
                self.assertEqual(report["paired"]["time_basis"], "human")
                self.assertEqual(report["observed"][side]["elapsed_ms"], row[side]["elapsed_ms"])
                self.assertIsNone(report["paired"]["saved"])
                self.assertEqual(report["benefit"], "unknown")
                data["samples"].insert(0, self.timed_pair())
                row[side]["time_basis"] = "machine"
                with self.assertRaisesRegex(ValueError, "time_basis"):
                    lc.study(data)

    def test_time_basis_invalid(self):
        for cmd in (lc.metrics, lc.study):
            for value in (None, True, 0, [], {}, "", " human", "MACHINE", "other", "machine"):
                for level in ("batch", "task", "before", "after"):
                    row = self.timed_pair()
                    for side in ("before", "after"):
                        del row[side]["elapsed_ms"]
                    batch = dict(source="synthetic", cohort="kit", samples=[row])
                    node = {"batch": batch, "task": row, "before": row["before"], "after": row["after"]}[level]
                    node["time_basis"] = value
                    if level != "batch":
                        with self.assertRaisesRegex(ValueError, "time_basis"):
                            cmd(batch)
                        batch["time_basis"] = "human"
                    elif value == "machine":
                        self.assertEqual(cmd(batch)["time_basis"], value)
                        continue
                    with self.assertRaisesRegex(ValueError, "time_basis"):
                        cmd(batch)

    def test_time_basis_cli(self):
        def run(cmd, data, *flags, code=0):
            self.write("input.json", data)
            args = [sys.executable, "-B", str(KIT/"templates/lifecycle.py"), cmd,
                    "--input", "input.json", *flags]
            result = subprocess.run(args, cwd=self.root, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, code, result.stderr)
            return json.loads(result.stdout)
        strict = "--require-time-basis"
        ms = "--require-elapsed-ms"
        legacy = dict(source="synthetic", cohort="kit", samples=[self.timed_pair()])
        for cmd in ("study", "metrics"):
            self.assertNotIn("time_basis", json.dumps(run(cmd, legacy)))
            self.assertEqual(run(cmd, legacy, strict, code=1)["reason"], "time_basis_required")
            data = dict(legacy, time_basis="human")
            self.assertEqual(run(cmd, data, strict, ms)["time_basis"], "human")
            empty = dict(data, samples=[])
            self.assertEqual(run(cmd, empty, strict)["source"], "unknown")
            self.assertEqual(run(cmd, empty, strict, ms, code=1)["reason"], "elapsed_required")
            row = self.timed_pair()
            row["after"]["time_basis"] = "machine"
            self.assertEqual(run(cmd, dict(data, samples=[row]), code=1)["reason"], "time_basis")
        self.assertEqual(run("brief", legacy, strict, code=1)["reason"], "time_basis_option")

    def test_read_plan_counts(self):
        req = self.reading_request()
        self.write("history.md", "历史\n")
        req["optional"] += ["history.md", "main.py", "test.py", "AGENTS.md"]
        cold = lc.read_plan(self.root, req)
        self.assertEqual(cold["reason"], "first_read")
        self.assertEqual((cold["optional_files"], cold["optional_chars"]), (1, 3))
        self.assertEqual((cold["deferred_files"], cold["deferred_chars"]), (0, 0))
        warm = dict(req, same_session=True, since=cold["fingerprint"])
        report = lc.read_plan(self.root, warm)
        self.assertEqual((report["mode"], report["reason"]), ("targeted", "reused"))
        self.assertEqual((report["deferred_files"], report["deferred_chars"]), (1, 3))
        self.assertEqual(report["full_chars"] - report["read_chars"], 3)
        self.assertTrue({"main.py", "test.py", "AGENTS.md"} <= set(report["read"]))
        promoted = lc.read_plan(self.root, dict(warm, required=["history.md"]))
        self.assertEqual((promoted["reason"], promoted["optional_files"]), ("fingerprint_changed", 0))
        self.assertIn("history.md", promoted["read"])
        self.assertTrue(promoted["full_gate_required"])

    def test_read_plan_reasons(self):
        req = self.reading_request()
        warm = dict(req, same_session=True, since=lc.read_plan(self.root, req)["fingerprint"])

        def full(expected, data, budget=1200):
            plan = lc.read_plan(self.root, data, budget)
            self.assertEqual((plan["mode"], plan["reason"]), ("full", expected))
            self.assertEqual((plan["deferred_files"], plan["deferred_chars"]), (0, 0))
            self.assertTrue(plan["full_gate_required"])
            self.assertIn("history.md", plan["read"])

        full("different_session", dict(warm, same_session=False))
        full("different_session", dict(warm, same_session=1))
        full("fingerprint_changed", dict(warm, since="old"))
        full("high_risk", dict(warm, risk="L3"))
        self.write("other.py", "other")
        full("unmapped", dict(warm, files=["other.py"]))
        self.write("test.py", "no marker")
        full("invalid_route", warm)
        self.write("test.py", "def test_ok(): pass")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 " + "x"*600)
        full("truncated", warm, 512)
        self.write("CONTEXT.md", "legacy")
        full("missing_phase", warm)
        self.write("CONTEXT.md", "<!-- handoff-phase: source -->")
        self.write("TASK_INDEX.md", "|TASK-1|resume_when: reviewed|blocked|")
        full("blocked", warm)

    def reading_request(self):
        self.write("AGENTS.md", "rules")
        self.write("CONTEXT.md", "<!-- handoff-phase: source -->\ncontext")
        self.write("TASK_INDEX.md", "|TASK-1|x|active|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 continue")
        self.write("history.md", "optional")
        return dict(files=["main.py"], required=[], optional=["history.md"], risk="L2")

    def test_read_plan_approval_example(self):
        self.reading_request()
        guide = lc.text(KIT, "templates/LIFECYCLE.md")
        section = guide.split("### 多份审批原件\n", 1)
        self.assertEqual(len(section), 2)
        example = section[1].split("```json\n", 1)[1].split("\n```", 1)[0]
        request = json.loads(example, object_pairs_hook=lc.unique)
        originals = {"docs/approval.md", "review/gate/consent.md"}
        rules = {"review/AGENTS.md", "review/gate/AGENTS.md"}
        self.assertCountEqual(request["required"], originals)
        self.assertEqual(request["risk"], "L4")
        self.assertEqual(request["optional"], ["history.md"])
        self.assertEqual(request["files"], ["main.py"])
        for name in originals | rules:
            self.write(name, "synthetic")
        self.write("read.json", request)
        output = subprocess.check_output(
            [sys.executable, "-B", str(KIT/"templates/lifecycle.py"), "read-plan",
             "--input", "read.json", "--budget", "1200"], cwd=self.root)
        first = json.loads(output)
        self.assertEqual(first, lc.read_plan(self.root, request, 1200))
        self.assertEqual(first["mode"], "full")
        self.assertTrue(first["full_gate_required"])
        self.assertTrue(originals | rules <= set(first["read"]))
        repeat = dict(request, since=first["fingerprint"], same_session=True)
        self.assertEqual(lc.read_plan(self.root, repeat, 1200), first)
        (self.root/"review/gate/consent.md").unlink()
        with self.assertRaisesRegex(ValueError, "missing_or_large_file"):
            lc.read_plan(self.root, repeat, 1200)

    def test_read_plan_approval_scope(self):
        skill = lc.text(KIT, "templates/skills/roadmap.md")
        guidance = [line for line in skill.splitlines() if line.startswith("多份审批原件")]
        self.assertEqual(len(guidance), 1)
        for term in ("独立清单", "逐项核对 required 和返回的 read", "勿将必读项放入 optional"):
            self.assertIn(term, guidance[0])
        request = self.reading_request()
        approval, consent = "docs/approval.md", "review/gate/consent.md"
        rule = "review/gate/AGENTS.md"
        for name in (approval, consent, rule):
            self.write(name, "original")
        request["required"] = [approval, consent]
        first = lc.read_plan(self.root, request)
        repeat = dict(request, same_session=True, since=first["fingerprint"])
        warm = lc.read_plan(self.root, repeat)
        self.assertEqual(warm["mode"], "targeted")
        self.assertTrue({approval, consent, rule} <= set(warm["read"]))
        self.assertNotIn("history.md", warm["read"])
        self.assertTrue(warm["full_gate_required"])
        for name in (approval, consent, rule):
            self.write(name, "changed")
            self.assertEqual(lc.read_plan(self.root, repeat)["mode"], "full")
            self.write(name, "original")
        # A nonempty list and a full response can both omit the second original.
        omitted = lc.read_plan(self.root, dict(repeat, required=[approval]))
        self.assertEqual(omitted["mode"], "full")
        self.assertEqual({approval, consent} - set(omitted["read"]), {consent})
        self.assertNotIn(rule, omitted["read"])
        optional = dict(repeat, required=[approval], optional=[consent])
        changed = lc.read_plan(self.root, optional)
        self.assertEqual(changed["mode"], "full")
        self.assertIn(consent, changed["read"])
        optional["since"] = changed["fingerprint"]
        reused = lc.read_plan(self.root, optional)
        self.assertEqual(reused["mode"], "targeted")
        self.assertNotIn(consent, reused["read"])
        self.assertTrue(reused["full_gate_required"])

    def test_read_plan_handoff(self):
        request = self.reading_request()
        rows = "|任务|状态|详情|\n|TASK-1|{}|[card](docs/tasks/one.md)|"
        for state, detail, reason in (("", "task", "missing_status"),
                                      ("blocked", "task", "no_resume"),
                                      ("active", "状态：done", "status_mismatch")):
            with self.subTest(reason=reason):
                self.write("TASK_INDEX.md", rows.format(state))
                self.write("docs/tasks/one.md", detail)
                with self.assertRaisesRegex(ValueError, reason):
                    lc.read_plan(self.root, request)
        self.write("CONTEXT.md", "old project")
        with self.assertRaisesRegex(ValueError, "status_mismatch"):
            lc.read_plan(self.root, request)

    def test_read_plan_status_boundaries(self):
        request = self.reading_request()
        header = "|任务|说明|状态|\n"
        for desc, state, reason in ((r"x\|y", "", "missing_status"),
                                    (r"x\|y", "blocked", "no_resume"),
                                    (r"x\|y", "done", "closed_task"),
                                    ("恢复条件： ", "blocked", "no_resume")):
            with self.subTest(desc=desc, state=state):
                self.write("TASK_INDEX.md", header+f"|TASK-1|{desc}|{state}|")
                with self.assertRaisesRegex(ValueError, reason):
                    lc.read_plan(self.root, request)
        for state, body, reason in (("blocked", "resume_when:\nstatus: blocked", "no_resume"),
                                    ("active", "status: active\n状态：done", "status_mismatch"),
                                    ("active", "状态：\n正文", "missing_status")):
            with self.subTest(body=body):
                self.write("TASK_INDEX.md", header+f"|TASK-1|[card](docs/tasks/one.md)|{state}|")
                self.write("docs/tasks/one.md", body)
                with self.assertRaisesRegex(ValueError, reason):
                    lc.read_plan(self.root, request)
        self.write("TASK_INDEX.md", header+r"|TASK-1|x\|y 恢复条件：收到确认|blocked|")
        first = lc.read_plan(self.root, request)
        warm = dict(request, since=first["fingerprint"], same_session=True)
        self.assertEqual(lc.read_plan(self.root, warm)["mode"], "full")

    def test_read_plan_aliases(self):
        request = self.reading_request()
        card, alias = "docs/tasks/card.md", "docs/tasks/CARD.md"
        self.write(card, "status: active")
        shared = (self.root/alias).exists()
        if not shared:
            self.write(alias, "second card")
        self.write("TASK_INDEX.md", f"|TASK-1|[a]({card}) [b]({alias})|active|")
        request["optional"].append(alias)
        first = lc.read_plan(self.root, request)
        warm = lc.read_plan(self.root, dict(request, since=first["fingerprint"], same_session=True))
        self.assertEqual(warm["mode"], "targeted")
        for plan in (first, warm):
            self.assertEqual(sum(name.lower() == card for name in plan["read"]), 1 if shared else 2)
        self.assertEqual(warm["full_chars"]-warm["read_chars"], len("optional"))

    def test_read_plan_task_cards(self):
        request = self.reading_request()
        card = "docs/tasks/one.md"
        second = "docs/tasks/sub/two.md"
        rules = ("docs/AGENTS.md", "docs/tasks/AGENTS.md", "docs/tasks/sub/AGENTS.md")
        for path in (card, second, *rules, "docs/tasks/other.md"):
            self.write(path, "instructions")
        self.write("TASK_INDEX.md", "|任务|状态|链接|\n"
                   "|TASK-1|active|[a](./docs/tasks/%6Fne.md#start) [b](docs/tasks/sub/two.md) "
                   "[dup](docs/tasks/one.md) [web](https://example.invalid)|\n"
                   "|TASK-10|done|[other](docs/tasks/other.md)|")
        request["optional"].append(card)
        first = lc.read_plan(self.root, request)
        warm = dict(request, since=first["fingerprint"], same_session=True)
        plan = lc.read_plan(self.root, warm)
        self.assertEqual(plan["mode"], "targeted")
        self.assertTrue({card, second, *rules} <= set(plan["read"]))
        self.assertEqual(plan["read"].count(card), 1)
        self.assertNotIn("docs/tasks/other.md", plan["read"])
        self.assertNotIn("history.md", plan["read"])
        self.assertTrue(plan["full_gate_required"])
        for path in (second, *rules):
            self.write(path, "updated")
            changed = lc.read_plan(self.root, warm)
            self.assertEqual(changed["mode"], "full")
            self.assertNotEqual(changed["fingerprint"], first["fingerprint"])
            self.write(path, "instructions")

    def test_read_plan_link_errors(self):
        request = self.reading_request()
        card = "docs/tasks/one.md"
        for link, reason in ((card, "missing_link"), ("../out.md", "unsafe_link"),
                             ("docs/tasks/.env/info.md", "unsafe_link"),
                             ("docs/tasks/.svn/info.md", "unsafe_link")):
            with self.subTest(link=link):
                self.write("TASK_INDEX.md", f"|TASK-1|[card]({link})|active|")
                with self.assertRaisesRegex(ValueError, reason):
                    lc.read_plan(self.root, request)
        self.write("TASK_INDEX.md", f"|TASK-1|[card]({card})|active|")
        (self.root/card).mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "missing_link"):
            lc.read_plan(self.root, request)
        (self.root/card).rmdir()
        self.write(card, "task\x00body")
        with self.assertRaisesRegex(ValueError, "non_text"):
            lc.read_plan(self.root, request)
        (self.root/card).write_bytes(b"\xff")
        with self.assertRaises(UnicodeDecodeError):
            lc.read_plan(self.root, request)

    def test_read_plan_blocked_legacy(self):
        request = self.reading_request()
        for state, context, note in (("blocked", "<!-- handoff-phase: source -->", "resume_when: reviewed"),
                                      ("已阻塞", "<!-- handoff-phase: source -->", "恢复条件：已复核"),
                                      ("active", "legacy project", "old task")):
            with self.subTest(state=state):
                self.write("CONTEXT.md", context)
                self.write("TASK_INDEX.md", f"|TASK-1|[card](docs/tasks/one.md)|{state}|")
                self.write("docs/tasks/one.md", note)
                first = lc.read_plan(self.root, request)
                again = lc.read_plan(self.root, dict(request, same_session=True, since=first["fingerprint"]))
                self.assertEqual(again["mode"], "full")
                self.assertIn("docs/tasks/one.md", again["read"])
                self.assertIn("history.md", again["read"])
                self.assertTrue(again["full_gate_required"])

    def test_read_plan_invalid_routes(self):
        request = self.reading_request()
        self.write("qa/AGENTS.md", "test rules")
        self.write("qa/api/AGENTS.md", "API rules")
        self.write("qa/api/test.py", "def renamed(): pass")
        other = self.route.splitlines()[-1].replace("TEST-1", "TEST-2").replace("REQ-1", "REQ-2")
        invalid = self.route.replace("test.py#", "qa/api/test.py#")
        for state in ("verified", "planned", "blocked", "active"):
            with self.subTest(state=state):
                self.write("ROADMAP.md", invalid.replace("verified", state)+other+"\n")
                first = lc.read_plan(self.root, request)
                warm = dict(request, since=first["fingerprint"], same_session=True)
                plan = lc.read_plan(self.root, warm)
                self.assertEqual(plan["mode"], "full")
                self.assertTrue(plan["full_gate_required"])
                self.assertEqual(plan["cases"], ["test.py#test_ok"])
                self.assertTrue({"qa/AGENTS.md", "qa/api/AGENTS.md", "qa/api/test.py",
                                 "test.py", "history.md"} <= set(plan["read"]))
                self.write("qa/api/AGENTS.md", state)
                self.assertNotEqual(first["fingerprint"], lc.read_plan(self.root, warm)["fingerprint"])

    def test_read_plan_unavailable(self):
        request = self.reading_request()
        self.write("ROADMAP.md", self.route.replace("main.py", "src/main.py"))
        self.write("src/AGENTS.md", "source rules")
        reverse = dict(request, files=["test.py"])
        with self.assertRaisesRegex(ValueError, "missing_or_large_file"):
            lc.read_plan(self.root, reverse)
        self.write("src/main.py", "ok")
        self.write("test.py", "renamed")
        self.assertIn("src/AGENTS.md", lc.read_plan(self.root, reverse)["read"])
        forward = dict(request, files=["src/main.py"])
        (self.root/"test.py").write_bytes(b"\xff")
        with self.assertRaises(UnicodeDecodeError):
            lc.read_plan(self.root, forward)
        (self.root/"test.py").unlink()
        with self.assertRaisesRegex(ValueError, "missing_or_large_file"):
            lc.read_plan(self.root, forward)
        self.write("ROADMAP.md", self.route.replace("test.py#", "../outside.py#"))
        with self.assertRaisesRegex(ValueError, "unsafe_path"):
            lc.read_plan(self.root, request)

    def test_read_plan_budget(self):
        request = self.reading_request()
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 "+"x"*600)

        def run(command, *args, code=0):
            self.write("reading.json", request)
            result = subprocess.run([sys.executable, "-B", str(KIT/"templates/lifecycle.py"), command,
                                     "--input", "reading.json", *args], cwd=self.root, capture_output=True)
            self.assertEqual(result.returncode, code, result.stdout)
            return json.loads(result.stdout)

        self.assertTrue(run("brief", "--budget", "512")["truncated"])
        first = run("read-plan")
        request.update(same_session=True, since=first["fingerprint"])
        self.assertEqual(run("read-plan", "--budget", "1200")["mode"], "targeted")
        small = run("read-plan", "--budget", "512")
        self.assertEqual(small["mode"], "full")
        request["since"] = small["fingerprint"]
        self.assertEqual(run("read-plan", "--budget", "512")["mode"], "full")
        for bad in ("511", "12001"):
            self.assertEqual(run("read-plan", "--budget", bad, code=1)["reason"], "budget_range")
        request["since"] = first["fingerprint"]
        self.assertEqual(run("read-plan", "--budget", "12000")["mode"], "full")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 "+"x"*1400)
        self.assertFalse(run("brief")["truncated"])
        request["since"] = run("read-plan")["fingerprint"]
        self.assertEqual(run("read-plan")["mode"], "full")

    def test_read_plan_text(self):
        request = self.reading_request()
        self.write("policy.md", "\ufeff审批")
        request["required"] = ["policy.md"]
        request.update(same_session=True, since=lc.read_plan(self.root, request)["fingerprint"])
        self.assertEqual(lc.read_plan(self.root, request)["mode"], "targeted")
        for name in ("policy.md", "history.md", "test.py", "AGENTS.md"):
            with self.subTest(name=name):
                original = (self.root/name).read_bytes()
                self.write(name, "old\x00notes")
                with self.assertRaisesRegex(ValueError, "non_text"):
                    lc.read_plan(self.root, request)
                (self.root/name).write_bytes(original)

    def test_evolution_read_plan(self):
        for name in ("AGENTS", "CONTEXT", "ARCHITECTURE", "VERIFICATION_CHEATSHEET"):
            self.write(name+".md", "required")
        self.write("TASK_INDEX.md", "|TASK-1|x|active|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 continue")
        self.write("CONTEXT.md", "<!-- handoff-phase: source -->\nrequired")
        self.write("lib/AGENTS.md", "subrules")
        self.write("lib/read.md", "must read")
        self.write("history.md", "old "*1000)
        data = dict(files=["main.py"], required=["lib/read.md"], optional=["history.md"], risk="L2")
        first = lc.read_plan(self.root, data)
        self.assertEqual(first["mode"], "full")
        self.assertIn("lib/AGENTS.md", first["read"])
        self.assertIn("test.py", first["read"])
        warm = dict(data, same_session=True, since=first["fingerprint"])
        next_read = lc.read_plan(self.root, warm)
        self.assertEqual(next_read["mode"], "targeted")
        self.assertEqual(set(first["read"])-set(next_read["read"]), {"history.md"})
        self.assertEqual(next_read["full_chars"]-next_read["read_chars"], 4000)
        self.assertTrue(next_read["full_gate_required"])
        self.assertEqual(lc.read_plan(self.root, dict(warm, risk="L4"))["mode"], "full")
        for name in ("lib/AGENTS.md", "history.md", "main.py", "test.py", "CONTEXT.md"):
            original = lc.text(self.root, name)
            self.write(name, original+" changed")
            self.assertEqual(lc.read_plan(self.root, warm)["mode"], "full")
            self.write(name, original)
        with self.assertRaises(ValueError):
            lc.read_plan(self.root, dict(warm, optional=["../outside"]))
        self.write("unmapped.py", "other")
        self.assertEqual(lc.read_plan(self.root, dict(warm, files=["unmapped.py"]))["mode"], "full")

    def test_evolution_exchange(self):
        item = dict(id="FIX-1", owner="dev", test="TEST-1", symptom="private symptom",
                    before=self.write("bad", "test_ok FAIL"), after=self.record, cause="drift",
                    prevention="private text", rollback="restore", result="PASS", state="closed",
                    reviewer="qa", review=self.write("review", "reviewed"))
        self.write("IMPROVEMENTS.json", [item])
        request = dict(action="export", fix="FIX-1", pattern="test-verdict", consent=True)
        for bad in (dict(request, consent=1), dict(request, pattern="private text"), dict(request, fix="FIX-2")):
            with self.assertRaises(ValueError):
                lc.exchange(self.root, bad)
        proposal = lc.exchange(self.root, request)
        self.assertEqual(proposal, {"schema":1, "pattern":"test-verdict"})
        target = self.root/"recipient"
        self.write("recipient/VERSION", "1.0.0")
        self.write("recipient/ROADMAP.md", self.route)
        self.write("recipient/main.py", "answer = 42")
        self.write("recipient/test.py", "def test_ok(): pass")
        ledger = self.write("recipient/EXCHANGE.json", {})
        def plan(action, version, test, reviewer="qa", verdict="test_ok PASS", reuse=None):
            context = dict(action=action, version=version, test=test, pattern=proposal["pattern"],
                           previous=ledger["sha256"])
            name = action+".json"
            result = reuse or self.write("recipient/"+name, dict(context, verdict=verdict))
            result["file"] = name if not reuse else reuse["file"]
            record = dict(context, owner="author", reviewer=reviewer,
                          regression=result["sha256"], decision="approved")
            review = self.write("recipient/review", record)
            review["file"] = "review"
            return dict(action=action, proposal=proposal, consent=True, review=review, regression=result)

        data = plan("adopt", "1.0.0", "TEST-1", "Author")
        with self.assertRaisesRegex(ValueError, "self_review"):
            lc.exchange(target, data)
        data = plan("adopt", "1.0.0", "TEST-1")
        for bad in (dict(data, consent=False), dict(data, proposal=dict(proposal, note="secret")),
                    dict(data, action="withdraw")):
            with self.assertRaises(ValueError):
                lc.exchange(target, bad)
        active = lc.exchange(target, data)
        self.assertEqual(active["status"], "DRAFT")
        self.assertEqual(lc.load(target, "EXCHANGE.json"), {})
        ledger = self.write("recipient/EXCHANGE.json", active["ledger"])
        with self.assertRaises(ValueError):
            lc.exchange(target, data)
        self.write("recipient/VERSION", "1.1.0")
        self.write("recipient/ROADMAP.md", self.route.replace("1.0.0", "1.1.0").replace("TEST-1", "TEST-2"))
        with self.assertRaisesRegex(ValueError, "exchange_receipt"):
            lc.exchange(target, plan("migrate", "1.1.0", "TEST-2", reuse=data["regression"]))
        with self.assertRaisesRegex(ValueError, "feedback_regression"):
            lc.exchange(target, plan("migrate", "1.1.0", "TEST-2", verdict="test_ok FAIL"))
        migration = plan("migrate", "1.1.0", "TEST-2")
        migrated = lc.exchange(target, migration)
        ledger = self.write("recipient/EXCHANGE.json", migrated["ledger"])
        with self.assertRaisesRegex(ValueError, "exchange_receipt"):
            lc.exchange(target, plan("withdraw", "1.1.0", "TEST-2", reuse=migration["regression"]))
        revoked = lc.exchange(target, plan("withdraw", "1.1.0", "TEST-2"))
        ledger = self.write("recipient/EXCHANGE.json", revoked["ledger"])
        self.assertEqual(revoked["ledger"]["test-verdict"]["state"], "withdrawn")
        with self.assertRaisesRegex(ValueError, "exchange_transition"):
            lc.exchange(target, plan("adopt", "1.1.0", "TEST-2"))

    def test_metrics(self):
        point = dict(input_tokens=200, output_tokens=100, minutes=5, reads=4,
                     passed=True, model="test", scope="same")
        sample = dict(before=point, after=dict(point, input_tokens=100, minutes=8), task="TASK-1")
        saved = lc.metrics(dict(samples=[sample]))["saved"]
        self.assertEqual((saved["input_tokens"], saved["minutes"]), (100, -3))
        sample["after"]["passed"] = False
        with self.assertRaises(ValueError):
            lc.metrics(dict(samples=[sample]))

    def test_production_roadmap(self):
        import test_governance as fixtures
        g = fixtures.Governance()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.file("ROADMAP.md", self.seed)
        g.commit()
        self.assertIn("empty_release", g.tool("quality_gate", "--prepare", ok=False)["reason"])
        g.file("ROADMAP.md", self.route.replace("main.py", "make.py").replace("test.py#test_ok", "test_sample.py#test_case"))
        g.commit()
        self.assertIn("roadmap_trace_mismatch", g.tool("quality_gate", "--prepare", ok=False)["reason"])

    def test_select_and_import(self):
        plan = dict(version="1.0.0", trace=[dict(test="TEST-2", task="TASK-2",
                    requirement="REQ-2", acceptance="case")])
        self.write("deploy/config/trace.json", plan)
        row, = lc.import_trace(self.root)["drafts"]
        self.write("ROADMAP.md", self.route+row+"\n")
        self.assertFalse(lc.import_trace(self.root)["drafts"])
        self.assertEqual(lc.select_tests(self.root, {"files":["main.py"]})["local"], "targeted")
        self.assertEqual(lc.select_tests(self.root, {"files":["main.py","other"]})["local"], "full")
        self.write("ROADMAP.md", self.route)
        with self.assertRaises(ValueError):
            lc.roadmap(self.root, "1.0.0", [dict(test="TEST-1", task="TASK-1", requirement="REQ-1",
                                                acceptance="different")])

    def test_no_false_success(self):
        self.write("TASK_INDEX.md", "|TASK-1|x|")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-1 continue")
        self.write("AGENTS.md", "rules")
        self.write("CONTEXT.md", "context")
        self.write("test.py", "test_missing")
        with self.assertRaises(ValueError):
            lc.gate(self.root)
        # A compact summary is for navigation only, never a gate result.
        self.assertIn("TASK-1", lc.brief(self.root, None, 512, None)["summary"])
        self.write("test.py", "def test_ok(): pass")
        data = dict(id="FIX-1", owner="dev", test="TEST-1", before=self.write("before", "FAIL"),
                    symptom="error", state="closed", after=self.write("after", "test_ok FAIL\ntest_ok PASS"),
                    cause="wrong", prevention="check", rollback="restore", result="PASS",
                    reviewer="qa", review=self.record)
        self.write("IMPROVEMENTS.json", [data])
        with self.assertRaises(ValueError):
            lc.gate(self.root)

    def test_inheritance(self):
        base = self.git(self.root)
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Lab", "-c", "user.email=t@example.invalid",
                                            *args], cwd=self.root).decode().strip()
        self.write("test.py", "def test_ok(): assert True")
        git("add", "test.py")
        git("commit", "-qm", "test: TASK-1 coverage")
        plan = dict(vcs="git", base=base, version="1.0.0")
        self.assertEqual(p.trace(self.root, plan)["gaps"], ["TEST-1"])
        plan["inherited"] = {"TEST-1":base}
        report = p.trace(self.root, plan)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["matrix"]["TEST-1"]["commits"][0]["inherited"])
        plan["inherited"]["TEST-1"] = git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "inheritance_origin"):
            p.trace(self.root, plan)
        plan["inherited"]["TEST-1"] = base
        self.write("main.py", "value=2")
        git("commit", "-qam", "feat: unrelated")
        with self.assertRaisesRegex(ValueError, "inheritance_drift"):
            p.trace(self.root, plan)

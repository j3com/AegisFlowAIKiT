"""Local learning never authorizes a release or runs project text."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

from kit_sandbox import workspace

KIT = Path(__file__).resolve().parents[1]


# Format-only, combining-only or explicitly blank glyphs are not readable evidence.
INVISIBLE = ("\ufeff\ufeff\n", "\u200b\u200d ", "\ufe0f", "\u034f", "\u2800", "\u115f",
             "\u1160", "\u3164", "\uffa0", "\U000e0100", "\u200d\ufe0f\u2800")


class Evolution(unittest.TestCase):
    def setUp(self):
        self.root = workspace(self)
        self.row = "|1.0.0|REQ-1|TASK-1|verified|contract|src/api/a.py|TEST-1|tests/t.py#test_ok|\n"
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8")+self.row)
        self.write("AGENTS.md", "rules")
        self.write("src/api/a.py", "sample")
        self.write("tests/t.py", "def test_ok(): pass")
        self.args = {"files":["src/api/a.py"], "risk":"L0"}
        self.note = dict(id="FIX-1", owner="dev", test="TEST-1", symptom="private symptom", state="closed",
                         before=self.write("bad.txt", "test_ok FAIL"), cause="gap", prevention="private text",
                         rollback="restore", result="PASS", after=self.write("good.txt", "test_ok PASS"),
                         reviewer="qa", review=self.write("review.txt", "reviewed"))
        self.write("IMPROVEMENTS.json", [self.note])

    def write(self, name, data):
        p = self.root/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((data if isinstance(data, str) else json.dumps(data)).encode())
        return dict(file=name, sha256=hashlib.sha256(p.read_bytes()).hexdigest())

    def plan(self, *, error=None, script=None, **extra):
        self.write("request.json", dict(self.args, **extra))
        cmd = [sys.executable, "-B", str(script or KIT/"templates/lifecycle.py"), "evolve",
               "--input", "request.json"]
        result = subprocess.run(cmd, cwd=self.root, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, int(bool(error)), (result.stdout, result.stderr))
        report = json.loads(result.stdout)
        if error:
            self.assertEqual(report, {"status":"FAIL", "reason":error})
        else:
            self.assertTrue(report["full_gate_required"])
            self.assertNotIn("private", result.stdout.decode())
        return report

    def test_practice_reviewers(self):
        from templates import evolution as ev
        trial = self.example()
        for reviewer in (*INVISIBLE, "\u0345", "dev +qa", "qa+ dev", "Ｄｅｖ", "d\u200bev", "dev\ufe0f", "d\u034fev", "dev\u180b", "dev\U000e0100",
                         "dev\u3164", "qa + dev", "\u0301", "", None, 1):
            self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer=reviewer))])
            with self.assertRaisesRegex(ValueError, "self_review"):
                ev.evolve(self.root, self.args)
        entry = self.write("record.json", dict(trial, owner="项目甲", reviewer="复核乙 + QA-2"))
        self.write("EVOLUTION.json", [entry])
        self.assertEqual(self.plan()["signals"][0]["action"], "consult")
        withdrawal = dict(owner="Café", reviewer="CAFE\u0301", action="withdraw", test="TEST-1", previous=entry["sha256"])
        self.write("EVOLUTION.json", [entry, self.write("withdraw.json", withdrawal)])
        self.plan(error="self_review")

    def test_dependency_basis(self):
        plain = self.plan()["signals"][0]["basis"]
        file = "EVOLUTION_INPUTS.json"
        other, limit = "src/lib/labels.py", "src/lib/limits.py"
        self.write(other, "label = 'bound'")
        self.write(limit, "MAX = 8")
        self.write(file, {"TEST-1":[other, limit]})
        trial = self.example()
        self.assertNotEqual(plain, trial["basis"])
        self.write(file, {"TEST-1":[limit, other]})
        self.assertEqual(self.plan(proposal=trial)["proposal"]["state"], "needs_review")
        self.write(limit, "MAX = 16")
        self.plan(proposal=trial, error="evolution_stale")
        self.write(limit, "MAX = 8")
        self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer="qa"))])
        def check(action):
            result = self.plan()["signals"][0]
            self.assertEqual(result["action"], action)
            if action == "recheck":
                self.assertIn("basis_changed", result["reasons"])
                self.assertNotIn("practice", result)
        check("consult")
        self.write(limit, "MAX = 16")
        check("recheck")
        self.write(limit, "MAX = 8")
        self.write("src/lib/AGENTS.md", "must rerun the boundary cases")
        check("recheck")
        (self.root/"src/lib/AGENTS.md").unlink()
        check("consult")
        self.write(file, {"TEST-1":[limit]})
        check("recheck")
        (self.root/file).unlink()
        check("recheck")
        # No main implementation path was named. A deleted declaration must still be noticed.
        removed = self.plan(files=[file])["signals"][0]
        self.assertEqual((removed["action"], removed["input_count"]), ("recheck", 0))
        self.assertEqual(plain, self.plan()["signals"][0]["basis"])

    def test_dependency_scope(self):
        from templates import evolution as ev
        from unittest.mock import patch
        self.handoff()
        self.write("IMPROVEMENTS.json", [])
        helper, ignored = "actuators/MotorControl.py", "other/unused.py"
        self.write(helper, "raise AssertionError('private material must never run')")
        self.write(ignored, "unrelated")
        old = self.row.replace("src/api/a.py", "panel/style.css")
        new = old.replace("TEST-1", "TEST-2").replace("TASK-1", "TASK-2").replace("panel/", "layout/")
        more = old.replace("TEST-1", "TEST-3").replace("panel/", "other/").replace("TASK-1", "TASK-3")
        self.write("panel/style.css", "button{}")
        self.write("layout/style.css", "body{}")
        self.write("other/style.css", "nav{}")
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8")+old+new+more)
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[helper], "TEST-2":[helper], "TEST-3":[ignored]})
        with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
            result = ev.evolve(self.root, dict(files=[helper]))
            names = [call.args[1] for call in reads.call_args_list]
            self.assertEqual(names.count(helper), 1)
            self.assertNotIn(ignored, names)
            self.assertNotIn("other/style.css", names)
        self.assertEqual({row["test"] for row in result["signals"]}, {"TEST-1", "TEST-2"})
        self.assertTrue(all(row["match"] == "input" and row["input_count"] == 1 for row in result["signals"]))
        self.assertEqual((result["local"], result["unmapped"]), ("full", 1))
        self.assertEqual(self.plan(files=["layout/style.css"])["risk_floor"], "L4")
        self.assertEqual(self.plan(files=[])["risk_floor"], "L4")
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[helper], "TEST-3":[ignored]})
        self.assertEqual(self.plan(files=["layout/style.css"])["local"], "targeted")
        self.assertEqual(self.plan(files=[helper])["signals"][0]["test"], "TEST-1")
        # A Windows checkout may report a changed path with a different spelling.
        hit = self.plan(files=[helper.upper()])
        self.assertIn("TEST-1", {s["test"] for s in hit["signals"]})
        self.assertEqual(hit["local"], "full")
        self.write("EVOLUTION_INPUTS.json", {"TEST-3":[ignored]})
        self.write(ignored, "unrelated" + chr(0))
        self.assertEqual(self.plan(files=["layout/style.css"])["local"], "targeted")
        self.write("EVOLUTION_INPUTS.json", {"TEST-2":["actuators/motorcontrol.py"]})
        self.plan(files=["layout/style.css"], error="evolution_inputs")

    def test_dependency_boundaries(self):
        from templates import evolution as ev
        file, helper = "EVOLUTION_INPUTS.json", "lib/limits.py"
        self.write(helper, "MAX = 8")
        for bad in ([helper, helper], [helper, helper.upper()], ["src/api/a.py"], ["tests/t.py"],
                    ["../secret"], ["lib/*"], ["lib/AGENTS.md"], ["lib/./limits.py"], ["lib"], [1], [],
                    ["absent.py"], [helper.replace("/", "\\")], ["/etc"], [file], "lib/limits.py"):
            self.write(file, {"TEST-1":bad})
            with self.assertRaises(ValueError):
                ev.evolve(self.root, self.args)
        for obj in ([], {"TEST-unknown":[helper]}, '{"TEST-1":["lib/limits.py"],"TEST-1":["lib/limits.py"]}'):
            self.write(file, obj)
            with self.assertRaises(ValueError):
                ev.evolve(self.root, self.args)
        self.write(file, {"TEST-1":["lib/motorcontrol.py"]})
        self.write("lib/MotorControl.py", "sample")
        self.plan(error="evolution_inputs")
        self.write(file, {"TEST-1":[helper]})
        for raw in (b"MAX = 8\x00", b"\xff", b"", "\u2800".encode()):
            (self.root/helper).write_bytes(raw)
            with self.assertRaises(ValueError):
                ev.evolve(self.root, self.args)
        paths = ["lib/"+str(i)+".py" for i in range(17)]
        for name in paths:
            self.write(name, "MAX = 8")
        self.write(file, {"TEST-1":paths[:16]})
        self.assertEqual(self.plan()["signals"][0]["input_count"], 16)
        self.write(file, {"TEST-1":paths})
        self.plan(error="evolution_inputs")

    def test_unmapped_neighbor(self):
        trial = self.example()
        change = "src/api/new.py"
        self.write(change, "MAX = 16")
        self.plan(files=[change], proposal=trial, error="evolution_stale")
        self.write("EVOLUTION.json", [self.write("decision.json", dict(trial, owner="dev", reviewer="qa"))])
        for files in ([change], [change.upper()], [change, "src/api/a.py"], ["tests/helper.py"]):
            result = self.plan(files=files)
            item = result["signals"][0]
            self.assertEqual((item["action"], result["local"]), ("recheck", "full"))
            self.assertIn("unmapped_neighbor", item["reasons"])
            self.assertNotIn("practice", item)
        self.assertEqual(self.plan(files=["other/unused.py", "src/api/a.py"])["signals"][0]["action"], "consult")
        self.assertEqual(self.plan()["signals"][0]["action"], "consult")

        self.write("EVOLUTION.json", [])
        helper = "lib/deep/helper.py"
        self.write(helper, "MAX = 8")
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[helper]})
        trial = self.example()
        self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer="qa"))])
        for path in (helper.upper(), "LIB/deep/helper.py"):
            item = self.plan(files=[path])["signals"][0]
            expected = "consult" if (self.root/path).exists() else "recheck"
            self.assertEqual((item["match"], item["action"]), ("input", expected))
        for path in ("lib/AGENTS.md", "lib/deep/AGENTS.md", "tests/AGENTS.md", "src/AGENTS.md", "AGENTS.md"):
            self.write(path, "updated guidance")
            item = self.plan(files=[path])["signals"][0]
            self.assertEqual(item["action"], "recheck")
            self.assertIn("basis_changed", item["reasons"])
        self.write("EVOLUTION_INPUTS.json", {})
        result = self.plan(files=["EVOLUTION_INPUTS.json"])
        self.assertEqual(result["signals"][0]["action"], "recheck")

    def test_ledger_dependency(self):
        from templates import evolution as ev
        trial = self.example()
        header = (KIT/"templates/roadmap.md").read_text("utf8")
        ledger = "EVOLUTION.json"

        def check(name, role):
            row = self.row
            if role == "implementation":
                row = row.replace("src/api/a.py", name)
            if role == "case":
                row = row.replace("tests/t.py", name)
            self.write("ROADMAP.md", header+row)
            self.write("EVOLUTION_INPUTS.json", {"TEST-1":[name]} if role == "input" else {})
            args = dict(task="TASK-1", files=[name])
            result = ev.evolve(self.root, args)
            self.assertEqual((result["local"], result["attention"]), ("full", 1))
            signal, = result["signals"]
            self.assertEqual((signal["action"], signal["reasons"]), ("resolve", ["ledger_dependency"]))
            self.assertNotIn("basis", signal)
            self.assertNotIn("practice", signal)
            with self.assertRaisesRegex(ValueError, "^evolution_ledger_dependency$"):
                ev.evolve(self.root, dict(args, proposal=trial))

        for role in ("input", "implementation", "case"):
            with self.subTest(role=role, state="before first decision"):
                check(ledger, role)
        self.write(ledger, [])
        alias = "data/decisions.json"
        (self.root/"data").mkdir()
        (self.root/alias).hardlink_to(self.root/ledger)
        for role in ("input", "implementation", "case"):
            for name in (ledger, ledger.lower(), alias):
                with self.subTest(role=role, name=name):
                    check(name, role)
        self.write("ROADMAP.md", header+self.row)
        self.write("EVOLUTION_INPUTS.json", {})
        # Ancestor instructions are implicit inputs to the same basis.
        guide = self.root/"src/AGENTS.md"
        guide.hardlink_to(self.root/ledger)
        self.assertEqual(self.plan()["signals"][0]["reasons"], ["ledger_dependency"])
        self.plan(proposal=trial, error="evolution_ledger_dependency")
        guide.unlink()
        # Spelling alone in a subdirectory does not identify the real ledger.
        other = "data/EVOLUTION.json"
        self.write(other, [])
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[other]})
        valid = self.example()
        self.assertEqual(self.plan(proposal=valid)["proposal"]["state"], "needs_review")
        self.write(other, ["changed"])
        self.plan(proposal=valid, error="evolution_stale")

    def test_ledger_withdrawal(self):
        from unittest.mock import patch
        from templates import evolution as ev
        self.source_fixture()
        first = self.adoption()
        self.write("EVOLUTION.json", [first])
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":["EVOLUTION.json"]})
        # The unselected project still verifies its evidence, not its implementation.
        with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
            result = ev.evolve(self.root, self.args)
            names = [c.args[1] for c in reads.call_args_list]
            self.assertIn(first["file"], names)
            self.assertFalse({"src/api/a.py", "tests/t.py", self.helper} & set(names))
            self.assertEqual([s["test"] for s in result["signals"]], ["TEST-2"])
        self.args = dict(task="TASK-1", files=["EVOLUTION_INPUTS.json"])
        withdraw = dict(action="withdraw", test="TEST-1", previous=first["sha256"])
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[self.helper]})
        self.write(self.helper, "broken"+chr(0))
        self.plan(error="non_text")
        review = self.plan(proposal=withdraw)
        self.assertEqual(review["proposal"]["state"], "needs_review")
        self.assertEqual(review["signals"][0]["reasons"], ["withdrawal_pending"])
        self.assertNotIn("basis", review["signals"][0])
        self.assertNotIn("practice", review["signals"][0])
        self.write(self.helper, "LIMIT=4")
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":["EVOLUTION.json"]})
        report = self.plan(proposal=withdraw, observations={"agent-evals":"b"*64})
        self.assertEqual(report["proposal"]["state"], "needs_review")
        signal = report["signals"][0]
        self.assertEqual((signal["action"], signal["previous"]), ("resolve", first["sha256"]))
        self.assertEqual(set(signal["reasons"]), {"source_changed", "ledger_dependency"})
        self.assertFalse({"basis", "practice"} & signal.keys())
        self.plan(proposal=dict(withdraw, previous=None), error="evolution_chain")
        self.write("EVOLUTION.json", [first, self.write("bad.json", dict(withdraw, owner="dev", reviewer="DEV"))])
        self.plan(error="self_review")
        second = self.write("withdraw.json", dict(withdraw, owner="dev", reviewer="qa"))
        self.write("EVOLUTION.json", [first, second])
        self.plan(proposal=withdraw, error="evolution_chain")
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[self.helper]})
        item = self.plan()["signals"][0]
        self.assertEqual((item["action"], item["previous"]), ("withdrawn", second["sha256"]))
        third = self.adoption(previous=second["sha256"], name="new")
        proposal = json.loads((self.root/third["file"]).read_bytes())
        del proposal["owner"], proposal["reviewer"]
        self.assertEqual(self.plan(proposal=proposal)["proposal"]["state"], "needs_review")
        self.write("EVOLUTION.json", [first, second, third])
        self.assertEqual(self.plan()["signals"][0]["action"], "consult")
        self.plan(proposal=proposal, error="evolution_chain")
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":["EVOLUTION.json"]})
        self.write("first-eval.json", "changed")
        self.plan(proposal=dict(withdraw, previous=third["sha256"]), error="evidence_drift")

    def test_ledger_evidence_aliases(self):
        from templates import evolution as ev
        ledger = self.root/"EVOLUTION.json"
        ref = self.write(ledger, [])
        trial = self.example()
        profile = self.root/"docs/engineering/PROFILE.md"
        profile.parent.mkdir(parents=True)
        profile.hardlink_to(ledger)
        with self.subTest(role="profile"):
            signal = self.plan()["signals"][0]
            self.assertEqual(signal["reasons"], ["ledger_dependency"])
            self.assertNotIn("basis", signal)
            self.plan(proposal=trial, error="evolution_ledger_dependency")
        profile.unlink()
        (self.root/"alias.md").hardlink_to(ledger)
        practice = dict(ref, file="alias.md")
        evaluation = self.write("alias-eval.json", dict(self.evaluation, practice=ref["sha256"]))
        with self.subTest(role="practice"):
            self.plan(proposal=dict(trial, practice=practice, evaluation=evaluation),
                      error="evolution_ledger_dependency")
        for field in ("before", "review"):
            with self.subTest(role=field):
                self.write("IMPROVEMENTS.json", [dict(self.note, **{field:practice})])
                item = ev.evolve(self.root, self.args)["signals"][0]
                self.assertEqual(item["reasons"], ["ledger_dependency"])
                self.assertNotIn("basis", item)
        self.write("IMPROVEMENTS.json", [dict(self.note, state="open")])
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":["EVOLUTION.json"]})
        with self.subTest(role="unresolved"):
            item = self.plan()["signals"][0]
            self.assertEqual((item["action"], item["fix"]), ("resolve", "FIX-1"))
            self.assertEqual(item["reasons"], ["ledger_dependency"])
        self.write("EVOLUTION_INPUTS.json", {})
        (self.root/"IMPROVEMENTS.json").unlink()
        (self.root/"IMPROVEMENTS.json").hardlink_to(ledger)
        with self.subTest(role="feedback"):
            self.assertEqual(self.plan()["signals"][0]["reasons"], ["ledger_dependency"])
        self.assertEqual(ledger.read_bytes(), b"[]")

    def test_shared_withdrawal(self):
        from templates import evolution as ev
        from unittest.mock import patch
        self.source_fixture()
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[self.helper], "TEST-2":[self.helper]})
        first = self.adoption()
        self.write("EVOLUTION.json", [first])
        withdrawal = dict(action="withdraw", test="TEST-1", previous=first["sha256"])
        self.args = dict(files=[self.helper])
        (self.root/self.helper).unlink()
        self.plan(error="evolution_inputs")
        with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
            result = ev.evolve(self.root, dict(self.args, proposal=withdrawal))
            self.assertFalse({"src/api/a.py", "tests/t.py", self.style, "web/check.py"} &
                             {c.args[1] for c in reads.call_args_list})
        self.assertEqual(result["proposal"]["state"], "needs_review")
        self.assertEqual((result["local"], result["attention"]), ("full", 2))
        first_item, other = result["signals"]
        self.assertEqual((first_item["action"], first_item["reasons"]), ("resolve", ["withdrawal_pending"]))
        self.assertEqual((other["action"], other["reasons"]), ("recheck", ["review_separately"]))
        self.assertTrue(all(not {"basis", "practice"} & s.keys() for s in result["signals"]))
        self.plan(proposal=dict(withdrawal, previous=None), error="evolution_chain")
        self.plan(error="evolution_inputs")
        self.write(self.helper, "LIMIT=4")
        self.assertEqual(self.plan()["signals"][0]["action"], "consult")
        # No append may invalidate a previously checked observation.
        self.write("IMPROVEMENTS.json", [dict(self.note, before=dict(
            file="EVOLUTION.json", sha256=hashlib.sha256((self.root/"EVOLUTION.json").read_bytes()).hexdigest()))])
        self.plan(proposal=withdrawal, error="evolution_ledger_dependency")

    def test_root_neighbors(self):
        from templates import evolution as ev
        header = (KIT/"templates/roadmap.md").read_text("utf8")
        self.write("FRONTIER.json", {"agent-evals":"a"*64})
        self.write("a.py", "sample")
        self.write("t.py", "def test_ok(): pass")

        def git(*args):
            return subprocess.check_output(["git", "-c", "core.autocrlf=false", *args],
                                           cwd=self.root, timeout=30).decode().splitlines()

        git("init", "-q")
        for layout in ("nested", "root", "case"):
            row = self.row
            if layout == "root":
                row = row.replace("src/api/a.py", "a.py")
            if layout == "case":
                row = row.replace("tests/t.py", "t.py")
            self.args = dict(task="TASK-1", files=[row.split("|")[6]])
            self.write("ROADMAP.md", header+row)
            for bound in (False, True):
                with self.subTest(layout=layout, bound=bound):
                    self.write("EVOLUTION.json", [])
                    self.write("EVOLUTION_INPUTS.json", {"TEST-1":["FRONTIER.json"]} if bound else {})
                    self.example()
                    self.write("EVOLUTION.json", [self.adoption()])
                    git("add", ".")
                    self.write("FRONTIER.json", {"agent-evals":"b"*64})
                    changes = git("diff", "--name-only")
                    self.assertEqual(changes, ["FRONTIER.json"])
                    item = ev.evolve(self.root, dict(task="TASK-1", files=changes))["signals"][0]
                    self.assertEqual(item["action"], "recheck")
                    expected = {"source_changed"}
                    if bound:
                        expected.add("basis_changed")
                    elif layout != "nested":
                        expected.add("unmapped_neighbor")
                    self.assertEqual(set(item["reasons"]), expected)
                    self.write("FRONTIER.json", {"agent-evals":"a"*64})
                    self.write("threshold.py", "LIMIT=4")
                    changes = git("ls-files", "--others", "--exclude-standard")
                    self.assertEqual(changes, ["threshold.py"])
                    result = ev.evolve(self.root, dict(task="TASK-1", files=changes))
                    self.assertEqual(result["local"], "full")
                    signal = result["signals"][0]
                    if bound or layout != "nested":
                        self.assertEqual(signal["reasons"], ["unmapped_neighbor"])
                        self.assertNotIn("practice", signal)
                    else:
                        self.assertEqual(signal["action"], "consult")
                    (self.root/"threshold.py").unlink()

    def test_proposal_risk(self):
        from templates import evolution as ev
        self.source_fixture()
        header = (self.root/"ROADMAP.md").read_text("utf8")
        for impl, case, level in (("src/MotorControl.py", "tests/t.py", "L4"),
                                  ("src/api/a.py", "tests/t.py", "L3"),
                                  ("ui/panel.css", "actuators/check.py", "L4"),
                                  ("ui/panel.css", "tests/t.py", "L2")):
            with self.subTest(impl=impl, case=case):
                self.write(impl, "sample")
                self.write(case, "def test_ok(): pass")
                self.write("ROADMAP.md", header.replace("src/api/a.py", impl).replace("tests/t.py", case))
                self.args = dict(files=[impl])
                trial = self.example()
                self.args = dict(files=[self.style])
                ordinary = ev.evolve(self.root, self.args)
                self.assertEqual((ordinary["risk_floor"], ordinary["local"]), ("L1", "targeted"))
                review = ev.evolve(self.root, dict(self.args, proposal=trial))
                self.assertEqual((review["risk_floor"], review["local"]), (level, "full"))
                self.assertEqual((review["task"], review["active_task"]), ("TASK-2", "TASK-2"))
                self.assertEqual((review["next_step"], review["proposal"]["review_task"]),
                                 ("confirm_task", "TASK-1"))
                self.assertEqual(review["proposal"]["state"], "needs_review")
                self.assertTrue(review["full_gate_required"])
                record = self.write("first.json", dict(trial, owner="dev", reviewer="qa"))
                self.write("EVOLUTION.json", [record])
                withdraw = dict(action="withdraw", previous=record["sha256"], test="TEST-1")
                removal = ev.evolve(self.root, dict(self.args, proposal=withdraw))
                self.assertEqual((removal["risk_floor"], removal["local"]), (level, "full"))
                self.assertEqual(removal["next_step"], "confirm_task")
                self.write("EVOLUTION.json", [])
        self.handoff("blocked")
        self.assertEqual(self.plan(proposal=trial)["next_step"], "wait_for_resume")

    def test_reported_spelling(self):
        from templates import evolution as ev
        self.source_fixture()
        motor = "src/MotorControl.py"
        self.write(motor, "sample")
        self.write("ROADMAP.md", (self.root/"ROADMAP.md").read_text("utf8").replace("src/api/a.py", motor))
        self.args = dict(files=[motor])
        self.example()
        self.write("EVOLUTION.json", [self.adoption()])
        self.write(motor, "revised")
        for name in (motor, "tests/t.py"):
            exact = ev.evolve(self.root, dict(files=[name]))
            self.assertEqual((exact["risk_floor"], exact["signals"][0]["action"]), ("L4", "recheck"))
            spelling = name.upper()
            if (self.root/spelling).exists():
                self.assertTrue((self.root/spelling).samefile(self.root/name))
                report = ev.evolve(self.root, dict(files=[spelling]))
                self.assertEqual(report["signals"][0], exact["signals"][0])
                self.assertEqual((report["risk_floor"], report["attention"]), ("L4", 1))
            else:
                # A case-sensitive host can have two independent files.
                self.write(spelling, "unrelated")
                report = ev.evolve(self.root, dict(files=[spelling]))
                self.assertFalse(any(i["match"] == "file" for i in report["signals"]))
                self.assertEqual(report["signals"][0]["reasons"][0], "unmapped_neighbor")
                (self.root/spelling).unlink()
            # Preserve the raw path for select. Aliases cannot shrink the full check.
            self.assertEqual((report["unmapped"], report["local"]), (1, "full"))
        adjacent = ev.evolve(self.root, dict(files=["src/new.py"]))
        self.assertEqual((adjacent["risk_floor"], adjacent["local"]), ("L4", "full"))
        self.assertIn("unmapped_neighbor", adjacent["signals"][0]["reasons"])
        self.assertTrue(adjacent["full_gate_required"])

        # A stale spelling in the route itself must not hide an existing path.
        if (self.root/motor.upper()).exists():
            roadmap = (self.root/"ROADMAP.md").read_text("utf8")
            self.write("ROADMAP.md", roadmap.replace(motor, motor.upper()).replace("tests/t.py", "TESTS/T.PY"))
            for name in (motor, "tests/t.py"):
                report = ev.evolve(self.root, dict(files=[name]))
                item = report["signals"][0]
                self.assertEqual((item["match"], item["action"]), ("file", "recheck"))
                self.assertEqual(report["risk_floor"], "L4")
                self.assertIn("basis_changed", item["reasons"])

            # With no drift, a spelling mismatch must not turn a primary
            # file into its own neighbor, even though select still needs full.
            self.write("EVOLUTION.json", [])
            self.args = dict(files=[motor.upper()])
            trial = self.example()
            for files in ([motor], ["tests/t.py"], [motor, motor.upper()]):
                result = ev.evolve(self.root, dict(files=files, proposal=trial))
                self.assertEqual((result["local"], result["unmapped"]), ("full", 1))
                self.assertEqual(result["proposal"]["state"], "needs_review")
            self.write("EVOLUTION.json", [self.adoption()])
            for files in ([motor], ["tests/t.py"]):
                result = ev.evolve(self.root, dict(files=files))
                self.assertEqual((result["signals"][0]["action"], result["unmapped"]), ("consult", 1))
                self.assertEqual(result["local"], "full")
            mixed = ev.evolve(self.root, dict(files=[motor, "src/new.py"]))
            self.assertIn("unmapped_neighbor", mixed["signals"][0]["reasons"])

    def test_neighbor_risk(self):
        from templates import evolution as ev
        from unittest.mock import patch
        self.source_fixture()
        motor = "src/MotorControl.py"
        self.write(motor, "sample")
        self.write("ROADMAP.md", (self.root/"ROADMAP.md").read_text("utf8").replace("src/api/a.py", motor))
        # The risk of the affected implementation does not depend on whether
        # this project has collected feedback or adopted its first practice.
        for history in ([], [self.note]):
            self.write("IMPROVEMENTS.json", history)
            for name in ("src/new.py", "tests/new.py", "limits/new.py"):
                with self.subTest(path=name, history=len(history)):
                    with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
                        result = ev.evolve(self.root, dict(files=[name]))
                    self.assertEqual((result["risk_floor"], result["local"]), ("L4", "full"))
                    self.assertEqual((result["unmapped"], result["full_gate_required"]), (1, True))
                    if not history:
                        self.assertFalse({"tests/t.py", motor, self.helper} &
                                         {call.args[1] for call in reads.call_args_list})
                        self.assertNotIn("TEST-1", [signal["test"] for signal in result["signals"]])
            ordinary = ev.evolve(self.root, dict(files=[self.style]))
            self.assertEqual((ordinary["risk_floor"], ordinary["local"]), ("L1", "targeted"))
            unrelated = ev.evolve(self.root, dict(files=["elsewhere/unknown.py"]))
            self.assertEqual((unrelated["risk_floor"], unrelated["local"]), ("L2", "full"))

        # AGENTS.md is an inherited input, not an ordinary unmapped neighbor.
        self.write("EVOLUTION_INPUTS.json", {})
        for guide in ("AGENTS.md", "src/AGENTS.md", "tests/AGENTS.md"):
            self.write(guide, "local rule")
            for history in ([], [self.note]):
                with self.subTest(guide=guide, history=len(history)):
                    self.write("IMPROVEMENTS.json", history)
                    with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
                        result = ev.evolve(self.root, dict(files=[guide]))
                    self.assertEqual((result["risk_floor"], result["local"]), ("L4", "full"))
                    if not history:
                        self.assertFalse({"tests/t.py", motor} & {call.args[1] for call in reads.call_args_list})
        for guide in ("src/AGENTS.md", "tests/AGENTS.md"):
            (self.root/guide).unlink()
            self.assertEqual(ev.evolve(self.root, dict(files=[guide]))["risk_floor"], "L4")
        self.assertEqual(ev.evolve(self.root, dict(files=["src/other/AGENTS.md"]))["risk_floor"], "L1")
        self.args = dict(files=[motor])
        trial = self.example()
        active = ev.evolve(self.root, dict(files=["AGENTS.md"], proposal=trial))
        self.assertEqual((active["proposal"]["state"], active["risk_floor"]), ("needs_review", "L4"))

    def test_unindexed_review(self):
        from templates import evolution as ev
        from unittest.mock import patch
        self.source_fixture()
        first = self.adoption()
        self.write("EVOLUTION.json", [first])
        original = (self.root/"ROADMAP.md").read_text("utf8")
        self.write("ROADMAP.md", original.replace("TASK-1", "TASK-9"))
        request = dict(self.args, observations={"agent-evals":"c"*64}, source_review=True)
        with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
            result = ev.evolve(self.root, request)
            self.assertFalse({"src/api/a.py", "tests/t.py", self.helper} &
                             {c.args[1] for c in reads.call_args_list})
        item = result["signals"][0]
        self.assertEqual((item["action"], result["local"]), ("resolve", "full"))
        self.assertEqual(set(item["reasons"]), {"source_changed", "unindexed_task"})
        self.assertFalse({"review_task", "basis", "practice"} & item.keys())
        self.assertEqual(result["source_review"]["agent-evals"]["due"], 1)
        self.assertEqual(self.plan(files=["src/api/a.py"])["signals"][0]["reasons"], ["unindexed_task"])
        withdrawal = dict(action="withdraw", test="TEST-1", previous=first["sha256"])
        self.assertEqual(self.plan(proposal=withdrawal)["proposal"]["state"], "needs_review")
        self.write("EVOLUTION.json", [])
        self.plan(proposal=self.trial, error="evolution_task_unindexed")
        self.write("EVOLUTION.json", [first])
        self.write("ROADMAP.md", original)
        self.assertEqual(ev.evolve(self.root, request)["signals"][0]["review_task"], "TASK-1")
        self.assertEqual(self.plan(files=["src/api/a.py"])["signals"][0]["action"], "consult")

        # Older handoff helpers must not silently skip task identity checks.
        handoff = ev.context.inspect(self.root, reading=True)
        handoff.pop("task_ids", None)
        with patch.object(ev.context, "inspect", return_value=handoff):
            with self.assertRaisesRegex(ValueError, "handoff_upgrade_required"):
                ev.evolve(self.root, request)
        self.write("TASK_INDEX.md", (self.root/"TASK_INDEX.md").read_text("utf8")+
                   "|TASK-9.1|closed|different task|\n" +
                   "\n~~~\n|TASK-9|closed|example only|\n~~~\n")
        self.write("ROADMAP.md", original.replace("TASK-1", "TASK-9"))
        self.assertIn("unindexed_task", ev.evolve(self.root, request)["signals"][0]["reasons"])

    def test_project_profile(self):
        self.assertEqual(self.plan()["profile"]["stack"], "unknown")
        self.write("deploy/config/governance.json", dict(format=52, stack="general", mode="standard", minimum_risk="L0"))
        self.assertEqual(self.plan()["risk_floor"], "L3")
        self.assertEqual(self.plan(files=["src/MotorControl.py"])["risk_floor"], "L4")
        self.write("deploy/config/quality.json", dict(mode="strict", minimum_risk="L1", risk_paths={"L4":["src/**"]}))
        self.assertEqual(self.plan()["risk_floor"], "L4")
        self.write("deploy/config/governance.json", dict(format=52, stack="android", mode="standard", minimum_risk="L3"))
        self.write("deploy/config/quality.json", dict(mode="strict", minimum_risk="L1"))
        self.write("docs/engineering/PROFILE.md", "### 设备职责\n\n- android-robot · lab")
        report = self.plan()
        self.assertEqual(report["profile"]["stack"], "android")
        self.assertEqual(report["profile"]["mode"], "strict")
        self.assertEqual(report["risk_floor"], "L3")
        self.assertIn("android", report["sources"])
        self.assertIn("ros2", report["sources"])
        self.assertEqual(self.plan(risk="L4")["risk_floor"], "L4")
        self.plan(risk="low", error="evolution_risk")
        self.plan(files=["../other"], error="unsafe_path")
        self.write("deploy/config/governance.json", '{"stack":"android","stack":"robot"}')
        self.plan(error="duplicate_field")

    def test_scope_and_recurrence(self):
        nearby = self.plan(files=["src/api/b.py"])
        self.assertEqual(nearby["signals"][0]["match"], "directory")
        self.assertEqual(nearby["local"], "full")
        self.assertFalse(self.plan(files=["src/api2/b.py"])["signals"])
        self.assertEqual(self.plan()["signals"][0]["fix"], "FIX-1")
        repeat = dict(self.note, id="FIX-2", state="open", recurrence_of="FIX-1", run_id="new")
        self.write("IMPROVEMENTS.json", [self.note, repeat])
        report = self.plan()
        self.assertEqual(report["signals"][0]["action"], "resolve")
        self.assertEqual(report["signals"][0]["fix"], "FIX-2")
        self.assertNotIn("FIX-1", json.dumps(report))
        self.assertEqual(report["local"], "full")
        self.write("bad.txt", "different")
        self.plan(error="evidence_drift")

    def example(self):
        basis = self.plan()["signals"][0]["basis"]
        practice = self.write("practice.md", "private draft; never execute this")
        cases = [dict(id="allow", expect="allow", before="allow", after="allow"),
                 dict(id="block", expect="block", before="allow", after="block")]
        self.evaluation = dict(test="TEST-1", marker="test_ok", basis=basis, practice=practice["sha256"],
                               cases=cases, verdict="test_ok PASS")
        self.today = dt.datetime.now(dt.timezone.utc).date()
        self.source = dict(id="agent-evals", checked=self.today.isoformat(), sha256="a"*64)
        self.write("FRONTIER.json", {"agent-evals":self.source["sha256"]})
        self.evaluation.update(previous=None, source=self.source)
        self.trial = dict(test="TEST-1", action="adopt", previous=None, basis=basis, practice=practice,
                          source=self.source, evaluation=self.write("eval.json", self.evaluation))
        return self.trial

    def test_trial_and_review(self):
        trial = self.example()
        self.assertEqual(self.plan(proposal=trial)["proposal"]["state"], "needs_review")
        for bad in ([self.evaluation["cases"][1]], self.evaluation["cases"]*2,
                    [dict(self.evaluation["cases"][0], after="block"), self.evaluation["cases"][1]]):
            trial["evaluation"] = self.write("eval.json", dict(self.evaluation, cases=bad))
            self.plan(proposal=trial, error="evolution_pairs")
        trial["evaluation"] = self.write("eval.json", self.evaluation)
        self.source["id"] = "https://example.invalid"
        self.plan(proposal=trial, error="evolution_source")
        self.source["id"] = "agent-evals"
        self.source["checked"] = "private_invalid_date"
        self.plan(proposal=trial, error="evolution_date")
        self.source["checked"] = (self.today+dt.timedelta(days=1)).isoformat()
        self.plan(proposal=trial, error="evolution_date")
        self.source["checked"] = (self.today-dt.timedelta(days=91)).isoformat()
        self.plan(proposal=trial, error="evolution_regression")
        trial["evaluation"] = self.write("eval.json", self.evaluation)
        self.plan(proposal=trial, error="evolution_stale")
        self.source["checked"] = self.today.isoformat()
        trial["evaluation"] = self.write("eval.json", self.evaluation)
        self.plan(proposal=dict(trial, source=dict(self.source, sha256="b"*64)), error="evolution_regression")
        self.write("EVOLUTION.json", [self.write("self.json", dict(trial, owner="Dev", reviewer="dev"))])
        self.plan(error="self_review")

    def test_reuse_and_withdraw(self):
        trial = self.example()
        record = self.write("approved.json", dict(trial, owner="dev", reviewer="qa"))
        self.write("EVOLUTION.json", [record])
        report = self.plan()
        signal = report["signals"][0]
        self.assertEqual((signal["action"], signal["practice"]), ("consult", "practice.md"))
        self.assertEqual(self.plan(observations={"agent-evals":"b"*64})["signals"][0]["action"], "recheck")
        self.write("FRONTIER.json", {"agent-evals":"c"*64})
        self.assertEqual(self.plan()["signals"][0]["action"], "recheck")
        self.assertEqual(self.plan(observations={"agent-evals":"a"*64})["signals"][0]["action"], "recheck")
        self.write("FRONTIER.json", {})
        self.assertEqual(self.plan()["signals"][0]["action"], "recheck")
        self.write("FRONTIER.json", {"agent-evals":"a"*64})
        self.write("IMPROVEMENTS.json", [dict(self.note, cause="revised")])
        self.assertEqual(self.plan()["signals"][0]["action"], "recheck")
        self.write("IMPROVEMENTS.json", [self.note])
        self.write("src/api/AGENTS.md", "module change")
        self.assertEqual(self.plan()["signals"][0]["action"], "recheck")
        self.write("EVOLUTION.json", [record, record])
        self.plan(error="evolution_chain")
        # Separate project without a closed FIX pinning the old marker.
        self.write("IMPROVEMENTS.json", [])
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8")+self.row.replace("test_ok", "test_new"))
        self.write("tests/t.py", "def test_new(): pass")
        self.write("EVOLUTION.json", [record])
        self.assertEqual(self.plan()["signals"][0]["action"], "recheck")
        withdrawal = dict(owner="dev", reviewer="qa", action="withdraw", test="TEST-1", previous=record["sha256"])
        self.write("EVOLUTION.json", [record, self.write("withdraw.json", withdrawal)])
        self.assertEqual(self.plan()["signals"][0]["action"], "withdrawn")
        self.plan(proposal=dict(trial, previous=self.plan()["signals"][0]["previous"]),
                  error="evolution_regression")
        self.write("practice.md", "tampered")
        self.plan(error="evidence_drift")

    def test_local_practice(self):
        proposal = self.example()
        self.source.update(id="project", sha256=proposal["basis"])
        self.write("FRONTIER.json", {})
        proposal["evaluation"] = self.write("eval.json", self.evaluation)
        self.assertEqual(self.plan(proposal=proposal)["proposal"]["corrected"], 1)
        self.write("EVOLUTION.json", [self.write("record.json", dict(proposal, owner="dev", reviewer="qa"))])
        report = self.plan()
        self.assertEqual(report["signals"][0]["action"], "consult")
        self.write("IMPROVEMENTS.json", [self.note, dict(self.note, id="FIX-2", state="review",
                                                        recurrence_of="FIX-1", run_id="retry")])
        resumed = self.plan()
        self.assertEqual(resumed["signals"][0]["action"], "resolve")
        self.assertNotIn("practice.md", json.dumps(resumed))
        self.assertEqual(resumed["attention"], 1)
        self.write("IMPROVEMENTS.json", [self.note, dict(self.note, id="FIX-2",
                                                        recurrence_of="FIX-1", run_id="retry")])
        self.assertEqual(self.plan()["signals"][0]["action"], "recheck")

    def test_generated_loop(self):
        target = self.root/"app"
        subprocess.check_output([sys.executable, "-B", str(KIT/"init_ai_kit.py"), "--stack", "android",
                                 "--role", "android-robot", "--all", "--skill-policy", "local",
                                 "--project-root", str(target), "--json"], cwd=self.root)
        def snapshot():
            return {p.relative_to(target):p.read_bytes() for p in target.rglob("*") if p.is_file()}
        before = snapshot()
        result = subprocess.check_output([sys.executable, "-B", "scripts/lifecycle.py", "evolve"],
                                         cwd=target, timeout=60)
        report = json.loads(result)
        self.assertEqual(report["profile"]["stack"], "android")
        self.assertIn("ros2", report["sources"])
        self.assertEqual(report["task"], "TASK-1")
        self.assertIn("evolve", (target/"AGENTS.md").read_text("utf8"))
        self.assertTrue((target/"scripts/frontier.py").is_file())
        self.assertEqual(before, snapshot())

    def handoff(self, status="active"):
        self.write("CONTEXT.md", "<!-- handoff-phase: source -->\n")
        self.write("TASK_CONTEXT.md", "- [ ] TASK-2 resume")
        self.write("TASK_INDEX.md", "|任务|状态|说明|\n|---|---|---|\n"
                   "|TASK-1|closed|past|\n|TASK-2|"+status+"|resume_when: reviewed|\n")
        self.write("deploy/config/governance.json", dict(format=52, stack="web", mode="standard", minimum_risk="L0"))

    def test_scoped_handoff(self):
        self.handoff()
        self.write("TASK_CONTEXT.md", "- [ ] TASK-2 resume\n- [ ] TASK-3 conflicting")
        self.plan(task="TASK-2", error="focus_count")
        self.handoff("closed")
        self.plan(task="TASK-99", error="closed_task")
        self.handoff("blocked")
        paused = self.plan(task="TASK-2")
        self.assertEqual((paused["next_step"], paused["local"]), ("wait_for_resume", "full"))
        self.handoff()
        past = self.plan(task="TASK-1")
        self.assertEqual((past["active_task"], past["next_step"], past["local"]),
                         ("TASK-2", "confirm_task", "full"))
        self.plan(task="TASK-99", error="unknown_or_duplicate_task")

    def test_shared_implementation(self):
        self.handoff()
        self.write("docs/engineering/PROFILE.md", "Example\n~~~\n- robot-edge · demo\n~~~\n")
        impl = "actuators/MotorControl.py"
        self.write(impl, "sample")
        old = self.row.replace("src/api/a.py", impl)
        new = old.replace("TEST-1", "TEST-2").replace("TASK-1", "TASK-2")
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8")+old+new)
        report = self.plan(files=[])
        self.assertEqual(report["risk_floor"], "L4")
        self.assertNotIn("ros2", report["sources"])
        self.assertEqual(report["profile"]["roles"], [])
        self.assertEqual(report["local"], "full")
        self.assertEqual({s["test"]:s["action"] for s in report["signals"]},
                         {"TEST-1":"regress", "TEST-2":"evaluate"})

        # A shared test file can reach a different, higher-risk implementation.
        local = new.replace(impl, "src/view.css")
        self.write("src/view.css", "button{}")
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8")+old+local)
        report = self.plan(files=["tests/t.py"])
        self.assertEqual((report["risk_floor"], report["local"]), ("L4", "full"))
        self.assertEqual(self.plan(files=["src/view.css"])["local"], "targeted")
        self.write("CONTEXT.md", "Legacy project")
        self.assertEqual(self.plan(files=["src/view.css"])["local"], "full")

    def test_scoped_reading(self):
        from templates import evolution as ev
        from unittest.mock import patch
        rows = [self.row.replace("TEST-1", "TEST-"+str(i)) for i in range(1, 34)]
        rows.append(self.row.replace("src/api/a.py", "other/unused.py").replace("TEST-1", "TEST-34"))
        self.write("other/unused.py", "unrelated")
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8")+"".join(rows))
        with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
            first = ev.evolve(self.root, dict(self.args, limit=30))
            paths = [v.args[1] for v in reads.call_args_list]
            self.assertNotIn("other/unused.py", paths)
            # One select pass and one basis pass for 33 references to the same pair.
            for path in ("src/api/a.py", "tests/t.py"):
                self.assertLessEqual(paths.count(path), 2)
        self.assertEqual(first["next_offset"], 30)
        tail = self.plan(offset=30, limit=30)
        self.assertIsNone(tail["next_offset"])
        self.assertEqual(len({s["test"] for s in first["signals"]+tail["signals"]}), 33)
        self.plan(offset=-1, error="evolution_offset")
        self.plan(offset=35, error="evolution_offset")
        self.assertEqual(self.plan(files=["new/Button.css"])["next_step"], "map_tests")
        self.write("other/unused.py", "")
        self.plan(files=["other/unused.py"], error="missing_or_large_file")
        with self.assertRaises(ValueError):
            ev.lc.gate(self.root)

    def test_effective_quality(self):
        self.handoff()
        self.args["files"] = ["src/view.css"]
        self.write("src/view.css", "button{}")
        self.write("ROADMAP.md", (self.root/"ROADMAP.md").read_text("utf8").replace("src/api/a.py", "src/view.css"))
        example, custom = "deploy/config/quality.example.json", "deploy/config/quality.json"
        low = dict(mode="standard", minimum_risk="L0")
        self.write(example, low)
        trial = self.example()
        self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer="qa"))])
        report = self.plan()
        self.assertEqual((report["risk_floor"], report["local"]), ("L1", "targeted"))
        self.assertEqual(report["signals"][0]["action"], "consult")
        for high in (dict(mode="strict", minimum_risk="L4"), dict(low, risk_paths={"L4":["src/**"]})):
            self.write(example, high)
            report = self.plan()
            self.assertEqual((report["risk_floor"], report["local"]), ("L4", "full"))
            self.assertEqual(report["profile"]["mode"], high["mode"])
            self.assertEqual(report["signals"][0]["action"], "recheck")
            self.assertNotEqual(report["signals"][0]["basis"], trial["basis"])
            self.assertEqual(report["policy_source"], "quality.example.json")
        self.write(custom, low)
        effective = self.plan()
        self.assertEqual((effective["policy_source"], effective["risk_floor"]), ("quality.json", "L1"))
        self.write(example, '{"mode":"standard","mode":"strict","minimum_risk":"L4"}')
        self.assertEqual(self.plan(), effective)  # Inactive example must not be read.
        self.write(custom, {"mode":"standard"})
        self.plan(error="evolution_profile")
        for broken, reason in [
            (dict(commands=[]), "commands 需要对象"),
            (dict(commands={"test":["python", "scripts/verify.py", "--list"]}), "evolution_policy"),
            (dict(visual_paths=None), "visual_paths 需要路径模式数组"),
            (dict(required_tests=[False]), "evolution_policy"),
        ]:
            with self.subTest(field=next(iter(broken))):
                self.write(custom, dict(low, **broken))
                self.plan(error=reason)
        self.write(custom, dict(low, mode="light"))
        downgraded = self.plan()
        self.assertEqual((downgraded["local"], downgraded["next_step"]), ("full", "review_policy"))
        self.assertIn("policy_conflict", downgraded["signals"][0]["reasons"])
        (self.root/custom).unlink()
        self.plan(error="duplicate_field")
        # kit_core.config treats only a file as an explicit override.
        (self.root/custom).mkdir()
        self.write(example, dict(mode="strict", minimum_risk="L4"))
        report = self.plan()
        self.assertEqual((report["policy_source"], report["risk_floor"]), ("quality.example.json", "L4"))
        self.assertEqual(report["signals"][0]["action"], "recheck")
        (self.root/custom).rmdir()
        (self.root/example).unlink()
        decl = dict(format=52, stack="web", mode="standard", minimum_risk="L0", verify_sha256="b"*64)
        self.write("deploy/config/governance.json", decl)
        self.plan(error="missing_quality")
        self.write(example, dict(low, mode="strict"))
        self.write("EVOLUTION.json", [])
        self.assertEqual(self.plan()["local"], "full")
        self.write(example, dict(low, impact_paths={"invalid":["src/**"]}))
        self.plan(error="impact_paths 键或路径数组无效")
        self.write(example, low)
        for roles in (["robot-edge", "robot-edge"], [None], [{}], "robot-edge"):
            self.write("deploy/config/governance.json", dict(decl, roles=roles))
            self.plan(error="evolution_profile")
        self.write("deploy/config/governance.json", dict(decl, stack="robot", roles=["android-remote"]))
        self.assertEqual(self.plan()["sources"][:2], ["ros2", "android"])

    def test_basis_materials(self):
        trial = self.example()
        self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer="qa"))])
        rule = self.root/"src/AGENTS.md"
        rule.mkdir()
        self.plan(error="missing_or_large_file")
        rule.rmdir()
        for name in ("src/api/a.py", "tests/t.py", "AGENTS.md", "src/AGENTS.md", "docs/engineering/PROFILE.md"):
            path = self.root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            original = path.read_bytes() if path.exists() else None
            for bad in ((original or b"note")+b"\0", b"\xff", b"\xef\xbb\xbf \n", b"\x01\x02",
                        b"policy\x01", "\ufeff \ufeff\n".encode(), "\u200b\u200d ".encode(), "\ufe0f".encode()):
                with self.subTest(path=name, sample=bad):
                    path.write_bytes(bad)
                    self.plan(error="non_text")
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)
        self.assertEqual(self.plan()["signals"][0]["action"], "consult")

    def test_practice_receipts(self):
        from templates import evolution as ev
        for blank in INVISIBLE:
            with self.subTest(values=ascii(blank)), self.assertRaisesRegex(ValueError, "^non_text$"):
                ev.checked_text(blank.encode())
        for valid in ("\ufeff规则", "e\u0301", "\u2699\ufe0f", "{}", "\t#\r\n", "1"):
            self.assertEqual(ev.checked_text(valid.encode()), valid.removeprefix("\ufeff"))
        for content in ("\ufeff", "\ufeff  \r\n", "plan\0text", "\x01\x02", "\ufeff\ufeff\n", "\u200b", "\ufe0f"):
            trial = self.example()
            trial["practice"] = self.write("practice.md", content)
            self.evaluation["practice"] = trial["practice"]["sha256"]
            trial["evaluation"] = self.write("eval.json", self.evaluation)
            self.plan(proposal=trial, error="evolution_practice")
            self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer="qa"))])
            self.plan(error="evolution_practice")
            self.write("EVOLUTION.json", [])
        trial = self.example()
        for verdict in ("test_ok PASS\nFAIL", "ERROR\ntest_ok PASS", "test_ok PASS\ntest_ok PASS"):
            trial["evaluation"] = self.write("eval.json", dict(self.evaluation, verdict=verdict))
            self.plan(proposal=trial, error="evolution_regression")
        for verdict in ("test_ok PASS\n", "test_ok (sample.C.test_ok) ... ok"):
            trial["evaluation"] = self.write("eval.json", dict(self.evaluation, verdict=verdict))
            self.assertEqual(self.plan(proposal=trial)["proposal"]["state"], "needs_review")

    def source_fixture(self):
        """One reviewed API rule, with an unrelated task active."""
        self.handoff()
        self.style = "web/style.css"
        self.helper = "limits/bounds.py"
        self.write(self.style, "body{}")
        self.write("web/check.py", "def test_web(): pass")
        self.write(self.helper, "LIMIT=4")
        self.write("limits/AGENTS.md", "check bounds")
        self.write("EVOLUTION_INPUTS.json", {"TEST-1":[self.helper]})
        self.write("ROADMAP.md", (KIT/"templates/roadmap.md").read_text("utf8")+self.row+
                   "|1.0.0|REQ-2|TASK-2|verified|style|web/style.css|TEST-2|web/check.py#test_web|\n")
        self.example()
        self.args = {"files":[self.style]}

    def adoption(self, age=0, *, local=False, previous=None, name="first"):
        source = dict(self.source, checked=(self.today-dt.timedelta(days=age)).isoformat())
        if local:
            source.update(id="project", sha256=self.trial["basis"])
        evaluation = self.write(name+"-eval.json", dict(self.evaluation, source=source, previous=previous))
        decision = dict(self.trial, source=source, previous=previous, evaluation=evaluation,
                        owner="dev", reviewer="qa")
        return self.write(name+".json", decision)

    def test_source_scope(self):
        from templates import evolution as ev
        self.source_fixture()
        self.write("EVOLUTION.json", [self.adoption()])
        key = self.source["id"]
        self.write("offline.json", dict(id=key, url=ev.SOURCES[key], status="offline"))
        for observations in ({}, {key:"a"*64}, {"ssdf":"b"*64}):
            result = ev.evolve(self.root, dict(self.args, observations=observations))
            self.assertEqual((result["attention"], result["local"]), (0, "targeted"))
            self.assertEqual([s["test"] for s in result["signals"]], ["TEST-2"])
        for registered, request, reason in [
            ({key:"a"*64}, dict(observations={key:"b"*64}), "source_changed"),
            ({key:"c"*64}, dict(observations={key:"a"*64}), "source_changed"),
            ({key:"c"*64}, dict(files=[self.style, "FRONTIER.json"]), "source_changed"),
            ({}, {}, "source_missing"),
            (None, {}, "source_missing"),
            ({key:"a"*64}, dict(source_reports=["offline.json"]), "source_unconfirmed"),
        ]:
            with self.subTest(registered=registered, reason=reason):
                if registered is None:
                    (self.root/"FRONTIER.json").unlink()
                else:
                    self.write("FRONTIER.json", registered)
                result = ev.evolve(self.root, dict(self.args, **request))
                self.assertEqual((result["attention"], result["local"], result["next_step"]),
                                 (1, "full", "review_alerts"))
                item = result["signals"][0]
                self.assertEqual((item["test"], item["action"], item["reasons"]), ("TEST-1", "recheck", [reason]))
                self.assertEqual((item["review_task"], item["source"]), ("TASK-1", key))
                self.assertNotIn("practice", item)
                self.assertNotIn("basis", item)
        self.handoff("blocked")
        self.assertEqual(self.plan(observations={key:"b"*64})["next_step"], "wait_for_resume")

    def test_source_expiry(self):
        from templates import evolution as ev
        self.source_fixture()
        for local in (False, True):
            with self.subTest(local=local):
                self.write("EVOLUTION.json", [self.adoption(90, local=local)])
                self.assertEqual(ev.evolve(self.root, self.args)["attention"], 0)
                first = self.adoption(91, local=local)
                self.write("EVOLUTION.json", [first])
                response = ev.evolve(self.root, dict(self.args, limit=1))
                self.assertEqual((response["attention"], response["local"], response["next_offset"]), (1, "full", 1))
                item = response["signals"][0]
                self.assertEqual((item["action"], item["reasons"]), ("recheck", ["practice_expired"]))
                self.assertEqual(item["source"], "project" if local else "agent-evals")
                tail = ev.evolve(self.root, dict(self.args, limit=1, offset=1))
                self.assertEqual((tail["attention"], tail["signals"][0]["test"]), (1, "TEST-2"))
                self.write("IMPROVEMENTS.json", [dict(self.note, state="open")])
                self.assertEqual(ev.evolve(self.root, self.args)["signals"][0]["action"], "resolve")
                self.write("IMPROVEMENTS.json", [self.note])
                withdrawal = dict(owner="dev", reviewer="qa", action="withdraw", test="TEST-1", previous=first["sha256"])
                self.write("EVOLUTION.json", [first, self.write("withdraw.json", withdrawal)])
                self.assertEqual(ev.evolve(self.root, self.args)["attention"], 0)

    def test_source_reading(self):
        from templates import evolution as ev
        from unittest.mock import patch
        self.source_fixture()
        self.write("EVOLUTION.json", [self.adoption()])
        key = self.source["id"]
        self.write("offline.json", dict(id=key, url=ev.SOURCES[key], status="offline"))
        request = dict(self.args, source_reports=["offline.json"])
        with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
            result = ev.evolve(self.root, request)
            names = {call.args[1] for call in reads.call_args_list}
        self.assertEqual(names & {"src/api/a.py", "tests/t.py", self.helper, "limits/AGENTS.md"}, set())
        self.assertTrue({"first.json", "first-eval.json", "practice.md"} <= names)
        self.assertEqual((result["task"], result["signals"][0]["review_task"]), ("TASK-2", "TASK-1"))
        self.write(self.helper, "LIMIT=5")
        past = self.plan(task="TASK-1", source_reports=["offline.json"])
        self.assertEqual((past["active_task"], past["next_step"]), ("TASK-2", "confirm_task"))
        self.assertIn("basis_changed", past["signals"][0]["reasons"])
        self.assertIn("source_unconfirmed", past["signals"][0]["reasons"])
        (self.root/self.helper).unlink()
        self.assertEqual(ev.evolve(self.root, request)["attention"], 1)
        self.plan(task="TASK-1", error="evolution_inputs")
        self.write("practice.md", "altered")
        self.plan(source_reports=["offline.json"], error="evidence_drift")

    def test_source_review(self):
        self.source_fixture()
        key = self.source["id"]
        first = self.adoption(150)
        latest = self.adoption(90, previous=first["sha256"], name="renewed")
        self.write("EVOLUTION.json", [first, latest])
        plain = self.plan()
        self.assertNotIn("source_review", plain)
        self.assertEqual(self.plan(source_review=False), plain)
        for value in (1, "true", None, []):
            self.plan(source_review=value, error="evolution_request")
        tomorrow = (self.today+dt.timedelta(days=1)).isoformat()
        result = self.plan(source_review=True)
        self.assertEqual(result.pop("source_review"), {key:dict(active=1, due=0, first_expiry=tomorrow)})
        self.assertEqual(result, plain)
        page = dict(source_review=True, observations={key:"b"*64}, limit=1)
        due = self.plan(**page)
        self.assertEqual(due["source_review"], {key:dict(active=1, due=1, first_expiry=tomorrow)})
        self.assertEqual(due["source_review"], self.plan(**page, offset=1)["source_review"])
        withdrawal = dict(owner="dev", reviewer="qa", action="withdraw", test="TEST-1", previous=latest["sha256"])
        self.write("EVOLUTION.json", [first, latest, self.write("withdraw.json", withdrawal)])
        self.assertEqual(self.plan(source_review=True)["source_review"], {})
        self.write("EVOLUTION.json", [self.adoption(91, local=True, name="local")])
        self.assertEqual(self.plan(source_review=True)["source_review"],
                         {"project":dict(active=1, due=1, first_expiry=self.today.isoformat())})

        # A second test sharing the same source must be counted once, even
        # when both its digest and its age require a review.
        second = self.row.replace("TEST-1", "TEST-3").replace("REQ-1", "REQ-3")
        self.write("ROADMAP.md", (self.root/"ROADMAP.md").read_text("utf8")+second)
        self.write("EVOLUTION.json", [first, latest])
        scope = self.plan(task="TASK-1", files=["src/api/a.py"])
        new_basis = next(s["basis"] for s in scope["signals"] if s["test"] == "TEST-3")
        self.evaluation.update(test="TEST-3", basis=new_basis)
        self.trial.update(test="TEST-3", basis=new_basis)
        self.write("EVOLUTION.json", [first, latest, self.adoption(91, name="second")])
        combined = self.plan(**page)
        self.assertEqual(combined["source_review"], {key:dict(active=2, due=2, first_expiry=self.today.isoformat())})
        self.assertEqual(combined["attention"], 2)
        self.assertEqual(self.plan(source_review=True)["source_review"][key]["due"], 1)

    def receipt(self, status="unchanged", **fields):
        from templates import frontier
        key = self.source["id"]
        record = dict(id=key, url=frontier.SOURCES[key], status=status)
        if status != "offline":
            record["checked_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        if status in ("changed", "baseline", "unchanged"):
            record["sha256"] = self.source["sha256"]
        return dict(record, **fields)

    def pin_report(self, record):
        ref = self.write("observations/first.json", record)
        declaration = dict(sha256=self.source["sha256"], report=ref)
        self.write("FRONTIER.json", {self.source["id"]:declaration})
        return declaration

    def test_pinned_report(self):
        from templates import evolution as ev
        from unittest.mock import patch
        self.source_fixture()
        key = self.source["id"]
        self.write("EVOLUTION.json", [self.adoption()])
        args = dict(self.args, source_review=True)
        for status in ("offline", "timeout", "unavailable", "redirect", "http_error",
                       "invalid_response", "too_large", "changed", "baseline", "unchanged"):
            with self.subTest(status=status):
                record = self.receipt(status)
                self.write("FRONTIER.json", {key:self.source["sha256"]})
                self.write("observations/current.json", record)
                supplied = ev.evolve(self.root, dict(args, source_reports=["observations/current.json"]))
                plain = ev.evolve(self.root, args)
                self.assertNotIn("pinned_checks", plain)
                self.assertEqual((plain["local"], plain["attention"]), ("targeted", 0))
                pin = self.pin_report(record)
                with patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
                    result = ev.evolve(self.root, args)
                names = [c.args[1] for c in reads.call_args_list]
                self.assertEqual(names.count(pin["report"]["file"]), 1)
                self.assertFalse({"src/api/a.py", "tests/t.py", self.helper} & set(names))
                for private in (pin["report"]["file"], pin["report"]["sha256"], pin["sha256"], "https:"):
                    self.assertNotIn(private, json.dumps(result))
                self.assertEqual(result.pop("pinned_checks"), supplied["source_checks"])
                self.assertEqual(result, dict(supplied, source_checks={}))
                stale = status not in ("baseline", "unchanged")
                self.assertEqual((result["attention"], result["source_review"][key]["due"]), (int(stale),)*2)
                current = ev.evolve(self.root, dict(files=["src/api/a.py"]))
                self.assertEqual(current["signals"][0]["action"], "recheck" if stale else "consult")
                self.assertEqual("practice" in current["signals"][0], not stale)

    def test_report_conflicts(self):
        from templates import evolution as ev
        self.source_fixture()
        key = self.source["id"]
        known = self.source["sha256"]
        now = self.receipt()
        older = (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=1)).isoformat(timespec="seconds")
        for record, reason in [(self.receipt("offline"), "source_unconfirmed"),
                               (self.receipt("changed"), "source_changed"),
                               (dict(now, sha256="d"*64), "source_changed"),
                               (dict(now, checked_at=older), "report_older")]:
            for pin, temporary in ((now, record), (record, now)):
                with self.subTest(reason=reason, pinned=pin==record):
                    self.pin_report(pin)
                    self.write("now.json", temporary)
                    extra = dict(source_reports=["now.json"], source_review=True, limit=1)
                    self.write("EVOLUTION.json", [])
                    with self.assertRaisesRegex(ValueError, "^evolution_stale$"):
                        ev.evolve(self.root, dict(extra, proposal=self.trial))
                    first = self.adoption()
                    self.write("EVOLUTION.json", [first])
                    result = ev.evolve(self.root, dict(self.args, **extra))
                    self.assertEqual((result["local"], result["attention"]), ("full", 1))
                    self.assertEqual(result["signals"][0]["reasons"], [reason])
                    self.assertEqual(result["source_review"][key]["due"], 1)
                    self.assertEqual(result["source_review"], ev.evolve(
                        self.root, dict(self.args, offset=result["next_offset"], **extra))["source_review"])
                    remove = dict(action="withdraw", test="TEST-1", previous=first["sha256"])
                    plan = ev.evolve(self.root, dict(extra, proposal=remove))
                    self.assertEqual(plan["proposal"]["state"], "needs_review")
                    self.assertTrue(all("practice" not in item for item in plan["signals"]))
        self.pin_report(self.receipt("changed"))
        self.assertEqual(self.plan(observations={key:known})["attention"], 1)
        self.pin_report(now)
        self.assertEqual(self.plan(observations={key:"d"*64})["attention"], 1)
        self.write("EVOLUTION.json", [])
        self.assertEqual(self.plan(proposal=self.trial)["proposal"]["state"], "needs_review")
        self.write("EVOLUTION.json", [self.adoption(91)])
        expired = self.plan(source_review=True)
        self.assertEqual(expired["signals"][0]["reasons"], ["practice_expired"])
        self.assertEqual(expired["source_review"][key]["due"], 1)

    def test_report_binding(self):
        from templates import evolution as ev
        from unittest.mock import patch
        self.source_fixture()
        key, record = self.source["id"], self.receipt()
        self.write("EVOLUTION.json", [self.adoption()])
        pin = self.pin_report(record)
        ref = pin["report"]
        for bad in [None, [], {}, 0, dict(pin, sha256="wrong"), dict(pin, extra=True),
                    dict(pin, report=None), dict(pin, report=dict(ref, other=True)),
                    dict(pin, report=dict(ref, file=1)), dict(pin, report=dict(ref, sha256="bad"))]:
            with self.subTest(bad=bad):
                self.write("FRONTIER.json", {key:bad})
                with self.assertRaisesRegex(ValueError, "^evolution_observation$"):
                    ev.evolve(self.root, self.args)
        for name, error in (("../outside.json","unsafe_path"), ("missing.json","missing_or_large_file")):
            self.write("FRONTIER.json", {key:dict(pin, report=dict(ref, file=name))})
            self.plan(error=error)
        self.pin_report(record)
        self.write(ref["file"], json.dumps(record)+"\n")
        self.plan(error="evidence_drift")
        self.pin_report('{"id":"agent-evals","id":"ssdf"}')
        self.plan(error="duplicate_field")
        later = (dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=1)).isoformat(timespec="seconds")
        for bad in (dict(record, checked_at=later), dict(record, extra="private"),
                    dict(record, url="https://private.invalid"), dict(record, id="ssdf", url=ev.SOURCES["ssdf"])):
            self.pin_report(bad)
            self.plan(error="frontier_report")
        self.pin_report(record)
        receipt = self.root/ref["file"]
        alias = self.root/"second.json"
        alias.hardlink_to(receipt)
        for supplied in ([], [ref["file"]], [alias.name]):
            with self.subTest(supplied=supplied), patch.object(ev.lc, "raw", wraps=ev.lc.raw) as reads:
                with self.assertRaisesRegex(ValueError, "^link$"):
                    ev.evolve(self.root, dict(self.args, source_reports=supplied))
                self.assertFalse({ref["file"], alias.name} & {c.args[1] for c in reads.call_args_list})
        self.plan(error="link")
        alias.unlink()
        alias.write_bytes(receipt.read_bytes())
        self.assertFalse(receipt.samefile(alias))
        self.assertEqual(self.plan(files=["src/api/a.py"])["signals"][0]["action"], "consult")

    def test_installed_reports(self):
        target = self.root/"app"
        cli = [sys.executable, "-B"]
        # The project owns both originals, including their line endings.
        target.mkdir()
        offline = subprocess.check_output(cli + [str(KIT/"templates/frontier.py"), "--source", "android"],
                                          cwd=target, timeout=60)
        proof = target/"source.json"
        proof.write_bytes(offline)
        pin = dict(sha256="b"*64, report=dict(file=proof.name, sha256=hashlib.sha256(offline).hexdigest()))
        db = target/"FRONTIER.json"
        original = (json.dumps({"android":pin, "ssdf":"c"*64})+"\r\n").encode()
        db.write_bytes(original)
        subprocess.check_output(cli+[str(KIT/"init_ai_kit.py"), "--stack", "android", "--all",
                                     "--skill-policy", "local", "--project-root", str(target), "--json"],
                                cwd=self.root, timeout=60)
        command = cli + ["scripts/lifecycle.py", "evolve"]
        first = subprocess.check_output(command, cwd=target, timeout=60)
        self.assertEqual(first, subprocess.check_output(command, cwd=target, timeout=60))
        result = json.loads(first)
        self.assertEqual(result["pinned_checks"], {"android":"offline"})
        self.assertEqual(result["source_checks"], {})
        self.assertEqual((proof.read_bytes(), db.read_bytes()), (offline, original))
        self.assertNotIn("source.json", first.decode())
        self.assertTrue(result["full_gate_required"])

    def test_source_reports(self):
        from templates import frontier

        trial = self.example()
        checked = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        source = self.source["id"]
        record = dict(id=source, url=frontier.SOURCES[source], checked_at=checked.isoformat(),
                      status="unchanged", sha256=self.source["sha256"])
        reports = ["observation.json"]
        self.write(reports[0], record)
        self.assertEqual(self.plan(source_reports=reports, proposal=trial)["proposal"]["state"], "needs_review")
        failed = dict(id=source, url=record["url"], checked_at=checked.isoformat(), status="timeout")
        self.write(reports[0], failed)
        self.plan(source_reports=reports, proposal=trial, error="evolution_stale")
        self.write(reports[0], dict(record, status="changed"))
        self.plan(source_reports=reports, proposal=trial, error="evolution_stale")
        self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer="qa"))])
        for receipt, reason in [
            (failed, "source_unconfirmed"),
            (dict(id=source, url=record["url"], status="offline"), "source_unconfirmed"),
            (dict(record, sha256="c"*64, status="changed"), "source_changed"),
            (dict(record, status="changed"), "source_changed"),
            (dict(record, sha256="c"*64), "source_changed"),
            (dict(record, checked_at=(checked-dt.timedelta(days=1)).isoformat()), "report_older"),
        ]:
            self.write(reports[0], receipt)
            result = self.plan(source_reports=reports)
            signal = result["signals"][0]
            self.assertEqual((signal["action"], result["local"]), ("recheck", "full"))
            self.assertIn(reason, signal["reasons"])
            self.assertNotIn("practice", signal)
            self.assertNotIn("https:", json.dumps(result))
        self.write(reports[0], record)
        self.assertEqual(self.plan(source_reports=reports)["signals"][0]["action"], "consult")
        # A supplied change must not be hidden just because the next task is unrelated.
        self.assertFalse(self.plan(files=["other/a.txt"], source_reports=reports)["signals"])
        self.write(reports[0], failed)
        other = self.plan(files=["other/a.txt"], source_reports=reports)
        self.assertEqual((other["attention"], other["signals"][0]["action"]), (1, "recheck"))
        self.assertNotIn("practice", other["signals"][0])
        self.write(reports[0], record)
        self.plan(source_reports=reports*2, error="evolution_observation")
        self.plan(source_reports=reports, observations={source:"b"*64}, error="evolution_observation")
        self.plan(source_reports=["../observation.json"], error="unsafe_path")
        self.write(reports[0], '{"status":"changed","status":"unchanged"}')
        self.plan(source_reports=reports, error="duplicate_field")
        self.write(reports[0], dict(record, url="https://private.invalid"))
        self.plan(source_reports=reports, error="frontier_report")
        self.write(reports[0], record)
        self.source["checked"] = (self.today-dt.timedelta(days=91)).isoformat()
        trial["evaluation"] = self.write("eval.json", self.evaluation)
        self.write("EVOLUTION.json", [self.write("record.json", dict(trial, owner="dev", reviewer="qa"))])
        stale = self.plan(source_reports=reports)["signals"][0]
        self.assertEqual(stale["action"], "recheck")
        self.assertIn("practice_expired", stale["reasons"])

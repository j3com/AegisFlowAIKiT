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

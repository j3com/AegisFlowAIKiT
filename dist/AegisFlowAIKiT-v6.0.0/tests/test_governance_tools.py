"""Read-only governance and planning in independent project repositories."""
import json
import sys
import unittest

import test_governance as fixtures
from templates.deploy.risk import classify


class GovernanceTools(unittest.TestCase):
    def setUp(self):
        self.g = fixtures.Governance()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()

    def policy(self, **values):
        settings = dict(mode="standard", minimum_risk="L0", commands={}, **values)
        fixtures.save(self.g.cfg/"quality.json", settings)
        self.g.commit()
        return self.g.exec("git", "rev-parse", "HEAD").strip()

    def test_risk_paths(self):
        for name, risk in [("MotorControl.kt","L4"), ("src/RobotCommandService.kt","L4"),
                           ("AuthService.java","L3"), ("db/UserDao.kt","L3"), ("Author.java","L2")]:
            self.assertEqual(classify(name),risk)
        g = self.g
        g.file("special/Stop.kt","class Stop")
        base = self.policy(risk_paths={"L4":["**/special/*.kt","**/*.css"], "L3":["motor_control/*"]})
        (g.root/"special/Stop.kt").rename(g.root/"Stop.kt")
        g.file("design.css","body {}")
        g.commit()
        args = ("quality_gate","--base",base,"--stage","staging")
        result = g.tool(*args,"--risk","L0")
        self.assertEqual(result["risk"],"L4")
        self.assertTrue({"simulation","visual","authorization"} <= set(result["required"]))
        self.assertIn("authorization",g.tool(*args,"--ready",ok=False)["reason"])
        self.assertFalse(g.out.exists())
        for invalid in [{"L0":["*"]},{"L5":["*"]},{"L4":"src"},{"L3":["../outside"]},{"L4":[""]}]:
            self.policy(risk_paths=invalid)
            self.assertIn("risk_paths",g.tool(*args,ok=False)["reason"])

    def test_visual_risk_overlap(self):
        g = self.g
        base = self.policy()
        for name, risk in [("UserAuth.css", "L3"), ("RobotCommand.svg", "L4")]:
            with self.subTest(path=name):
                g.file(name, "asset")
                g.commit()
                plan = g.tool("quality_gate", "--stage", "staging", "--impact", "--base", base)
                self.assertEqual(plan["risk"], risk)
                self.assertIn("visual", plan["required"])
                base = g.exec("git", "rev-parse", "HEAD").strip()

    def test_impact(self):
        g = self.g
        g.file("lib/driver.py","state=1")
        base = self.policy(risk_paths={"L4":["lib/*"]},impact_paths={"TEST-4":["lib/*.py"]})
        (g.root/"lib/driver.py").rename(g.root/"moved.py")
        g.commit()
        args = ("quality_gate","--stage","staging","--base",base)
        before = g.exec("git","status","--porcelain")
        result = g.tool(*args,"--impact")
        self.assertEqual(result["scope"],g.tool(*args)["scope"])
        self.assertFalse(result["executed"])
        self.assertEqual(result["risk"],"L4")
        self.assertEqual(result["paths"]["lib/driver.py"]["tests"],["TEST-4"])
        self.assertEqual(result["unmapped"],["moved.py"])
        self.assertEqual(result["trace"][0]["requirement"],"REQ-1")
        self.assertEqual(result["tests"],g.registration["tests"])
        self.assertEqual(before,g.exec("git","status","--porcelain"))
        self.assertFalse(g.out.exists())
        self.policy(impact_paths={"TEST-unknown":["src/*"]})
        self.assertIn("impact_paths",g.tool(*args,"--impact",ok=False)["reason"])

    def test_doctor_modes(self):
        g = self.g
        g.exec("git","tag","v0.9.0")
        g.file("note.md","test")
        g.commit()
        def doctor(mode,ok=True):
            raw=g.exec(sys.executable,fixtures.KIT/"doctor_release.py","doctor","--strict",
                       "--mode",mode,"--json",ok=ok)
            return json.loads(raw)
        kit_rows = json.loads(g.exec(sys.executable,fixtures.KIT/"doctor_release.py","doctor","--mode","kit","--json"))
        self.assertTrue(any("技能模板" in r["message"] and r["status"] == "PASS" for r in kit_rows))
        self.assertFalse(any(r["status"] == "FAIL" for r in kit_rows))
        self.assertEqual(doctor("global",False)[-1]["status"],"WARN")
        self.assertEqual(doctor("ci")[-1]["status"],"PASS")
        self.assertEqual(doctor("project",False)[-1]["status"],"FAIL")
        g.exec("git","config","core.hooksPath",".githooks")
        self.assertEqual(doctor("project")[-1]["status"],"PASS")
        self.assertEqual(doctor("release")[-1]["status"],"PASS")
        g.file("VERSION","1.0.2")
        g.commit()
        rows=doctor("release",False)
        self.assertTrue(any("追溯" in row["message"] for row in rows))
        self.assertFalse(g.out.exists())

    def test_release_structure(self):
        g = self.g
        g.exec("git", "config", "core.hooksPath", ".githooks")
        g.exec("git", "tag", "v0.9.0")
        config = g.cfg/"build.json"
        valid = json.loads(config.read_bytes())
        for fields in ({"commands": [[]]}, {"artifacts": [{}]},
                       {"artifacts": [{"pattern": "../outside"}]},
                       {"preset": "android", "certificate_sha256": "bad", "application_id": "test.app"}):
            with self.subTest(fields=fields):
                fixtures.save(config, {**valid, **fields})
                g.commit()
                result = g.exec(sys.executable, fixtures.KIT/"doctor_release.py", "doctor",
                                "--mode", "release", "--json", ok=False)
                self.assertIn("正式构建", result)
        fixtures.save(config, {**valid, "preset": "android", "certificate_sha256": "AA:" * 31 + "AA",
                               "application_id": "test.app"})
        g.commit()
        g.file("note.md", "review")
        g.commit()
        raw = g.exec(sys.executable, fixtures.KIT/"doctor_release.py", "doctor", "--mode", "release",
                     "--base", "HEAD~1", "--strict", "--json")
        self.assertEqual(json.loads(raw)[-1]["status"], "PASS")
        self.assertFalse(g.out.exists())

    def test_maintenance_index(self):
        g = self.g
        g.file("TASK_INDEX.md", "|任务|状态|记录|\n|---|---|---|\n"
               "|KIT-1 修订|已完成|历史|\n|KIT-2 验证|阻塞|待处理|\n")
        g.file("TASK_CONTEXT.md", "- [ ] KIT-1 重复执行\n")
        raw = g.exec(sys.executable, "scripts/context_check.py", "--json", ok=False)
        self.assertEqual({i["code"] for i in json.loads(raw)["issues"]}, {"closed_focus", "no_resume"})

    def test_context(self):
        g=self.g
        def check(ok):
            return json.loads(g.exec(sys.executable,"scripts/context_check.py","--json",ok=ok))
        self.assertEqual(check(True)["status"],"PASS")
        g.file("TASK_INDEX.md","|编号|目标|状态|详情|\n|---|---|---|---|\n"
               "|TASK-1|first|已完成|[first](docs/tasks/first.md)|\n"
               "|TASK-2|lab|阻塞|[lab](docs/tasks/lab.md)|\n")
        g.file("TASK_CONTEXT.md","- [ ] TASK-1\n- [ ] TASK-3\n")
        codes={i["code"] for i in check(False)["issues"]}
        self.assertTrue({"focus_count","closed_focus","unknown_focus","missing_link","no_resume"} <= codes)
        g.file("docs/tasks/first.md","done")
        g.file("docs/tasks/lab.md","解除条件：专用测试环境可用。")
        g.file("TASK_CONTEXT.md","- [ ] TASK-2 等待专用环境\n")
        self.assertEqual(check(True)["status"],"PASS")
        g.file("CONTEXT.md","# context\n<!-- project-version: 0.9.0 -->\n")
        self.assertIn("version_mismatch",{i["code"] for i in check(False)["issues"]})
        g.file("CONTEXT.md","<!-- authorization-until: 2001-01-01 -->")
        g.file("docs/tasks/lab.md","状态：已完成\n解除条件：专用实例可用")
        codes={i["code"] for i in check(False)["issues"]}
        self.assertTrue({"expired_authorization","status_mismatch"} <= codes)
        g.file("docs/tasks/lab.md","解除条件：实例可用")
        g.file("CONTEXT.md","<!-- project-version: 1.0.0 -->")
        self.assertEqual(check(True)["status"],"PASS")
        g.file("CONTEXT.md","[outside](../private.md)\n")
        self.assertIn("unsafe_link",{i["code"] for i in check(False)["issues"]})

    def test_skills(self):
        for name in ("change-impact","context-check"):
            content=(self.g.root/".agents/skills"/name/"SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: "+name,content)
            self.assertIn("--",content)

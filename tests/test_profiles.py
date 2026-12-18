from pathlib import Path
import json
import os
import subprocess
import sys
from kit_sandbox import workspace
import unittest

KIT = Path(__file__).resolve().parents[1]


class Profiles(unittest.TestCase):
    def setUp(self):
        self.root = workspace(self)/"应用 test"
        self.root.mkdir()
        self.env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
                        CODEX_HOME=str(self.root.parent/"home"), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_COUNT="0", GIT_AUTHOR_NAME="Lab",
                        GIT_COMMITTER_NAME="Lab", GIT_AUTHOR_EMAIL="lab@example.invalid",
                        GIT_COMMITTER_EMAIL="lab@example.invalid")

    def cmd(self, *args, ok=True):
        result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True,
                                timeout=50, encoding="utf-8", errors="replace")
        self.assertEqual(result.returncode == 0, ok, (args, result.stdout[-500:], result.stderr[-500:]))
        return result.stdout + result.stderr

    def py(self, *args, **kw):
        return self.cmd(sys.executable, "-B", *args, **kw)

    def kit(self, *args):
        return self.py(KIT/"init_ai_kit.py", "--theme", "teal", "--all", *args)

    def save(self, rel, text):
        p = self.root/rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf-8")

    def commit(self, msg="feat: example"):
        self.cmd("git", "init", "-q")
        self.cmd("git", "add", ".")
        self.cmd("git", "commit", "-m", msg)
        return self.cmd("git", "rev-parse", "HEAD").strip()

    def test_combine_and_repeat(self):
        self.kit("--stack", "android")
        docs = ["AGENTS.md", "ARCHITECTURE.md", "VERIFICATION_CHEATSHEET.md",
                ".agents/skills/strict-engineering/SKILL.md", "docs/engineering/PROFILE.md"]
        before = {p: (self.root/p).read_bytes() for p in docs}
        self.save("TASK_CONTEXT.md", "custom")
        self.kit("--role", "android-remote", "--role", "robot-edge")
        for p in docs:
            self.assertNotEqual(before[p], (self.root/p).read_bytes(), p)
        self.assertEqual((self.root/"TASK_CONTEXT.md").read_bytes(), b"custom")
        state = self.root/".ai-kit/manifest.json"
        current = state.read_bytes()
        self.assertEqual(json.loads(current)["config"]["project"]["profile"], "robot")
        self.py(KIT/"manage_ai_kit.py", "--upgrade")
        self.assertEqual(state.read_bytes(), current)

    def test_vue(self):
        self.save("apps/web/package.json", {"dependencies":{"vue":"3"}})
        self.kit("--stack", "web", "--profile", "backend")
        self.assertFalse((self.root/"blocks/StatusBlock.tsx").exists())
        self.assertIn("Vue", (self.root/"AGENTS.md").read_text(encoding="utf-8"))

    def test_monorepo(self):
        self.save("apps/web/package.json", {"scripts":{"typecheck":"tsc", "test":"vitest run"}})
        self.save("pnpm-lock.yaml", "lockfileVersion: 9")
        self.save("apps/api/tests/test_contract.py",
                  "import unittest\nclass Test(unittest.TestCase):\n def test_valid(self): self.assertTrue(True)\n"
                  " def test_bad(self): self.fail('expected')\n")
        self.kit("--stack", "web", "--profile", "backend")
        script = "scripts/verify.py"
        plan = json.loads(self.py(script, "--list"))
        self.assertEqual({j["module"] for j in plan}, {"apps/api","apps/web"})
        self.assertTrue(any(j["command"][0]=="pnpm" for j in plan))
        self.assertEqual(len(json.loads(self.py(script, "--list", "--level", "V0"))), 1)
        self.py(script, "--module", "apps/api", "--case", "test_valid", "--level", "V1")
        self.py(script, "--module", "apps/api", "--case", "does_not_exist", "--level", "V1", ok=False)
        self.py(script, "--module", "apps/api", "--require-tests", ok=False)
        self.assertFalse((self.root/"node_modules").exists())

    def test_explicit_and_bounds(self):
        self.kit("--stack", "backend")
        self.save("custom/job/who.py", "from pathlib import Path\nassert Path.cwd().name=='job'\nimport sys\nsys.stdout.write('AI_KIT_TEST_RESULT={\"passed\":1,\"failed\":0}')\n")
        self.save("scripts/verification.json", {"modules":["custom/job"],"extra":{"custom/job":[
            {"kind":"test","command":["{python}","who.py"]}]}})
        self.py("scripts/verify.py","--require-tests")
        self.save("scripts/verification.json", {"modules":["../other"]})
        self.py("scripts/verify.py","--list", ok=False)
        self.save("scripts/verification.json", {"modules":["missing"]})
        self.py("scripts/verify.py","--list", ok=False)

    def test_untagged_deleted_ui_and_motor(self):
        self.kit("--stack", "backend")
        self.save("src/Badge.kt", "@Composable fun Badge() = Unit")
        self.save("motor_control/state.py", "ACTIVE = False")
        first = self.commit()
        gate = ["deploy/quality_gate.py", "--stage", "staging"]
        self.assertIn("visual", json.loads(self.py(*gate))["required"])
        for path in ("src/Badge.kt", "motor_control/state.py"):
            (self.root/path).unlink()
        self.commit("feat: remove legacy paths")
        plan = json.loads(self.py(*gate))
        self.assertEqual(plan["risk"], "L4")
        self.assertIn("visual", plan["required"])
        self.assertIn("visual", json.loads(self.py(*gate, "--base", first))["required"])
        self.save("production/site.py", "FLAG = True")
        self.commit("feat: introduce production config")
        mixed = json.loads(self.py(*gate))
        self.assertEqual(mixed["risk"], "L4")
        self.assertIn("visual", mixed["required"])
        self.cmd("git", "tag", "v1.0.0")
        self.cmd("git", "commit", "--allow-empty", "-m", "docs: empty")
        clean = json.loads(self.py(*gate))
        self.assertEqual(clean["changed_count"], 0)
        self.assertNotIn("visual", clean["required"])
        self.save("production/untracked.py", "FLAG = True")
        self.assertEqual(json.loads(self.py(*gate))["risk"], "L4")

    def test_untagged_removed_ui_with_added_motor(self):
        self.kit("--stack", "backend")
        self.save("src/Badge.kt", "@Composable fun Badge() = Unit")
        self.commit()
        (self.root/"src/Badge.kt").unlink()
        self.save("motor_control/state.py", "ACTIVE = False")
        self.commit()
        plan = json.loads(self.py("deploy/quality_gate.py", "--stage", "staging"))
        self.assertEqual(plan["risk"], "L4")
        self.assertIn("visual", plan["required"])
        self.assertIn("simulation", plan["required"])

    def test_shallow_scope(self):
        self.kit("--stack", "backend")
        self.commit()
        self.save("notes.md", "tip")
        head = self.commit()
        (self.root/".git/shallow").write_bytes((head+"\n").encode())
        result = self.py("deploy/quality_gate.py", "--stage", "staging", "--ready", ok=False)
        self.assertIn("浅克隆", result)

    def test_visual_mixed(self):
        self.kit("--stack", "web")
        self.commit()
        self.cmd("git","tag","v1.0.0")
        self.save("notes.md", "after tag")
        self.commit("docs: after tag")
        for path, body in (("app/OrderView.tsx","export default 0"), ("app/Main.kt","@Composable fun Line() {}"),
                           ("ui/Panel.kt","class Panel"), ("res/layout/activity.xml","<View/>"),("main.vue","<template/>")):
            self.save(path,body)
            gate = json.loads(self.py("deploy/quality_gate.py","--stage","staging"))
            self.assertIn("visual",gate["required"],path)
            self.assertIn("test",gate["required"],path)
            (self.root/path).unlink()
        self.save("services/order.kt", "class Order")
        self.assertNotIn("visual",json.loads(self.py("deploy/quality_gate.py"))["required"])

    def test_ready_and_run(self):
        self.kit("--stack","backend")
        self.save("tests/test_business.py","import unittest\nclass Test(unittest.TestCase):\n def test_case(self): self.assertEqual(4,2+2)\n")
        self.commit()
        args = ["deploy/quality_gate.py","--stage","staging"]
        r = self.py(*args,"--ready",ok=False)
        self.assertIn("compatibility",r)
        self.assertIn("NOT_READY",self.py(KIT/"doctor_release.py","doctor","--strict",ok=False))
        self.assertFalse((self.root/".ai-output").exists())
        for name in ("integration","compatibility","recovery"):
            self.save(f"scripts/{name}.py","from pathlib import Path\nassert Path('AGENTS.md').exists()\n")
        self.save("deploy/config/quality.json", {"mode":"standard","minimum_risk":"L3",
                  "commands":{name:["{python}", "-B",f"scripts/{name}.py"]
                              for name in ("integration","compatibility","recovery")}})
        self.commit()
        info = json.loads(self.py(*args,"--ready"))
        self.assertEqual(info["status"],"CONFIGURED")
        self.assertFalse(info["executed"])
        self.assertFalse((self.root/".ai-output").exists())
        self.assertEqual(json.loads(self.py(*args,"--run"))["status"],"PASS")

    def test_ci(self):
        self.kit("--stack","backend")
        base = self.commit()
        self.save("src/demo.txt","hi")
        good = self.commit("fix(api): test contract")
        self.py("scripts/ci_check.py","--base",base,"--head",good)
        self.save("src/demo.txt","more")
        bad = self.commit("bad")
        self.assertIn(bad,self.py("scripts/ci_check.py","--base",base,"--head",bad,ok=False))
        self.save("CONTEXT.md", " ")
        self.assertIn("CONTEXT.md",self.py("scripts/ci_check.py",ok=False))

    def test_embedded_budget(self):
        self.kit("--stack","embedded")
        self.save("CMakeLists.txt","project(host)")
        self.assertIn("build-host",self.py("scripts/verify.py","--list"))
        code = ("from firmware_budget import measure\n"
                "def check(a,b): return measure('text data bss dec hex file\\n12 4 5 21 15 fw.elf',"
                "{'flash_max_bytes':a,'ram_max_bytes':b})\n"
                "assert check(16,9)['status']=='PASS'\n"
                "assert check(15,8)['exceeded']==['flash','ram']\n")
        self.save("scripts/probe.py",code)
        self.py("scripts/probe.py")
        self.py("scripts/firmware_budget.py","--config","scripts/firmware.example.json",ok=False)

    def test_feature_matrix(self):
        self.kit("--stack","backend")
        for name in ("services/go/go.mod","apps/web/Cargo.toml","libs/math/CMakeLists.txt",
                     "libs/math/src/demo.cpp","apps/api/tests/test_one.py"):
            self.save(name,"")
        self.save("scripts/verification.json",{"features":["go-race","python-static","rust-strict",
                                                           "cppcheck","sanitizers"]})
        jobs=json.loads(self.py("scripts/verify.py","--list"))
        commands=[j["command"] for j in jobs]
        self.assertIn(["go","test","-race","-count=1","./..."],commands)
        self.assertIn(["cargo","fmt","--check"],commands)
        self.assertTrue(any(c[0]=="cppcheck" for c in commands))
        self.assertTrue(any("-fsanitize=address,undefined" in " ".join(c) for c in commands))
        self.assertIn(["ruff","check","."],commands)

    def test_explicit_missing(self):
        self.kit("--stack","backend")
        self.save("modules/empty/package.json",{"scripts":{}})
        self.save("test_ok.py","import unittest\nclass Test(unittest.TestCase):\n def test_valid(self): self.assertTrue(True)\n")
        self.save("scripts/verification.json",{"modules":[".","modules/empty"]})
        self.assertIn("modules/empty",self.py("scripts/verify.py","--require-tests",ok=False))
        self.save("deploy/config/quality.json",{"mode":"standard","minimum_risk":"L0",
            "commands":{"test":["{python}","scripts/verify.py","--list"]}})
        self.commit()
        self.assertIn("预览",self.py("deploy/quality_gate.py","--stage","staging","--run",ok=False))

    def test_budget_gate(self):
        self.kit("--stack","embedded")
        self.save("scripts/firmware.json",{"tool":"size","toolchain":"board.cmake","elf":"build-target/board.elf",
                                         "flash_max_bytes":16,"ram_max_bytes":8})
        self.save("board.cmake","")
        self.save("scripts/budget_test.py", """import sys
import subprocess
from unittest.mock import patch
from pathlib import Path
import firmware_budget
def fake(cmd, **kwargs):
    if cmd[:2]==['cmake','--build']:
        (Path(cmd[2])/'board.elf').write_bytes(b'test')
    if cmd[0]=='size':
        return subprocess.CompletedProcess(cmd,0,'text data bss dec hex file\\\\n12 4 5 21 15 board.elf'.replace('\\\\n',chr(10)))
with patch.object(subprocess,'run',side_effect=fake):
    sys.exit(firmware_budget.main())
""")
        result=self.py("scripts/budget_test.py","--build",ok=False)
        self.assertEqual(json.loads(result)["exceeded"],["ram"])
        self.assertIn("firmware-budget",json.loads(self.py("deploy/quality_gate.py"))["required"])
        self.save("deploy/config/quality.json",{"mode":"standard","minimum_risk":"L3",
                  "commands":{"firmware-budget":["{python}","scripts/verify.py"]}})
        self.commit()
        err=self.py("deploy/quality_gate.py","--stage","staging","--run",ok=False)
        self.assertIn("保留检查名",err)

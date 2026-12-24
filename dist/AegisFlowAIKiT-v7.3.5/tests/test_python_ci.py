"""KIT-522 and KIT-523. No downloads or changes to the caller's Python environment."""
import json
import sys
import unittest

import test_profiles as fixtures


class PythonCI(unittest.TestCase):
    def setUp(self):
        lab = self.lab = fixtures.Profiles()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        lab.env.pop("GITHUB_ACTIONS", None)
        lab.env.pop("AI_KIT_PYTHON_PREFIX", None)
        lab.kit("--stack", "general")
        self.save = lab.save
        self.ci = lambda *a, **kw: lab.py("scripts/ci_check.py", *a, **kw)

    def test_requirements_fallback(self):
        self.save("requirements.txt", "# no dependencies")
        plan = json.loads(self.ci("--python-plan"))
        self.assertEqual(plan["mode"], "requirements")
        self.assertEqual(plan["commands"], [[sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]])
        self.assertIn("GitHub Actions", self.ci("--install", ok=False))

    def test_lock_precedence(self):
        self.save("requirements.txt", "unused")
        self.save("uv.lock", "version = 1")
        self.save("pyproject.toml", "[project]\nname='app'\n")
        self.save("scripts/verification.json", {"python":{"groups":["dev"],"extras":["gui"]}})
        plan = json.loads(self.ci("--python-plan"))
        self.assertEqual(plan["commands"], [["uv","sync","--locked","--python",sys.executable,
                                            "--group","dev","--extra","gui"]])
        self.assertFalse((self.lab.root/".venv").exists())
        self.save("scripts/verification.json", {"python":{"groups":["--no-dev"]}})
        self.assertIn("groups",self.ci("--python-plan",ok=False))

    def test_lock_conflict(self):
        self.save("services/api/uv.lock", "version = 1")
        self.save("services/api/pyproject.toml","")
        self.assertIn("uv.lock",self.ci("--python-plan",ok=False))

    def test_tracked_tests(self):
        self.lab.commit()
        self.save("tests/test_new.py","def test_pending(): pass")
        self.assertIn("tests/test_new.py",self.ci(ok=False))
        self.lab.commit()
        self.ci()
        self.save(".gitignore","tests/test_hidden.py\n")
        self.save("tests/test_hidden.py","def test_hidden(): pass")
        self.assertIn("tests/test_hidden.py",self.ci(ok=False))

    def test_environment_mismatch(self):
        self.lab.env["AI_KIT_PYTHON_PREFIX"]=str(self.lab.root/"wrong")
        self.assertIn("解释器", self.ci("--check-python",ok=False))
        self.assertIn("解释器", self.lab.py("scripts/verify.py","--require-tests",ok=False))

    def test_no_silent_fallback(self):
        self.save("tests/test_functions.py","async def test_async(): pass\n")
        self.save("tests/test_plain.py","import unittest\nclass Suite(unittest.TestCase):\n def test_valid(self): pass\n")
        out = self.lab.cmd(sys.executable,"-S","-B","scripts/verify.py","--require-tests",ok=False)
        self.assertIn("pytest",out)

    def test_pytest_flags_and_junit(self):
        self.save("tests/test_one.py","def test_one(): pass\n")
        plan=json.loads(self.lab.py("scripts/verify.py","--list"))
        for flag in ["--strict-config","--strict-markers"]:
            self.assertIn(flag,plan[0]["command"])
        self.save("check_counts.py", """from pathlib import Path
import sys
sys.path.insert(0,'deploy')
from test_counts import junit
xml = Path('result.xml')
xml.write_text('<testsuite><testcase name="ok"/><testcase name="async"><skipped/></testcase></testsuite>')
result = junit([xml])
assert result['ids']==['ok'] and result['skipped_ids']==['async']
""")
        self.lab.py("check_counts.py")

    def test_partial_skip(self):
        self.save("test_example.py","import unittest\nclass Case(unittest.TestCase):\n"
                  " def test_ok(self): pass\n @unittest.skip('platform')\n def test_other(self): pass\n")
        def verify(ok):
            return self.lab.cmd(sys.executable,"-B","scripts/verify.py","--require-tests",ok=ok)
        name=".:test_example.Case.test_other"
        self.assertIn(name,verify(False))
        self.save("scripts/verification.json",{"python":{"allow_skipped":{name:"other OS"}}})
        stats=json.loads(verify(True).split("AI_KIT_TEST_RESULT=")[-1].splitlines()[0])
        self.assertEqual(stats["skipped_ids"],[name])
        self.assertNotIn(name,stats["ids"])
        self.assertEqual(stats["passed"],1)
        self.save("scripts/verification.json",{"python":{"allow_skipped":{name:" "}}})
        self.assertIn("allow_skipped",verify(False))

    def test_plugin_preflight(self):
        self.save("tests/test_one.py","async def test_one(): pass\n")
        self.save("pyproject.toml",'[tool.pytest.ini_options]\nasyncio_mode = "auto"\n')
        self.lab.env.pop("PYTHONPATH",None)
        for script,flag in (("ci_check","--check-python"),("verify","--require-tests")):
            error=self.lab.cmd(sys.executable,"-S","-B",f"scripts/{script}.py",flag,ok=False)
            self.assertIn("pytest-asyncio",error)

    def test_mandatory_id_never_exempt(self):
        self.save("check_required.py", """import sys
sys.path.insert(0,"deploy")
from test_counts import validate, unittest_count
try:
    validate({"passed":1,"failed":0,"ids":["x"],"skipped_ids":["x"]},["x"])
except ValueError as exc:
    assert "缺少必测" in str(exc)
else:
    raise AssertionError("an exemption cannot count as a pass")
try:
    unittest_count("Ran 2 tests in 0s\\nOK (skipped=1)\\n")
except ValueError as exc:
    assert "跳过" in str(exc)
else:
    raise AssertionError("partial skip")
""")
        self.lab.py("check_required.py")

    def test_workflow_order(self):
        yml=(self.lab.root/".github/workflows/ci-quality-gate.yml").read_text(encoding="utf-8")
        steps=["python-version-file:", "--python-plan", "hashFiles('uv.lock')",
               "ci_check.py --install", "--check-python","verify.py --list","--ready","--run"]
        offsets=[yml.index(s) for s in steps]
        self.assertEqual(offsets,sorted(offsets))
        self.assertNotIn("pip install pytest",yml)

    def test_ready_pytest_module(self):
        self.save("tests/test_one.py","def test_one(): pass\n")
        self.save("pytest.ini","[pytest]\nasyncio_mode=auto\n")
        self.lab.commit()
        self.lab.env.pop("PYTHONPATH",None)
        r=self.lab.cmd(sys.executable,"-S","-B","deploy/quality_gate.py","--stage","staging","--ready",ok=False)
        self.assertIn("pytest-asyncio",json.loads(r)["reason"])

    def test_dependency_commands(self):
        self.save("check_deps.py", """import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,'scripts')
import ci_check as ci
for mode, cmd in [('uv',['uv','pip','check','--python',sys.executable]),
                  ('requirements',[sys.executable,'-I','-m','pip','check'])]:
    with patch.object(ci.subprocess,'run') as call:
        call.return_value.returncode=1
        try:
            ci.check_dependencies(mode,sys.executable)
        except ValueError as exc:
            assert '依赖' in str(exc)
        else:
            raise AssertionError('missing dependency passed')
        assert call.call_args.args[0]==cmd and not call.call_args.kwargs.get('shell')
        call.return_value.returncode=0
        assert ci.check_dependencies(mode,sys.executable)==mode
with patch.object(ci.subprocess,'run') as call:
    assert ci.check_dependencies('none',sys.executable)=='not-installed'
    call.assert_not_called()
""")
        self.lab.py("check_deps.py")

    def test_dependency_scope(self):
        self.lab.env["AI_KIT_PYTHON_PREFIX"] = sys.prefix
        self.assertEqual(json.loads(self.ci("--check-python"))["dependency_check"], "not-installed")
        self.save("check_install.py", """import os,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,'scripts')
import ci_check as ci
root=Path.cwd()
os.environ.update(GITHUB_ENV='env.txt',GITHUB_PATH='path.txt',RUNNER_TEMP=str(root.parent))
for mode in ('uv','requirements'):
    def install(cmd,**kwargs):
        if mode=='uv':
            venv=Path(kwargs['env']['UV_PROJECT_ENVIRONMENT'])
            exe=venv/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
            exe.parent.mkdir()
            exe.touch()
    with patch.object(ci.subprocess,'run',side_effect=install), patch.object(ci,'check_dependencies',side_effect=ValueError('bad')) as check:
        try:
            ci.install_python(root,{'mode':mode,'commands':[['installer']]})
        except ValueError as exc:
            assert str(exc)=='bad'
        else:
            raise AssertionError('broken environment propagated')
        assert check.call_args.args[0]==mode
        target=Path(check.call_args.args[1])
        assert (target!=Path(sys.executable))==(mode=='uv')
        assert not Path('env.txt').exists() and not Path('path.txt').exists()
""")
        self.lab.py("check_install.py")

    native_id = ".:probe_audio.Audio.test_load"

    def probe(self, body="self.assertTrue(True)", timeout=10, module="."):
        name = module + ":" + self.native_id.split(":")[1]
        self.save("scripts/verification.json", {"python":{"native_tests":{name:timeout}}})
        self.save(module+"/native_checks/probe_audio.py",
                  "import unittest, os, time\nclass Audio(unittest.TestCase):\n def test_load(self):\n  "+body+"\n")

    def verify_native(self, *args, ok=True):
        return self.lab.py("scripts/verify.py", "--require-tests", *args, ok=ok)

    def test_native_success(self):
        self.probe("from pathlib import Path; Path('ran').touch()")
        plan=json.loads(self.lab.py("scripts/verify.py","--list"))
        self.assertEqual(plan[0]["timeout_seconds"],10)
        self.assertFalse((self.lab.root/"ran").exists())
        self.assertFalse(json.loads(self.lab.py("scripts/verify.py","--level","V0","--list")))
        out=self.verify_native()
        self.assertTrue((self.lab.root/"ran").exists())
        result=json.loads(out.split("AI_KIT_TEST_RESULT=")[1])
        self.assertEqual(result,{"passed":1,"failed":0,"ids":[self.native_id],"skipped_ids":[]})

    def test_native_module_and_filter(self):
        self.save("apps/api/pyproject.toml","")
        self.probe(module="apps/api")
        flags=["--level","V1","--module","apps/api","--case"]
        self.assertIn("apps/api:probe_audio.Audio.test_load",self.verify_native(*flags,"test_load"))
        self.verify_native(*flags,"no_match",ok=False)
        self.save("scripts/verification.json",{"python":{"native_tests":{self.native_id:10}}})
        self.assertIn("probe_audio.py",self.lab.py("scripts/verify.py","--list",ok=False))

    def test_native_fail_closed(self):
        for body,reason in [("os._exit(17)","17"),("os._exit(0)","统计"),
                            ("time.sleep(6)","超时"),("self.skipTest('unsupported')","跳过"),
                            ("import ctypes; ctypes.CDLL('absent_kit523_library')","失败")]:
            with self.subTest(reason=reason):
                self.probe(body,1 if reason=="超时" else 10)
                out=self.verify_native(ok=False)
                self.assertIn(self.native_id,out)
                self.assertIn(reason,out)
                self.assertNotIn("AI_KIT_TEST_RESULT=",out)

    def test_native_no_substitution(self):
        self.probe()
        self.save("native_checks/probe_audio.py",
                  "import unittest\nclass Audio(unittest.TestCase):\n def test_other(self): pass\n")
        self.assertIn(self.native_id,self.verify_native(ok=False))
        self.probe("self.skipTest('missing')")
        self.save("scripts/verification.json",{"python":{"native_tests":{self.native_id:10},
                   "allow_skipped":{self.native_id:"other OS"}}})
        self.assertIn("跳过",self.verify_native(ok=False))

    def test_native_config(self):
        self.probe()
        for case,seconds in [(self.native_id,False),(self.native_id,0),(self.native_id,301),
                             ("../x:probe_audio.Audio.test_load",2),(".:../evil",2),
                             (".:probe_audio.Audio.run",2),("unregistered:probe_audio.Audio.test_load",2)]:
            with self.subTest(case=case,seconds=seconds):
                self.save("scripts/verification.json",{"python":{"native_tests":{case:seconds}}})
                self.assertIn("native_tests",self.ci("--python-plan",ok=False))

    def test_native_tracking(self):
        self.lab.commit()
        self.probe()
        self.assertIn("native_checks/probe_audio.py",self.ci(ok=False))
        self.lab.commit()
        self.ci()

    def test_native_gate(self):
        self.probe()
        checks = {}
        for name in ("integration","compatibility","recovery"):
            self.save("special/"+name+".py", "import unittest\nclass Case(unittest.TestCase):\n def test_valid(self): pass\n")
            checks[name] = ["{python}","-B","-m","unittest","discover","-s","special","-p",name+".py"]
        self.save("deploy/config/quality.json",{"mode":"standard","minimum_risk":"L3","commands":checks})
        self.lab.commit()
        flags=("deploy/quality_gate.py","--stage","staging")
        self.assertEqual(json.loads(self.lab.py(*flags,"--ready"))["status"],"CONFIGURED")
        result=json.loads(self.lab.py(*flags,"--run"))
        self.assertEqual(result["checks"]["test"]["passed"],1)
        self.assertEqual(result["risk"],"L3")
        self.probe("os._exit(0)")
        self.lab.commit()
        self.assertIn("检查未通过 test",self.lab.py(*flags,"--run",ok=False))
        checks["test"]=["{python}","other.py"]
        self.save("deploy/config/quality.json",{"mode":"standard","minimum_risk":"L3","commands":checks})
        self.save("other.py","raise SystemExit(0)")
        self.lab.commit()
        for action in ("--ready","--run"):
            self.assertIn("native_tests",self.lab.py(*flags,action,ok=False))

    def test_native_must_execute(self):
        self.probe()
        for signature in ("async def test_load(self): pass", "def test_load(self): yield 1"):
            self.save("native_checks/probe_audio.py","import unittest\nclass Audio(unittest.TestCase):\n "+signature+"\n")
            self.assertIn(self.native_id,self.verify_native(ok=False))
        payload='AI_KIT_TEST_RESULT={"passed":1,"failed":0,"ids":["probe_audio.Audio.test_load"]}'
        self.probe("print("+repr(payload)+",flush=True); os._exit(0)")
        self.assertIn("统计",self.verify_native(ok=False))
        self.probe("print('do-not-forward'); self.fail('do-not-forward')")
        self.assertNotIn("do-not-forward",self.verify_native(ok=False))

    def test_native_mixed_v1(self):
        self.probe()
        self.save("tests/test_regular.py","import unittest\nclass Case(unittest.TestCase):\n def test_other(self): pass\n")
        for selector in (self.native_id, "probe_audio.Audio.test_load"):
            output=self.verify_native("--module",".","--level","V1","--case",selector)
            self.assertEqual(json.loads(output.split("AI_KIT_TEST_RESULT=")[1])["ids"],[self.native_id])
        result=json.loads(self.verify_native().split("AI_KIT_TEST_RESULT=")[1].splitlines()[0])
        self.assertEqual(result["passed"],2)

    def test_native_config_must_be_tracked(self):
        self.probe()
        self.save(".gitignore","scripts/verification.json\n")
        self.lab.commit()
        self.assertIn("scripts/verification.json",self.ci(ok=False))

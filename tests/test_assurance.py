"""Regression cases for the 5.1 audit, always inside disposable repositories."""
import json
import sys
import unittest
import test_governance as fixtures
from test_governance import KIT, save


class Assurance(unittest.TestCase):
    def setUp(self):
        self.lab = fixtures.Governance()
        self.addCleanup(self.lab.doCleanups)
        self.lab.setUp()
        self.lab.env.update(npm_config_offline="true", npm_config_audit="false",
                            npm_config_cache=str(self.lab.work/"npm"))
        self.g = self.lab
        self.root = self.g.root

    def verify(self, ok=False):
        return self.g.exec(sys.executable, "-B", "scripts/verify.py", "--require-tests", ok=ok)

    def test_auto_missing(self):
        self.g.file("apps/service/pyproject.toml", "[project]\nname='lab'\n")
        self.verify()

    def test_nested_failure(self):
        self.g.file("tests/test_ok.py", (self.root/"test_sample.py").read_text())
        self.g.file("tests/nested/test_bad.py",
                    "import unittest\nclass Case(unittest.TestCase):\n def test_bad(self): self.fail()\n")
        self.verify()
        self.g.file("tests/nested/__init__.py", "")
        self.verify()

    def test_empty_node(self):
        save(self.root/"package.json", {"private":True, "scripts":{"test":"node --test"}})
        self.verify()
        self.g.file("ok.test.js", "require('node:test')('one',()=>{})\n")
        self.verify(True)
        self.g.file("ok.test.js", "require('node:test').skip('one',()=>{})\n")
        self.verify()

    def test_extra_missing(self):
        self.g.exec("git", "tag", "v0.9.0")
        save(self.root/"scripts/verification.json", {"extra":{".":[
            {"kind":"test","command":["{python}","absent.py"]}]}})
        self.g.commit()
        self.assertIn("absent.py", self.g.tool("quality_gate","--stage","staging","--ready",ok=False)["reason"])

    def test_edited_block(self):
        a = self.root/"AGENTS.md"
        marker = "<!-- AI-KIT-HANDOVER-START -->"
        self.g.file("AGENTS.md", a.read_text(encoding="utf-8").replace(marker,marker+"\ncustom-inside")+"\ncustom-outside\n")
        before = a.read_bytes()
        args = [sys.executable,KIT/"manage_ai_kit.py","--upgrade"]
        self.g.exec(*args,"--dry-run")
        self.assertEqual(a.read_bytes(), before)
        self.g.exec(*args)
        self.assertEqual(a.read_bytes(), before)

    def test_visual_removed(self):
        self.g.file("src/Badge.kt", "@Composable fun Badge() = Unit")
        self.g.commit()
        self.g.exec("git","tag","v0.9.0")
        (self.root/"src/Badge.kt").unlink()
        self.g.commit()
        self.assertIn("visual",self.g.tool("quality_gate")["required"])

    def test_vue_ci(self):
        base = self.g.exec("git","rev-parse","HEAD").strip()
        self.g.file("ui/demo.vue","<script setup>\nconsole.log(123)\n</script>")
        self.g.exec("git","add",".")
        self.g.exec(sys.executable,".githooks/check.py","pre-commit",ok=False)
        self.g.commit()
        head = self.g.exec("git","rev-parse","HEAD").strip()
        self.g.exec(sys.executable,"scripts/ci_check.py","--base",base,"--head",head,ok=False)



    def test_strict_drift(self):
        old = self.g.cfg/"quality.json"
        original = (self.g.cfg/"quality.example.json").read_bytes()
        old.write_bytes(original)
        args = [sys.executable,KIT/"init_ai_kit.py","--stack","android","--theme","teal",
                "--profile","robot","--governance","strict","--all"]
        self.assertIn("治理降级", self.g.exec(*args, "--dry-run"))
        self.g.exec(*args)
        self.assertEqual(original, old.read_bytes())
        self.g.commit()
        self.g.exec("git","tag","v0.9.0")
        self.g.file("src/Logic.kt", "val x = 1")
        self.g.commit()
        report = self.g.tool("quality_gate","--stage","staging")
        self.assertEqual((report["status"],report["risk"],report["mode"]), ("BLOCKED","L3","strict"))
        self.assertIn("performance",report["required"])
        for flag in ("--ready","--run"):
            err = self.g.tool("quality_gate","--stage","staging",flag,ok=False)
            self.assertIn("治理降级",err["reason"])
        self.assertIn("治理降级",self.g.exec(sys.executable,KIT/"doctor_release.py","doctor","--strict",ok=False))

    def test_legacy_entry(self):
        self.g.file("scripts/verify.py","raise RuntimeError('should never execute')\n")
        report = self.g.tool("quality_gate","--stage","staging","--ready",ok=False)
        self.assertIn("verify.py", report["reason"])
        self.assertIn("不匹配",self.g.exec(sys.executable,KIT/"doctor_release.py","doctor","--strict",ok=False))

    def test_unverified_approval(self):
        self.g.approve(finalize=False)
        self.assertIn("审批摘要",self.g.tool("release_build",ok=False)["reason"])
        self.g.tool("quality_gate","--finalize",ok=False)
        self.assertFalse(self.g.dest.exists())

    def test_evidence_revision(self):
        self.g.approve()
        self.g.file(".ai-output/reviews/review.md","revision B")
        result = self.g.tool("release_build",ok=False)
        self.assertIn("审核证据发生变化",result["reason"])
        self.assertFalse(self.g.dest.exists())

    def fixed_gate(self, stamp, ok=True):
        # Only the clock is fixed. Exercise the generated CLI in a separate process.
        code = ("import sys; sys.path.insert(0, 'deploy'); import quality_gate as gate; "
                "stamp = sys.argv.pop(1); gate.moment = lambda: stamp; "
                "raise SystemExit(gate.main(gate.cli))")
        return json.loads(self.g.exec(sys.executable, "-B", "-c", code, stamp,
                                     "--stage", "staging", "--run", ok=ok))

    def test_gate_same_tick_preserves_report_and_logs(self):
        self.g.exec("git", "tag", "v0.9.0")
        self.g.file("feature.py", "n = 1")
        self.g.commit()
        stamp = "20261231T235959999999Z"
        first = self.fixed_gate(stamp)
        folder = self.g.out/"gates"
        original = {p: p.read_bytes() for p in folder.iterdir()}
        self.assertIn(folder/(first["id"] + ".test.log"), original)
        self.g.file("feature.py", "n = 2")
        self.g.commit()
        second = self.fixed_gate(stamp)
        self.assertGreater(second["id"], first["id"])
        self.assertRegex(second["id"], r"^VERIFY-\d{8}T\d{12}Z$")
        self.assertEqual(len(list(folder.glob("*.json"))), 2)
        for path, content in original.items():
            self.assertEqual(path.read_bytes(), content)
        self.g.approve(finalize=False)
        self.g.seal(second)

    def test_gate_concurrent_same_tick(self):
        import hashlib
        from concurrent.futures import ThreadPoolExecutor

        self.g.exec("git", "tag", "v0.9.0")
        # Neither gate can finish until both have started their test command.
        self.g.file("test_sample.py", """import os, time, unittest
from pathlib import Path

class Case(unittest.TestCase):
    def test_overlap(self):
        folder = Path('.ai-output')
        folder.mkdir(exist_ok=True)
        (folder / ('worker-' + str(os.getpid()))).touch()
        deadline = time.monotonic() + 20
        while len(list(folder.glob('worker-*'))) < 2:
            if time.monotonic() > deadline:
                self.fail('second gate did not start')
            time.sleep(0.05)
""")
        self.g.commit()
        with ThreadPoolExecutor(max_workers=2) as pool:
            reports = list(pool.map(self.fixed_gate, ["20261216T010203456789Z"] * 2))
        self.assertEqual(len({r["id"] for r in reports}), 2)
        folder = self.g.out/"gates"
        for report in reports:
            path = folder/(report["id"] + ".json")
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), report["staging_sha256"])
            log = path.with_suffix(".test.log")
            self.assertEqual(hashlib.sha256(log.read_bytes()).hexdigest(), report["checks"]["test"]["sha256"])

    def test_gate_preserves_orphan_log(self):
        self.g.exec("git", "tag", "v0.9.0")
        self.g.file("feature.py", "n = 1")
        self.g.commit()
        stamp = "20261216T010203456789Z"
        folder = self.g.out/"gates"
        orphan = folder/("VERIFY-" + stamp + ".test.log")
        self.g.file(orphan.relative_to(self.root), "prior evidence")
        report = self.fixed_gate(stamp)
        self.assertEqual(orphan.read_bytes(), b"prior evidence")
        self.assertGreater(report["id"], "VERIFY-" + stamp)

    def check_late_collision(self, suffix):
        self.g.exec("git", "tag", "v0.9.0")
        stamp = "20261216T010203456789Z"
        name = "VERIFY-" + stamp + suffix
        self.g.file("test_sample.py", f"""import unittest
from pathlib import Path

class Case(unittest.TestCase):
    def test_write_evidence(self):
        path = Path('.ai-output/gates') / '{name}'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'other writer')
""")
        self.g.commit()
        self.fixed_gate(stamp, ok=False)
        path = self.g.out/"gates"/name
        self.assertEqual(path.read_bytes(), b"other writer")
        return path.parent/("VERIFY-" + stamp + ".json")

    def test_gate_rejects_late_log_collision(self):
        report = self.check_late_collision(".test.log")
        self.assertEqual(json.loads(report.read_bytes())["status"], "FAIL")

    def test_gate_preserves_late_report(self):
        self.check_late_collision(".json")

    def test_gate_clock_rollback_blocks_older_approval(self):
        self.g.approve()
        first = self.g.staging
        path = self.g.out/"gates"/(first["id"] + ".json")
        before = path.read_bytes()
        self.g.file("uncommitted.py", "changed = True")
        self.fixed_gate("20000101T000000000000Z", ok=False)
        (self.root/"uncommitted.py").unlink()
        latest = max(path.parent.glob("VERIFY-*.json"))
        self.assertGreater(latest.name, path.name)
        self.assertEqual(json.loads(latest.read_bytes())["status"], "FAIL")
        self.assertEqual(path.read_bytes(), before)
        self.assertIn("更新的失败", self.g.tool("release_build", ok=False)["reason"])

    def test_staging_binding(self):
        first = self.g.integration()
        self.g.file("feature.py","n = 1")
        self.g.commit()
        self.g.approve(finalize=False)
        args = ["--finalize","--staging-id",first["id"],"--staging-sha256"]
        self.assertIn("摘要",self.g.tool("quality_gate",*args,"1"*64,ok=False)["reason"])
        self.assertIn("commit",self.g.tool("quality_gate",*args,first["staging_sha256"],ok=False)["reason"])

    def test_missing_staging_commands(self):
        self.g.tool("quality_gate","--stage","staging","--run",ok=False)
        self.g.approve(finalize=False)
        self.assertFalse(self.g.dest.exists())
        report = next((self.g.out/"gates").glob("*.json"))
        import hashlib
        error = self.g.tool("quality_gate","--finalize","--staging-id",report.stem,
                            "--staging-sha256",hashlib.sha256(report.read_bytes()).hexdigest(),ok=False)
        self.assertIn("集成记录未通过",error["reason"])

    def test_later_staging_failure(self):
        self.g.approve()
        self.g.file("uncommitted.py","changed = True")
        self.g.tool("quality_gate","--stage","staging","--run",ok=False)
        (self.root/"uncommitted.py").unlink()
        self.assertIn("更新的失败",self.g.tool("release_build",ok=False)["reason"])

    def test_required_ids(self):
        policy = {"mode":"standard","minimum_risk":"L0","commands":{},
                  "required_tests":[".:test_sample.Case.test_not_run"]}
        save(self.g.cfg/"quality.json",policy)
        self.g.commit()
        self.assertIn("缺少必测",self.g.tool("quality_gate","--stage","staging","--run",ok=False)["reason"])
        policy["required_tests"] = [".:test_sample.Case.test_case"]
        save(self.g.cfg/"quality.json",policy)
        self.g.commit()
        self.assertGreater(self.g.integration()["checks"]["test"]["passed"],0)

    def test_multiple_criteria(self):
        import hashlib
        first = self.g.integration()
        path = self.g.approve(finalize=False)
        form = json.loads(path.read_bytes())
        form["trace"].append(dict(form["trace"][0],test="TEST-2",acceptance="Response includes version"))
        save(path,form)
        args = ["--finalize","--staging-id",first["id"],"--staging-sha256",first["staging_sha256"]]
        self.assertIn("criterion",self.g.tool("quality_gate",*args,ok=False)["reason"])
        for i,row in enumerate(form["trace"]):
            row["criterion"]="AC-"+str(i)
        save(path,form)
        self.g.seal(first)
        self.g.tool("release_build")
        manifest = self.g.dest/"manifest.json"
        metadata = json.loads(manifest.read_bytes())
        report = self.g.work/"simulated-report.json"
        checksum = hashlib.sha256(manifest.read_bytes()).hexdigest()
        save(report, dict(stage="production",commit=metadata["commit"],deployment_id="DEPLOY-LAB",
                          status="PASS",checks=["http"],action="verify",product="demo",version="1.0.0",
                          verification=metadata["verification"],manifest_sha256=checksum))
        record = self.g.work/"simulated-signoff.json"
        single = {"status":"PASS","evidence":"simulated fixture"}
        note = dict(accepted_by="lab",date="2026-12-16",deployment_id="DEPLOY-LAB",
                    manifest_sha256=checksum,results={"REQ-1":single})
        args = ["--release",self.g.dest,"--report",report,"--record",record]
        save(record,note)
        self.assertIn("验收条件",self.g.tool("acceptance",*args,ok=False)["reason"])
        note["results"] = {"AC-0":single,"AC-1":dict(single,status="NOT_RUN")}
        save(record,note)
        self.g.tool("acceptance",*args,ok=False)
        note["results"]["AC-1"]["status"]="PASS"
        save(record,note)
        self.assertEqual("ACCEPTED",self.g.tool("acceptance",*args)["status"])


    def test_partial_and_unknown_result(self):
        for command in (["{python}", "scripts/verify.py", "--level", "V1", "--case", "test_case",
                         "--module", ".", "--require-tests"], ["{python}", "-m", "unittest", "test_sample"]):
            save(self.g.cfg/"quality.json", {"mode":"standard","minimum_risk":"L0","commands":{"test":command}})
            self.g.commit()
            error = self.g.tool("quality_gate","--stage","staging","--run",ok=False)
            self.assertRegex(error["reason"], "完整验证|AI_KIT_TEST_RESULT")

    def test_approval_pin_change(self):
        approved = self.g.approve()
        row = json.loads(approved.read_bytes())
        row["reviewer"] = "different-reviewer"
        save(approved,row)
        self.assertIn("审批摘要",self.g.tool("release_build",ok=False)["reason"])

    def test_sync_gap(self):
        self.g.exec(sys.executable,KIT/"install_global_codex.py")
        target = self.g.work/"other"
        init = [sys.executable,KIT/"init_ai_kit.py","--project-root",target,"--all","--stack","android","--theme","teal"]
        self.g.exec(*init)
        sync = [sys.executable,KIT/"sync_ai_rules.py","--project-root",target,"--targets","claude"]
        self.assertIn("未分发",self.g.exec(*sync,"--dry-run"))
        self.g.exec(*init,"--skill-policy","local")
        self.g.exec(*sync)
        self.assertEqual(len(list((target/".claude/commands").glob("*.md"))),23)

    def test_counts_and_elf(self):
        self.g.file("deploy/count_probe.py", """from unittest.mock import patch
from pathlib import Path
import subprocess
import json
from test_counts import junit, console
import release_build
from kit_core import sha
xml = Path('.ai-output/check.xml')
xml.parent.mkdir(exist_ok=True)
xml.write_text('<testsuite><testcase classname="a" name="ok"/><testcase name="b"><skipped/></testcase></testsuite>')
assert junit([xml])['ids']==['a.ok']
xml.write_text('<testsuite><testcase name="b"><skipped/></testcase></testsuite>')
try:
    junit([xml])
except ValueError:
    pass
else:
    raise AssertionError('all skipped')
assert console("Tests: 2 skipped, 10 passed, 12 total")["passed"] == 10
assert console("test result: ok. 2 passed")["passed"] == 2
assert console("Tests  3 passed (3)")["passed"] == 3
gate = dict(required=['firmware-budget'],checks={'firmware-budget':{}})
folder = xml.parent.resolve()
elf = folder/'fw.elf'
elf.write_bytes(b'lab')
collected = {'fw.elf':{'sha256':sha(elf)}}
result = subprocess.CompletedProcess([],0,json.dumps(dict(status='PASS',sha256=sha(elf))))
with patch.object(release_build,'execute',return_value=result):
    release_build.final_budget(gate,folder,collected)
    assert gate['checks']['firmware-budget']['final']['file']=='fw.elf'
    collected['fw.elf']['sha256']='0'*64
    try:
        release_build.final_budget(gate,folder,collected)
    except ValueError:
        pass
    else:
        raise AssertionError('expected digest mismatch')
""")
        self.g.exec(sys.executable, "-B", "deploy/count_probe.py")

    def test_lock_recheck(self):
        self.g.file("deploy/lock_probe.py", """from pathlib import Path
from unittest.mock import patch
import site_install
from kit_core import save
root = Path('.ai-output/lab-site').resolve()
root.mkdir(parents=True)
marker = root/'.ai-kit-site.json'
save(marker,dict(product='demo',format=1))
open_file = Path.open
def interleaved(path,*args,**kw):
    if path.name == '.deploy.lock':
        save(marker,dict(product='changed',format=1))
    return open_file(path,*args,**kw)
with patch.object(Path,'open',interleaved):
    try:
        site_install.install_local('install',dict(root=str(root),type='files',product='demo'),None,{},True,None)
    except ValueError as exc:
        assert '站点已变化' in str(exc)
    else:
        raise AssertionError('expected lock recheck')
assert not (root/'.deploy.lock').exists()
assert not (root/'history').exists()
""")
        self.g.exec(sys.executable, "-B", "deploy/lock_probe.py")

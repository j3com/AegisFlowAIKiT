"""Release 5.4.2. Generated-project checks, no live deployment."""
import hashlib
import sys
import unittest

import test_governance as fixtures


class Validation(unittest.TestCase):
    def setUp(self):
        self.g = fixtures.Governance()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()

    def probe(self, code):
        self.g.exec(sys.executable, "-B", "-c", "import sys; sys.path.insert(0,'deploy')\n" + code)

    def test_evidence_guard_drafts(self):
        g = self.g

        def proof(name, body):
            g.file(name, body)
            return dict(file=name, sha256=hashlib.sha256((g.root/name).read_bytes()).hexdigest())

        def prepare(reason):
            g.commit()
            head = g.exec("git", "rev-parse", "HEAD").strip()
            result = g.tool("quality_gate", "--stage", "production", "--prepare", ok=not reason)
            self.assertEqual((g.out/"approvals"/(head+".json")).is_file(), not reason)
            if reason:
                self.assertIn(reason, result["reason"])

        item = dict(state="closed", id="FIX-1", owner="author", test="TEST-4", symptom="error",
                    before=proof("before.txt", "test_case FAIL"), cause="data", prevention="test",
                    rollback="restore", result="PASS", reviewer="qa", review=proof("review.txt", "seen"))
        for verdict in ("PASS", "NOT PASS", "PASS=0", "PASS\ntest_case NOT TESTED",
                        "PASS，结果作废。", "PASS，实际没有通过。"):
            with self.subTest(verdict=verdict):
                after = proof("after.txt", "test_case "+verdict)
                fixtures.save(g.root/"IMPROVEMENTS.json", [dict(item, after=after)])
                prepare(None if verdict == "PASS" else "feedback_regression")
        fixtures.save(g.root/"IMPROVEMENTS.json", [])
        for tests in (["TEST-4"], [], {"TEST-4": False}, ["TEST-4", "TEST-4"]):
            with self.subTest(tests=tests):
                event = dict(id="B1", kind="build", tests=tests, owner="qa", revision="fixture",
                             version="1.0.0", proof=proof("build.txt", "build record"))
                fixtures.save(g.root/"LIFECYCLE.json", dict(version="1.0.0", revision="fixture", events=[event]))
                prepare(None if tests == ["TEST-4"] else "event_scope")

    def test_evolution_pilot(self):
        # Two disposable releases, loopback HTTP, no archives or external services.
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        import json

        g = self.g
        site = g.work/"site"
        active = site/"current"
        observed = []

        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                version = json.loads((active/"manifest.json").read_bytes())["version"]
                observed.append(version)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ready" if version == "1.0.0" else b"degraded")

        base = g.exec("git", "rev-parse", "HEAD").strip()
        g.file("make.py", (g.root/"make.py").read_text("utf8")+"\n# TASK-3 test build\n")
        g.exec("git", "commit", "-qam", "fix: TASK-3 exercise deployment")
        head = g.exec("git", "rev-parse", "HEAD").strip()
        g.exec(sys.executable, "-B", "scripts/ci_check.py", "--base", base, "--head", head)
        g.out.mkdir(exist_ok=True)
        fixtures.save(g.out/"trace-input.json", dict(vcs="git", check=True, version="1.0.0"))
        trace = json.loads(g.exec(sys.executable, "-B", "scripts/lifecycle.py", "trace",
                                  "--input", ".ai-output/trace-input.json"))
        self.assertEqual(trace["matrix"]["TEST-4"]["commits"][0]["revision"], head)
        g.approve()
        first = g.tool("release_build")
        pin = first["manifest_sha256"]
        self.assertEqual(first["gate"], "PASS")
        with ThreadingHTTPServer(("127.0.0.1", 0), Endpoint) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                settings = dict(product="demo", root=str(site), type="files", stage="production",
                                checks=[dict(type="http", url=f"http://127.0.0.1:{server.server_port}/",
                                             contains="ready")])
                config = g.work/"pilot.json"
                fixtures.save(config, dict(environments=dict(lab=settings)))
                args = ["--config", config, "--env", "lab", "--apply", "--confirm", "lab", "--local-only"]
                dep = g.tool("deploy", *args, "--release", g.dest, "--manifest-sha256", pin)
                self.assertEqual(dep["field_acceptance"], "NOT_RUN")
                record = g.work/"signoff.json"
                note = dict(deployment_id=dep["deployment_id"], manifest_sha256=pin,
                            accepted_by="lab", date="2026-12-21",
                            results={"REQ-1":dict(status="NOT_RUN", evidence="loopback fixture")})
                sign = ["--release", g.dest, "--report", dep["report"], "--record", record]
                fixtures.save(record, note)
                g.tool("acceptance", *sign, ok=False)
                note["results"]["REQ-1"]["status"] = "PASS"
                fixtures.save(record, note)
                self.assertEqual(g.tool("acceptance", *sign)["status"], "ACCEPTED")

                g.file("VERSION", "1.0.1")
                g.file("ROADMAP.md", (g.root/"ROADMAP.md").read_text("utf8").replace("|1.0.0|", "|1.0.1|"))
                fixtures.save(g.cfg/"trace.json", dict(g.registration, version="1.0.1"))
                quality = json.loads((g.cfg/"quality.json").read_bytes())
                quality["commands"]["compatibility"] = [
                    "{python}", "-c", "from pathlib import Path;assert Path('VERSION').read_text()=='1.0.1'"]
                fixtures.save(g.cfg/"quality.json", quality)
                g.commit()
                g.approve()
                second = g.tool("release_build")
                reports = set((g.out/"reports").glob("*.json"))
                g.tool("deploy", *args, "--release", second["release"],
                       "--manifest-sha256", second["manifest_sha256"], ok=False)
                failed, = set((g.out/"reports").glob("*.json")) - reports
                report = json.loads(failed.read_bytes())
                self.assertEqual((report["status"], report["recovery"], report["restored_version"]),
                                 ("FAIL", "RESTORED", "1.0.0"))
                self.assertEqual(observed, ["1.0.0", "1.0.1", "1.0.0"])
                self.assertEqual(hashlib.sha256((active/"manifest.json").read_bytes()).hexdigest(), pin)
            finally:
                server.shutdown()
                thread.join()

    def test_stage_receipt_drafts(self):
        g = self.g
        g.file("build.txt", "fixture")
        proof = dict(file="build.txt", sha256=hashlib.sha256((g.root/"build.txt").read_bytes()).hexdigest())
        for fields in (dict(result="FAIL"), dict(purpose="planned"), dict(purpose="completed", result="PASS")):
            with self.subTest(fields=fields):
                event = dict(id="B", kind="build", tests=["TEST-4"], owner="qa", revision="fixture",
                             version="1.0.0", proof=proof, **fields)
                fixtures.save(g.root/"LIFECYCLE.json", dict(version="1.0.0", revision="fixture", events=[event]))
                g.commit()
                head = g.exec("git", "rev-parse", "HEAD").strip()
                ok = fields.get("result") == "PASS"
                result = g.tool("quality_gate", "--stage", "production", "--prepare", ok=ok)
                self.assertEqual((g.out/"approvals"/(head+".json")).exists(), ok)
                if not ok:
                    self.assertIn("stage_receipt", result["reason"])

    def test_signoff_negations(self):
        self.probe("""
from acceptance import validate_results
def check(text):
    return validate_results(dict(accepted_by="lab", date="2026-12-18",
        results={"A":dict(status="PASS", evidence="LAB-1"), "B":dict(status="PASS", evidence=text)}), {"A","B"})
for word in ("NOT PASS", "not  OK", "Not_pass", "NOT-PASSED", "PASS=0", "pass: 00", "验收不通过",
             "0 passed", "0 tests passed", "通过 0 项", "通过0次", "0 项通过", "0 passed, 1 failed",
             "PASS 0", "passed 0/10", "PASS 0/10", "通过项数为零", "0/10 已通过", "FAIL-ERROR-42",
             "LAB-0 FAIL", "LAB-0 FAILED", "LAB-0 ERROR", "LAB-0 ERROR: 1", "QA-00 ERROR",
             "0/10 passed", "0/1 通过", "通过率为0%", "没有通过", "验收未能通过", "0 passed 0 failed",
             "PASS=0 failures", "10 errors", "ERROR=0.5", "ERROR", "错误", "通过数为零", "0 次通过", "无阻塞，ERROR", "通过=0，失败=0"):
    try:
        check(word)
    except ValueError:
        continue
    raise AssertionError(word)
for proof in ("LAB-1 0 次失败", "LAB-2 无阻塞", "PASS=10", "PASS=01", "10 次通过", "LAB-ERROR42", "PASSAGE-0",
              "10 passed 0 failures", "PASS 10/10", "10/10 已通过", "10 次通过 0 次失败", "10 项通过 0 项失败", "全部通过 0 次失败", "失败 0 通过 10",
              "FAILED=0 PASS=10", "ERROR=0 PASS=10", "失败=0 通过=10", "LAB-0 PASS", "LAB-0 通过",
              "LAB-ERROR-42", "FAILED=0", "0 failed", "ERROR=0", "0 errors", "10 tests passed, 0 failures"):
    assert check(proof)
""")

    def test_signoff_rate_counts(self):
        self.probe(r"""
from acceptance import validate_results
def accepted(text):
    record = dict(accepted_by="lab", date="2026-12-18",
                  results={"A": dict(status="PASS", evidence="LAB-1"), "B": dict(status="PASS", evidence=text)})
    try:
        return validate_results(record, {"A", "B"})
    except ValueError as exc:
        assert "通过结论与证据冲突 B" in str(exc), exc
        return False

reject = ("1 失败 0 个用例通过", "1 次失败 0 项通过", "1 失败 0% 已通过", "1 失败 0/10 通过",
          "1失败 0通过", "1失败0通过", "0 次失败 0 项通过", "10个用例通过 1个用例失败",
          "0 test cases passed", "0% test cases passed", "0% of test cases passed",
          "10 通过, 1 失败", "1 失败; 0 通过", "0 通过，0 失败", "10 失败；0 通过",
          "0% of tests passed", "0 cases passed", "Passed 0 Failed 10", "Passed 0\nFailed 10",
          "Failed 10 Passed 0", "Passed 10 Failed 1", "Failed 0 Passed 0", "1 失败 0 通过",
          "1 失败\n0 通过", "通过 0 失败 10", "失败 1 通过 0", "10 通过 1 失败",
          "1 failed\n0 passed", "0 passed 10 failed", "NOT Passed 10 Failed 0",
          "0% passed", "0% tests passed", "0.00 % passed", "0% 通过", "0％已通过",
          "PASS rate=0%", "Pass rate: 0.0%", "Pass rate 0%", "0 个用例通过", "0 项测试用例已通过",
          "Passed 0, Failed 0", "Passed 10, Failed 1", "Passed 10, Failed 0.5",
          "1 failed 0 passed", "0 passed 0 failed", "LAB-0 FAILED", "LAB-0 FAIL")
accept = ("0 失败 10 个用例通过", "0 次失败 10 项通过", "0 失败 100% 已通过", "0 失败 10/10 通过",
          "0失败 10通过", "0失败10通过", "10个用例通过 0个用例失败",
          "10 cases passed 0 cases failed", "10 test cases passed 0 test cases failed",
          "10 通过, 0 失败", "0 失败; 10 通过", "10 通过，0 失败", "0 失败；10 通过",
          "100% of tests passed", "10 cases passed", "Passed 10 Failed 0", "Failed 0 Passed 10",
          "Passed 10\nFailed 0", "Failed 0\nPassed 10", "10 passed\n0 failed", "0 failed 10 passed",
          "0 失败 10 通过", "通过 10 失败 0", "10 通过 0 失败", "失败 0\n通过 10",
          "Passed 10, Failed 0", "Failed 0, Passed 10", "10 passed 0 failed",
          "10% passed", "100% tests passed", "0.5% passed", "PASS rate=0.1%", "PASS rate=100%",
          "10% 通过", "50.0％已通过", "10 个用例通过", "LAB-0 PASS", "LAB-0 通过")
wrong = [text for text in reject if accepted(text)] + [text for text in accept if not accepted(text)]
assert not wrong, wrong
""")

    def test_test_result_duplicate_keys(self):
        self.probe(r"""
from test_counts import PREFIX, summary
for row in ('"failed":1,"failed":0', '"failed":0,"failed":1', '"failed":0,"failed":0',
            '"failed":1,"fail\u0065d":0', '"failed":0,"ids":[],"ids":["A"]',
            '"failed":0,"extra":[{"a":1,"a":1}]'):
    try:
        summary(PREFIX+'{"passed":1,'+row+'}')
    except ValueError as exc:
        assert "重复字段" in str(exc), exc
        continue
    raise AssertionError(row)
assert summary(PREFIX+'{"passed":1,"failed":0,"ids":["A"]}')["ids"] == ["A"]
""")

    def test_conflicting_signoff(self):
        self.probe("""
from acceptance import validate_results
def check(status, evidence):
    return validate_results(dict(accepted_by="lab", date="2026-12-18",
        results={"AC-1":dict(status=status, evidence=evidence)}), {"AC-1"})
for word in ("BLOCKED","SKIPPED","NOT_APPLICABLE","待执行","阻塞，未登录","未完成","不适用",
             "无阻塞，未执行","无阻塞，阻塞","无阻塞，BLOCKED","10 次阻塞","阻塞0.5%"):
    try:
        check("PASS", word)
    except ValueError:
        continue
    raise AssertionError(word)
for status in ("BLOCKED","SKIPPED","NOT_APPLICABLE","NOT_RUN","FAIL"):
    assert not check(status,"test only")
for proof in ("LAB-1 0 次失败","LAB-1 全部通过，无阻塞","阻塞次数为零，0 次阻塞","LAB-1 无阻塞项。"):
    assert check("PASS",proof)
""")

    def test_junit_skips(self):
        self.probe("""
from pathlib import Path
from unittest.mock import patch
import subprocess
from test_counts import run_test, validate
root = Path.cwd()
def fake(cmd, **kwargs):
    if cmd[0]=="ctest":
        f = Path(cmd[cmd.index("--output-junit")+1])
    else:
        f = root/("test-results" if "gradle" in cmd[0] else "surefire-reports")/"TEST-lab.xml"
        f.parent.mkdir(exist_ok=True)
    f.write_text('<testsuite><testcase name="a"/><testcase name="b" status="disabled"/><testcase name="c"><skipped/></testcase><testcase name="d" status="skipped"/></testsuite>')
    import os,time
    os.utime(f,(time.time()+1,)*2)
    return subprocess.CompletedProcess(cmd,0,"","")
with patch.object(subprocess,"run",fake):
    for tool in ("ctest","./gradlew","mvn"):
        data=run_test(root,[tool],tool)
        assert data["passed"]==1 and data["skipped_ids"]==["b","c","d"], data
        try:
            validate(data,["b"])
        except ValueError:
            continue
        raise AssertionError("disabled requirement passed")
with patch.object(subprocess,"run",return_value=subprocess.CompletedProcess([],0,
        '{"Package":"pkg","Test":"A","Action":"pass"}\\n{"Package":"pkg","Test":"B","Action":"skip"}',"")):
    assert run_test(root,["go","test"],"go")["skipped_ids"]==["pkg.B"]
""")

    def test_cmake_config(self):
        self.probe("""
import importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('v','scripts/verify.py')
v=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
p=Path.cwd()
(p/'CMakeLists.txt').write_text('project(lab)')
for name in ('Debug','RelWithDebInfo'):
    if name!='Debug':
        (p/'scripts/verification.json').write_text('{"cmake_config":"RelWithDebInfo"}')
    jobs={kind:cmd for kind,cmd in v.entries(p,p,'embedded') if cmd[0] in ('cmake','ctest')}
    assert jobs['build'][-2:]==['--config',name]
    assert jobs['test'][-2:]==['-C',name]
    assert '--no-tests=error' in jobs['test']
    list(v.jobs(p,'embedded'))
(p/'scripts/verification.json').write_text('{"cmake_config":"--help"}')
try:
    list(v.jobs(p))
except ValueError:
    pass
else:
    raise AssertionError("invalid configuration")
""")

    def test_committed_lifecycle_deletion(self):
        g = self.g
        args = ("quality_gate", "--stage", "production", "--prepare")
        self.assertEqual(g.tool(*args)["status"], "DRAFT")
        for name, value in (("IMPROVEMENTS.json", []),
                            ("LIFECYCLE.json", dict(version="1.0.0", revision="fixture", events=[]))):
            path = g.root / name
            fixtures.save(path, value)
            g.commit()
            if name == "IMPROVEMENTS.json":
                self.assertEqual(g.tool(*args)["status"], "DRAFT")
            else:
                self.assertIn("release_history", g.tool(*args, ok=False)["reason"])
            for staged in (False, True):
                # Drafts are keyed by commit. Give each deletion its own approval path.
                g.file("trial.txt", f"{name} staged={staged}")
                g.commit()
                head = g.exec("git", "rev-parse", "HEAD").strip()
                path.unlink()
                if staged:
                    g.exec("git", "add", "--", name)
                with self.subTest(name=name, staged=staged):
                    reason = g.tool(*args, ok=False)["reason"]
                    self.assertIn(name, reason)
                    self.assertFalse((g.out / "approvals" / (head + ".json")).exists())
                g.exec("git", "restore", "--source=HEAD", "--staged", "--worktree", "--", name)

    def test_trace_preflight(self):
        g=self.g
        g.exec("git","tag","v0.9.0")
        g.file("VERSION","1.0.1")
        g.commit()
        args=("quality_gate","--stage","staging","--ready")
        self.assertIn("追溯",g.tool(*args,ok=False)["reason"])
        self.assertFalse(g.out.exists())
        g.registration["version"]="1.0.1"
        fixtures.save(g.cfg/"trace.json",g.registration)
        g.commit()
        g.file("notes.md","review")
        g.commit()
        self.assertEqual(g.tool(*args,"--base","HEAD~1")["status"],"CONFIGURED")

    def test_tag_preflight(self):
        g=self.g
        args=(sys.executable,fixtures.KIT/"doctor_release.py","release","--tag")
        head=g.exec("git","rev-parse","HEAD")
        for flags in (("--dry-run",),()):
            self.assertIn("trace.json",g.exec(*args,*flags,ok=False))
            self.assertEqual(head,g.exec("git","rev-parse","HEAD"))
            self.assertFalse(g.exec("git","status","--porcelain"))
            self.assertFalse(g.out.exists())
        self.assertIn("trace.json",g.exec(*args[:-1],"--dry-run"))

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

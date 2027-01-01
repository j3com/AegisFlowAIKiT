"""Project iteration, with real project files and no external services."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from kit_sandbox import git_test_env, workspace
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

    def git(self, *args):
        # Pin even init to workspace(self). Never discover a parent checkout.
        root = self.root
        repo = root / ".git"
        if (str(root) != os.getenv("AI_KIT_TEST_ROOT") or root.resolve(strict=True) != root
                or root.parent != Path(tempfile.gettempdir()).resolve() or not root.name.startswith("aegis-test-")
                or repo.is_symlink() or repo.resolve() != repo or (repo.exists() and not repo.is_dir())):
            raise ValueError("expected disposable Git workspace")
        return subprocess.check_output(
            ["git", "--git-dir", str(repo), "--work-tree", str(root),
             "-c", "user.name=Lab", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false",
             "-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false", *args],
            cwd=root, env=git_test_env(), stdin=subprocess.DEVNULL, timeout=20)

    def test_git_isolation(self):
        from unittest.mock import patch

        # Create both synthetic repositories before injecting any locator.
        self.checkout()
        outer = self.root
        locators = dict(GIT_DIR=str(outer/".git"), GIT_WORK_TREE=str(outer),
                        GIT_INDEX_FILE=str(outer/".git/index"))

        def snapshot():
            return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in outer.rglob("*") if p.is_file()}

        before = snapshot()
        original = dict(os.environ)
        inner = Cycle()
        try:
            root = inner.root = workspace(inner)
            inner.git("init", "-q")
            for mask in range(8):
                injected = {k: v for i, (k, v) in enumerate(locators.items()) if mask & (1 << i)}
                with self.subTest(mask=mask), patch.dict(os.environ, injected):
                    for query, expected in [(("--absolute-git-dir",), root/".git"),
                                            (("--show-toplevel",), root),
                                            (("--git-path", "index"), root/".git/index")]:
                        path = inner.git("rev-parse", *query).decode("utf8").strip()
                        self.assertEqual((root/path).resolve(), expected)
        finally:
            inner.doCleanups()
        self.assertEqual(snapshot(), before)
        self.assertEqual(dict(os.environ), original)

    def test_git_before_init(self):
        from unittest.mock import patch

        inherited = dict(GIT_DIR="other", GIT_WORK_TREE="other", GIT_INDEX_FILE="other",
                         GIT_COMMON_DIR="other", GIT_OBJECT_DIRECTORY="other", GIT_TEMPLATE_DIR="other",
                         GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.worktree", GIT_CONFIG_VALUE_0="other",
                         GIT_CONFIG_GLOBAL="other", GIT_CONFIG_NOSYSTEM="0", GIT_CONFIG_PARAMETERS="other")
        with patch.dict(os.environ, inherited), patch.object(subprocess, "check_output") as capture:
            parent = dict(os.environ)
            for args in [("init", "-q"), ("add", "."), ("commit", "-qm", "test"), ("mv", "a", "b")]:
                self.git(*args)
                child = capture.call_args.kwargs
                self.assertEqual(child["cwd"], self.root)
                env = child["env"]
                self.assertEqual({k: env[k] for k in inherited if k in env},
                                 dict(GIT_CONFIG_COUNT="0", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"))
            self.assertEqual(dict(os.environ), parent)
            with patch.dict(os.environ, AI_KIT_TEST_ROOT="other"), self.assertRaises(ValueError):
                self.git("init")
            self.assertEqual(capture.call_count, 4)

    def test_git_runner_environment(self):
        import run_without_archives as runner
        from unittest.mock import patch

        def inspect(*args):
            self.assertNotIn("GIT_DIR", os.environ)
            self.assertNotIn("GIT_CONFIG_KEY_0", os.environ)
            self.assertEqual(os.environ["GIT_CONFIG_COUNT"], "0")
            self.assertNotEqual(os.environ["CODEX_HOME"], parent["CODEX_HOME"])
            raise RuntimeError("stop before discovery")

        with patch.dict(os.environ, GIT_DIR="other", GIT_CONFIG_KEY_0="core.worktree"), \
                patch.object(unittest.defaultTestLoader, "discover", side_effect=inspect):
            parent = dict(os.environ)
            with self.assertRaisesRegex(RuntimeError, "stop before discovery"):
                runner.main()
            self.assertEqual(dict(os.environ), parent)

    def checkout(self):
        self.write(".gitignore", "input.json\nstart.json\nafter.txt\nreview.txt\n")
        self.write("protocols/item.py", "v=1")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.write("main.py", "value=2")

    def checked(self, since=None, compare=None, **extra):
        return lc.cycle(self.root, dict(self.data, **extra), since, compare, check_git=True)

    def test_git_omissions(self):
        self.checkout()
        pin = self.checked()["fingerprint"]
        self.assertTrue(self.checked(pin, same_session=True)["unchanged"])
        self.write("protocols/item.py", "v=2")
        for stage in ("unstaged", "staged", "new"):
            if stage == "staged":
                self.git("add", "protocols/item.py")
            if stage == "new":
                self.git("restore", "--staged", "--worktree", "protocols/item.py")
                self.write("production/new.py", "new")
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "cycle_git_incomplete"):
                self.checked(pin, same_session=True)
            self.assertTrue(self.cycle(self.cycle()["fingerprint"], same_session=True)["unchanged"])

    def test_git_risk(self):
        self.write("peer.py", "original")
        self.write("peer_test.py", "def test_peer(): pass")
        self.write("ROADMAP.md", (self.root/"ROADMAP.md").read_text("utf8") +
                   "|1.0.0|REQ-2|TASK-1|verified|peer|peer.py|TEST-2|peer_test.py#test_peer|\n")
        self.checkout()
        pin = self.checked()["fingerprint"]
        self.write("peer.py", "other")
        self.assertEqual(self.checked(files=["main.py", "peer.py"])["cases"], 2)
        self.write("protocols/item.py", "v=2")
        names = ["main.py", "peer.py", "protocols/item.py"]
        self.assertEqual(self.checked(files=names)["risk"], "L3")
        self.write("production/new.py", "v=1")
        r = self.checked(pin, same_session=True, files=names+["production/new.py"])
        self.assertEqual((r["risk"], r["reading"]["mode"], r["git_paths"]), ("L4", "full", 4))
        self.assertNotIn("unchanged", r)

    def test_git_removed(self):
        self.checkout()
        self.git("mv", "main.py", "renamed.py")
        with self.assertRaisesRegex(ValueError, "cycle_git_removed"):
            self.checked(files=["main.py", "renamed.py"])
        self.git("mv", "renamed.py", "main.py")
        (self.root/"test.py").unlink()
        with self.assertRaisesRegex(ValueError, "cycle_git_removed"):
            self.checked()

    def test_git_root(self):
        from templates import portfolio
        from unittest.mock import patch
        with self.assertRaisesRegex(ValueError, "cycle_git_"):
            self.checked()
        self.git("init", "-q")
        with self.assertRaisesRegex(ValueError, "cycle_git_"):
            self.checked()
        self.checkout()
        with self.assertRaisesRegex(ValueError, "cycle_git_root"):
            portfolio.cycle_git_scope(self.root/"protocols", [])
        for bad in ("UU main.py\0", "AA main.py\0", " T main.py\0", " M main.py"):
            with patch.object(portfolio, "call", side_effect=["\n"+"a"*40+"\n", bad]):
                with self.assertRaisesRegex(ValueError, "cycle_git_status"):
                    self.checked()

    def test_git_drift(self):
        from templates import portfolio
        from unittest.mock import patch
        self.checkout()
        original = portfolio.cycle_git_scope
        observed = original(self.root, ["main.py"])
        for drift in (("b"*40, *observed[1:]), (observed[0], "c"*64, 1)):
            with patch.object(portfolio, "cycle_git_scope", side_effect=[observed, drift]):
                with self.assertRaisesRegex(ValueError, "cycle_git_drift"):
                    self.checked()

    def test_git_compare(self):
        self.checkout()
        self.write(self.log, [self.item])
        r = self.checked()
        self.pin = r["fingerprint"]
        self.write("start.json", r)
        with self.assertRaisesRegex(ValueError, "cycle_scope"):
            self.compare()
        self.write("main.py", "value=3")
        self.finish()
        self.assertEqual(self.checked(self.pin, "start.json", choice="first")["next_step"], "full_gate")
        self.write("production/extra.py", "extra")
        with self.assertRaisesRegex(ValueError, "cycle_git_incomplete"):
            self.checked(self.pin, "start.json", choice="first")
        with self.assertRaisesRegex(ValueError, "cycle_scope"):
            self.checked(self.pin, "start.json", choice="first", files=["main.py", "production/extra.py"])

    def test_git_cli(self):
        self.checkout()
        self.write("input.json", self.data)
        index = self.root/".git/index"
        before = index.read_bytes(), index.stat().st_mtime_ns
        p = self.invoke("--check-git")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual(json.loads(p.stdout)["git_paths"], 1)
        self.assertEqual(before, (index.read_bytes(), index.stat().st_mtime_ns))
        self.assertEqual((self.root/"main.py").read_bytes(), b"value=2")
        self.write("private.py", "untouched")
        p = self.invoke("--check-git")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout), dict(status="FAIL", reason="cycle_git_incomplete"))

    def test_feedback_ready(self):
        self.start()
        self.assertEqual(self.start_report["comparison_start"], "ready")
        self.write("unmapped.py", "other")
        self.assertEqual(self.cycle(files=["main.py", "unmapped.py"])["comparison_start"], "multiple")
        self.write("TASK_INDEX.md", "|Task|Status|Note|\n|---|---|---|\n|TASK-1|blocked|resume_when: ready|")
        self.assertEqual(self.cycle()["comparison_start"], "blocked")
        self.write("TASK_INDEX.md", "|Task|Status|\n|---|---|\n|TASK-1|active|")
        self.write(self.log, [])
        self.signal([dict(kind="test", priority="P0")])
        self.assertEqual(self.cycle()["comparison_start"], "no_target")
        (self.root/self.signals).unlink()
        self.write(self.log, [dict(self.item, before=self.write("bad", "FIX-1 run1\ntest_ok PASS"))])
        self.assertEqual(self.cycle()["comparison_start"], "invalid_before")
        self.start()
        self.assertEqual(self.compare(), "reproduce")
        self.write(self.log, [self.item, dict(self.item, run_id="run2", id="FIX-2")])
        r = self.cycle()
        self.assertIsNone(r["snapshot"]["target"])
        self.assertEqual(r["comparison_start"], "multiple")
        self.write("start.json", r)
        with self.assertRaisesRegex(ValueError, "cycle_target"):
            self.cycle(r["fingerprint"], "start.json", choice="first")

    def test_repeat_reads(self):
        from unittest.mock import patch
        pin = self.cycle()["fingerprint"]
        raw = lc.raw
        for change in (False, True):
            reads = []

            def observe(root, name):
                if name == "notes.md":
                    reads.append(name)
                    if change and len(reads) == 2:
                        self.write(name, "updated")
                return raw(root, name)

            with patch.object(lc, "raw", observe):
                if change:
                    with self.assertRaisesRegex(ValueError, "cycle_drift"):
                        self.cycle(pin, same_session=True)
                else:
                    self.assertTrue(self.cycle(pin, same_session=True)["unchanged"])
            self.assertEqual(len(reads), 2)

    def test_git_controls(self):
        from unittest.mock import patch
        from templates import portfolio
        with patch.object(portfolio, "call", side_effect=AssertionError):
            self.assertNotIn("git_paths", self.cycle())
        self.checkout()
        self.write("中文 name.py", "note")
        with self.assertRaisesRegex(ValueError, "cycle_git_incomplete"):
            self.checked()
        self.assertEqual(self.checked(files=["中文 name.py", "main.py"])["git_paths"], 2)
        (self.root/"中文 name.py").unlink()
        self.write("deploy/config/quality.json", dict(mode="standard", minimum_risk="L0",
                                                      risk_paths={"L4": [self.log]}))
        self.git("add", "deploy/config/quality.json")
        self.git("commit", "-qm", "policy")
        self.write(self.log, [])
        self.assertEqual(self.checked()["risk"], "L4")
        for risk in ("", "L-1", None, 2):
            with self.assertRaisesRegex(ValueError, "evolution_risk"):
                self.checked(risk=risk)
        self.write("EVOLUTION_INPUTS.json", {"TEST-1": [self.log]})
        with self.assertRaisesRegex(ValueError, "cycle_git_incomplete"):
            self.checked(files=["main.py", "EVOLUTION_INPUTS.json"])
        with patch.object(portfolio, "cycle_git_scope", create=True) as fn:
            fn.side_effect = ValueError("cycle_git_unavailable")
            with self.assertRaisesRegex(ValueError, "cycle_git_unavailable"):
                self.checked()

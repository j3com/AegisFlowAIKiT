"""Local Git fixtures for maintenance merges. No network or hosting credentials."""
import json
from pathlib import Path
import tempfile
import unittest

from merge_guard import git, verify
from templates.lifecycle import HEADER


class MergeGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git("init", "--quiet", "-b", "base")
        self.write("VERSION", "1.0.0\n")
        self.write("ROADMAP.md", HEADER + "\n" + "|---"*8 + "|\n"
                   "|1.0.0|REQ-1|TASK-1|verified|sample|main.py|TEST-1|test_case.py#test_ok|\n")
        self.write("test_case.py", "def test_ok(): pass\n")
        self.write("main.py", "first = True\n")
        self.base = self.commit("feat: TASK-1 first")
        self.git("switch", "-q", "-c", "candidate")
        self.data = dict(vcs="git", base=self.base, version="1.0.0", check=True)
        self.write("trace.json", json.dumps(self.data))
        self.write("main.py", "first = False\n")
        self.head = self.commit("fix: TASK-1 second")
        self.tree = self.git("rev-parse", "HEAD^{tree}")
        self.title = "chore: KIT-700P verify merge"
        self.body = "Retain the original result."

    def git(self, *args, **kwargs):
        return git(self.root, *args, **kwargs)

    def write(self, name, data):
        (self.root / name).write_bytes(data.encode())

    def commit(self, title):
        self.git("add", ".")
        self.git("commit", "-q", "--allow-empty", "-m", title)
        return self.git("rev-parse", "HEAD")

    def merge(self, *, tree=None, parents=None, message=None):
        left, right = parents or (self.base, self.head)
        return self.git("commit-tree", tree or self.tree, "-p", left, "-p", right, "-F", "-",
                        message=message or self.title + "\n\n" + self.body + "\n")

    def check(self, **overrides):
        args = dict(base=self.base, head=self.head, tree=self.tree, title=self.title,
                    body=self.body, task="KIT-700P", source="trace.json")
        return verify(self.root, **{**args, **overrides})

    def test_preview_and_actual_preserve_checkout(self):
        self.write("main.py", "local edit")
        self.assertEqual(self.check()["mode"], "preview")
        oid = self.merge()
        result = self.check(actual=oid)
        self.assertEqual((result["mode"], result["revision"], result["routes"]), ("actual", oid, 1))
        self.assertEqual(self.git("rev-parse", "HEAD"), self.head)
        self.assertEqual((self.root / "main.py").read_bytes(), b"local edit")

    def test_title_and_task(self):
        for title, reason in [("Merge pull request #13 from team/branch", "title_format"),
                              ("Merge KIT-700P", "title_format"), ("fix: missing", "missing_task"),
                              ("fix: KIT-700PX", "missing_task"),
                              ("fix: KIT-700P.1 wrong", "missing_task"),
                              ("fix: KIT-700P\nnote", "title_format")]:
            with self.subTest(title=title), self.assertRaisesRegex(ValueError, reason):
                self.check(title=title)

    def test_dotted_task(self):
        self.assertEqual(self.check(task="KIT-700P.1", title="fix: KIT-700P.1 exact")["mode"], "preview")

    def test_evidence_guard_title(self):
        self.assertEqual(self.check(title="fix: KIT-700P.")["mode"], "preview")
        for title in ("fix: KIT-700P..1", "fix: X-KIT-700P", "fix: KIT-700P.10"):
            with self.subTest(title=title), self.assertRaisesRegex(ValueError, "missing_task"):
                self.check(title=title)

    def test_candidate_pins(self):
        from check_candidate import ROOT, load, verify as audit
        pins = load(ROOT, "tools/candidate.json")
        self.assertEqual(audit(ROOT, pins)["status"], "PASS")
        for field in ("version", "baseline", "maintenance", "release", "feedback"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit(ROOT, dict(pins, **{field: "0.0.0" if field in ("version", "baseline")
                                          else "0"*len(pins[field])}))
        with self.assertRaisesRegex(ValueError, "checkout_revision"):
            audit(ROOT, pins, "0"*40)

    def test_actual_message(self):
        for msg in ["Merge pull request #13", self.title, self.title + "\n\n" + self.body + " \n"]:
            with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, "merge_message"):
                self.check(actual=self.merge(message=msg))

    def test_actual_parents(self):
        for oid in [self.head, self.merge(parents=(self.head, self.base))]:
            with self.assertRaisesRegex(ValueError, "merge_parents"):
                self.check(actual=oid)

    def test_trees(self):
        old = self.git("rev-parse", self.base + "^{tree}")
        with self.assertRaisesRegex(ValueError, "merge_tree"):
            self.check(actual=self.merge(tree=old))
        with self.assertRaisesRegex(ValueError, "head_tree"):
            self.check(tree=old)

    def test_target_advanced(self):
        next_base = self.commit("chore: KIT-700P advance")
        with self.assertRaisesRegex(ValueError, "update_branch"):
            self.check(base=next_base)

    def test_shallow_history(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        dst = Path(tmp.name).resolve() / "short"
        self.git("clone", "--depth=1", "-q", self.root.as_uri(), str(dst))
        self.root = dst
        with self.assertRaisesRegex(ValueError, "shallow_history"):
            self.check()

    def test_ids(self):
        for args in [dict(actual=""), dict(head="HEAD"), dict(base=self.base[:7])]:
            with self.assertRaisesRegex(ValueError, "full_ids_required"):
                self.check(**args)

    def test_strict_input(self):
        for change, error in [(dict(check=False), "strict_range_required"),
                              (dict(base=self.head), "strict_range_required"),
                              (dict(version="1.0.1"), "trace_version"),
                              (dict(inherited={"TEST-1": self.base}), "unexpected_inheritance")]:
            self.write("trace.json", json.dumps({**self.data, **change}))
            head = self.commit("test: KIT-700P invalid input")
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, error):
                self.check(head=head, tree=self.git("rev-parse", "HEAD^{tree}"))

    def test_history_failure_survives_valid_merge(self):
        head = self.commit("Merge pull request #13 from team/branch")
        with self.assertRaisesRegex(ValueError, "commit_policy"):
            self.check(head=head)

    def test_missing_case(self):
        self.write("test_case.py", "def different(): pass\n")
        head = self.commit("test: TASK-1 missing")
        with self.assertRaisesRegex(ValueError, "missing_case"):
            self.check(head=head, tree=self.git("rev-parse", "HEAD^{tree}"))


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped or not result.testsRun:
        raise SystemExit(1)
    print(f"Merge guard tests passed={result.testsRun}")

"""Counterexamples for the kit maintainer's offline check of the current commit."""
import io
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import replay_current as guard
from merge_guard import git
import replay_policy as policy
import replay_practice as signoff
from templates import evolution, lifecycle as lc


HEAD = "a"*40
DECISION = "d"*64


def rows():
    return [dict(id="ok", expect="allow", before="block", after="allow"),
            dict(id="bad", expect="block", before="allow", after="block")]


class ReplayTests(unittest.TestCase):
    def compare(self, answers, sample=None):
        return guard.compare(rows() if sample is None else sample, ["block", "allow"], answers)

    def test_exact_errors(self):
        clean = self.compare(["allow", "block"])
        self.assertEqual(clean["pairs"], 2)
        self.assertEqual(clean["before"], dict(false_allow=1, false_block=1))
        self.assertEqual(clean["current"], dict(false_allow=0, false_block=0))
        self.assertEqual(self.compare(["block", "block"])["current"], dict(false_allow=0, false_block=1))
        self.assertEqual(self.compare(["allow", "allow"])["current"], dict(false_allow=1, false_block=0))

    def test_refuse_missing_duplicate_and_fabricated_rows(self):
        duplicate = [rows()[0]]*2
        for record in ([], rows()[:1], duplicate, [dict(rows()[0], before="allow"), rows()[1]],
                       [rows()[0], dict(rows()[1], after="allow")]):
            with self.subTest(sample=record), self.assertRaises(ValueError):
                self.compare(["allow", "block"], record)
        for actual in ([], ["allow"], ["allow", "block", "block"], ["allow", None], ["allow", "skip"]):
            with self.subTest(actual=actual), self.assertRaises(ValueError):
                self.compare(actual)

    def test_changed_destination_is_a_mismatch_even_when_both_block(self):
        target = {key: step for key, _, _, step in policy.CASES}
        modified = dict(target, downgrade="verify_full")
        self.assertEqual(target["downgrade"], "review_policy")
        with patch.object(policy, "run", return_value=target) as run, \
                patch.object(guard, "observe_current", return_value=modified) as current_run:
            cases, old, current, deviations = guard.policy_results()
        self.assertEqual((len(cases), deviations, old == current), (18, 1, True))
        run.assert_called_once_with(policy.BEFORE)
        current_run.assert_called_once_with()

    def test_policy_requires_all_cases_and_both_revisions(self):
        target = {key: step for key, _, _, step in policy.CASES}
        for bad in (dict(target, extra="test_first"), {k:v for k,v in target.items() if k != "default"}):
            for calls in ([bad, target], [target, bad]):
                with self.subTest(keys=len(bad)), patch.object(policy, "run", return_value=calls[0]), \
                        patch.object(guard, "observe_current", return_value=calls[1]):
                    with self.assertRaises(ValueError):
                        guard.policy_results()

    def test_signoff_compares_current_revision(self):
        with patch.object(signoff, "run", side_effect=[["allow"]*85, ["block"]*85]) as run:
            cases, old, current, deviations = guard.signoff_results(HEAD)
        self.assertEqual((len(cases), len(old), len(current), deviations), (85, 85, 85, 38))
        self.assertEqual([c.args[0] for c in run.call_args_list], [signoff.BEFORE, HEAD])

    def test_reuse_and_results_are_independent(self):
        for action in ("consult", "recheck", "resolve", "withdrawn", "evaluate", "regress"):
            for deviation, answers in ((0, ["allow", "block"]), (1, ["allow", "block"]), (0, ["allow"]*2)):
                with self.subTest(action=action, deviation=deviation, answers=answers):
                    item = self.compare(answers)
                    item.update(action=action, outcome_differences=deviation)
                    expected = action == "consult" and not deviation and answers[1] == "block"
                    self.assertIs(guard.passed(item), expected)

    def test_unrelated_pages_cannot_supply_a_decision(self):
        first = dict(status="ADVISORY", full_gate_required=True, next_offset=1,
                     signals=[dict(test="TEST-8", action="consult")])
        second = dict(first, next_offset=None, signals=[dict(test="TEST-115", action="recheck")])
        with patch.object(evolution, "evolve", side_effect=[first, second]) as call:
            self.assertEqual(guard.practice(Path.cwd(), "TEST-115", rows()), "recheck")
            self.assertEqual(call.call_args_list[-1].args[1]["offset"], 1)
        for broken in (dict(first, next_offset=0), dict(first, next_offset=None), dict(first, full_gate_required=False)):
            with patch.object(evolution, "evolve", return_value=broken), self.assertRaises(ValueError):
                guard.practice(Path.cwd(), "TEST-115", rows())

    def test_approval_is_bound_to_matching_evaluation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve(strict=True)
            def put(name, obj):
                data = json.dumps(obj).encode()
                (root/name).write_bytes(data)
                return dict(file=name, sha256=lc.sha(data))
            evaluation = put("proof.json", dict(cases=rows()))
            receipt = put("approval.json", dict(test="TEST-115", action="adopt", evaluation=evaluation))
            put("EVOLUTION.json", [receipt])
            signal = dict(test="TEST-115", action="consult", previous=receipt["sha256"])
            frame = dict(status="ADVISORY", full_gate_required=True, next_offset=None, signals=[signal])
            with patch.object(evolution, "evolve", return_value=frame):
                self.assertEqual(guard.practice(root, "TEST-115", rows()), "consult")
                with self.assertRaises(ValueError):
                    guard.practice(root, "TEST-115", rows()[::-1])
                with patch.dict(signal, previous=DECISION), self.assertRaises(ValueError):
                    guard.practice(root, "TEST-115", rows())
                (root/"proof.json").write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    guard.practice(root, "TEST-115", rows())

    def test_cli_never_echoes_input_or_raw_errors(self):
        for argv in (["private-marker"], []):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(guard, "check", side_effect=ValueError("private-marker")) as check:
                with redirect_stdout(out), redirect_stderr(err):
                    self.assertEqual(guard.main(argv), 1)
                self.assertEqual(check.call_count, int(not argv))
            self.assertEqual(err.getvalue(), "")
            self.assertNotIn("private-marker", out.getvalue())
            self.assertEqual(json.loads(out.getvalue())["status"], "FAIL")

    def test_cli_rejects_dirty_helpers_without_importing_them(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            git(root, "init", "--quiet")
            tools = root / "tools"
            tools.mkdir()
            script = tools / "replay_current.py"
            script.write_bytes(Path(guard.__file__).read_bytes())
            helper = tools / "merge_guard.py"
            helper.write_bytes(b"")
            git(root, "add", "tools")
            git(root, "commit", "-qm", "test: KIT-750K CLI fixture")
            for name, body in (("merge_guard.py", 'print("private-marker")'),
                               ("merge_guard.py", 'raise ValueError("private-marker")'),
                               ("merge_guard.py", "private-marker ="),
                               ("json.py", 'print("private-marker")')):
                with self.subTest(helper=name, body=body):
                    helper.write_bytes(b"")
                    (tools / name).write_bytes(body.encode())
                    proc = subprocess.run([sys.executable, "-B", "-X", "utf8", str(script)],
                                          cwd=root, capture_output=True, timeout=30)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(proc.stderr, b"")
                    self.assertEqual(json.loads(proc.stdout), dict(status="FAIL", reason="dirty_source"))

    def test_current_policy_directory(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home).resolve(strict=True)
            (root / "nested").mkdir()
            with patch.object(tempfile, "TemporaryDirectory") as temp:
                temp.return_value.__enter__.return_value = str(root / "nested" / "..")
                answers = guard.observe_current()
            self.assertEqual(answers, {key: step for key, _, _, step in policy.CASES})

    def test_known_policy_errors_count_on_the_wrong_case(self):
        real = evolution.evolve
        for key, code, blocked in (("unrelated-path", "evolution_policy", 1),
                                   ("example-path", "missing_quality", 0),
                                   ("invalid-tests", "duplicate_field", 0)):
            def changed(root, data):
                if root.name == key:
                    raise ValueError(code)
                return real(root, data)
            with self.subTest(key=key), patch.object(evolution, "evolve", side_effect=changed):
                cases, old, current, differences = guard.policy_results()
                item = guard.compare(cases, old, current)
                self.assertEqual(item["current"], dict(false_allow=0, false_block=blocked))
                self.assertEqual(differences, 1)

    def test_unknown_errors_and_writes_abort_current_observation(self):
        def changed(root, data):
            (root / "unexpected.txt").write_text("unexpected", encoding="utf8")
            raise ValueError("evolution_policy")
        for effect in (ValueError("unexpected-error"), changed):
            with patch.object(evolution, "evolve", side_effect=effect), self.assertRaises(ValueError):
                guard.observe_current()

    def test_malformed_advice_cannot_count_as_a_valid_outcome(self):
        good = dict(next_step="test_first", local="targeted", status="ADVISORY",
                    full_gate_required=True, task="TASK-1")
        for change in (dict(next_step="unexpected"), dict(local="full"), dict(status="PASS"),
                       dict(full_gate_required=False), dict(task="TASK-2")):
            with self.subTest(change=change), patch.object(evolution, "evolve", return_value=dict(good, **change)):
                with self.assertRaises(ValueError):
                    guard.observe_current()

    def test_source_must_be_clean(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            git(root, "init", "--quiet")
            p = root/"sample.md"
            p.write_text("first", encoding="utf8")
            git(root, "add", "sample.md")
            git(root, "commit", "-qm", "test: KIT-750K fixture")
            self.assertEqual(guard.clean_head(root), git(root, "rev-parse", "HEAD"))
            extra = root/"extra.md"
            extra.write_text("new", encoding="utf8")
            with self.assertRaises(ValueError):
                guard.clean_head(root)
            extra.unlink()
            p.write_text("changed", encoding="utf8")
            with self.assertRaises(ValueError):
                guard.clean_head(root)
            git(root, "add", "sample.md")
            with self.assertRaises(ValueError):
                guard.clean_head(root)

    def test_worker_must_supply_complete_consistent_counts(self):
        def check(data):
            with patch.object(guard, "clean_head", return_value=HEAD), patch.object(guard, "inspect_head", return_value=data):
                return guard.check()
        def pair(n, allowed, blocked):
            return dict(action="consult", pairs=n, outcome_differences=0,
                        before=dict(false_allow=allowed, false_block=blocked), current=dict(false_allow=0, false_block=0))
        data = dict(revision=HEAD, checks={"TEST-108": pair(85, 25, 20), "TEST-115": pair(18, 9, 0)})
        self.assertEqual(check(data)["status"], "PASS")
        for changed in (dict(pairs=0), dict(pairs=85), dict(outcome_differences=False),
                        dict(outcome_differences=-1), dict(action="private"),
                        dict(current=dict(false_allow=False, false_block=0)),
                        dict(current=dict(false_allow=1, false_block=0)),
                        dict(before=dict(false_allow=15, false_block=14)),
                        dict(before=dict(false_allow=0, false_block=0)),
                        dict(current=dict(false_allow=0, false_block=6), outcome_differences=6),
                        dict(outcome_differences=14), dict(note="private")):
            with self.subTest(fields=changed), patch.dict(data["checks"]["TEST-115"], changed):
                with self.assertRaises(ValueError):
                    check(data)
        with patch.dict(data["checks"]["TEST-108"], outcome_differences=1), self.assertRaises(ValueError):
            check(data)
        with patch.dict(data["checks"]["TEST-115"], outcome_differences=1):
            self.assertEqual(check(data)["status"], "FAIL")
        with patch.dict(data["checks"]["TEST-108"], action="recheck"):
            self.assertEqual(check(data)["status"], "FAIL")
        with patch.dict(data["checks"], {}, clear=True), self.assertRaises(ValueError):
            check(data)

    def test_incomplete_history_is_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = root/"source"
            shallow = root/"shallow"
            git(root, "init", "--quiet", str(source))
            for n in (1, 2):
                git(source, "commit", "-qm", "test: KIT-750K history " + str(n), "--allow-empty")
            git(root, "clone", "--quiet", "--depth=1", source.as_uri(), str(shallow))
            with self.assertRaisesRegex(ValueError, "shallow_history"):
                guard.clean_head(shallow)

    def test_unavailable_evidence_cannot_echo_the_worker_output(self):
        with patch.object(guard, "clean_head", return_value=HEAD), \
                patch.object(guard, "inspect_head", side_effect=ValueError("private-marker")):
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(guard.main([]), 1)
            self.assertEqual(json.loads(stream.getvalue()), dict(status="FAIL", reason="replay_unavailable"))

    def test_changed_revision_blocks_success(self):
        with patch.object(guard, "clean_head", side_effect=[HEAD, "b"*40]), \
                patch.object(guard, "inspect_head", return_value={"status":"PASS", "revision":HEAD}):
            with self.assertRaises(ValueError):
                guard.check()


if __name__ == "__main__":
    unittest.main()

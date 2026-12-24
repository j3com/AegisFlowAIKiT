"""Synthetic discovery only. Never invoke any excluded scenario."""
import contextlib
import io
import os
import sys
import unittest
from unittest.mock import patch

import run_without_archives as runner
from kit_sandbox import workspace


class Runner(unittest.TestCase):
    def simulate(self, names, skip=None):
        def fake(name):
            def probe():
                if name in runner.EXCLUDED:
                    self.fail("excluded scenario executed")
                if name == skip:
                    raise unittest.SkipTest("fixture")
            item = unittest.FunctionTestCase(probe)
            item.id = lambda: name
            return item

        stream = io.StringIO()
        with patch.object(unittest.defaultTestLoader, "discover", return_value=[fake(n) for n in names]), \
                patch.dict(os.environ, {}), patch.object(sys, "path", sys.path.copy()), \
                contextlib.redirect_stderr(stream), contextlib.redirect_stdout(stream):
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            code = runner.main()
        return code, stream.getvalue()

    def test_nested_project_does_not_inherit_actions_event(self):
        outer = dict(GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="pull_request",
                     GITHUB_EVENT_PATH="outer-event.json", GITHUB_ENV="outer-env",
                     GITHUB_PATH="outer-path", AI_KIT_RISK_EVENT="outer-risk")
        with patch.dict(os.environ, outer):
            child = unittest.TestCase()
            try:
                workspace(child)
                self.assertFalse(outer.keys() & os.environ.keys())
            finally:
                child.doCleanups()
            self.assertEqual({key: os.environ[key] for key in outer}, outer)

    def test_evolution_ids(self):
        rows = {"TEST-1": {"case": "tests/test_validation.py#test_evolution_pilot"}}
        good = "test_validation.Validation.test_evolution_pilot"
        self.assertEqual(runner.route_gaps(rows, [good]), [])
        for ids in ([], [good+"2"], ["another.Group.test_evolution_pilot"], [good, good]):
            self.assertEqual(runner.route_gaps(rows, ids), ["TEST-1"])

    def test_empty_after_exclusion(self):
        self.assertNotEqual(self.simulate(runner.EXCLUDED)[0], 0)

    def test_discovery_contract(self):
        required = sorted(runner.CRITICAL)
        full = sorted(runner.EXCLUDED) + required
        for invalid in ([], full[1:], full[:-1], full + required[:1]):
            with self.subTest(count=len(invalid)):
                self.assertNotEqual(self.simulate(invalid)[0], 0)
        self.assertNotEqual(self.simulate(full, required[0])[0], 0)
        code, output = self.simulate(full + ["extra.test"])
        self.assertEqual(code, 0)
        self.assertIn(f"discovered={len(full)+1} excluded=3 ran={len(required)+1} passed={len(required)+1}", output)

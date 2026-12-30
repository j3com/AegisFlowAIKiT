"""KIT-521. Distinguish CLI test selectors from executable script files."""
import sys
import unittest
import test_governance as fixtures
from test_governance import KIT, save


class Discovery(unittest.TestCase):
    def setUp(self):
        self.g = fixtures.Governance()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()
        self.g.file("tests/test_part.py", (self.g.root/"test_sample.py").read_text())
        self.discovery = ["{python}", "-B", "-m", "unittest", "discover", "-s", "tests", "-p"]

    def setup_policy(self, cmd):
        save(self.g.cfg/"quality.json", {"mode":"standard", "minimum_risk":"L0",
                                         "commands":{"integration":cmd}})
        self.g.commit()
        self.g.exec("git", "tag", "v0.9.0")
        self.g.file("note.md","change after baseline")
        self.g.commit()

    def gate(self, flag, ok=True):
        return self.g.tool("quality_gate", "--stage", "staging", flag, ok=ok)

    def test_patterns_and_extra(self):
        save(self.g.root/"scripts/verification.json", {"extra":{".":[
            {"kind":"test","command":self.discovery+["test_*.py"]}]}})
        self.setup_policy(self.discovery+["test_part.py"])
        self.assertEqual(self.gate("--ready")["status"], "CONFIGURED")
        result = self.gate("--run")
        self.assertEqual(result["checks"]["integration"]["passed"], 1)
        self.g.exec(sys.executable, "scripts/install-git-hooks.py")
        dx = self.g.exec(sys.executable, KIT/"doctor_release.py", "doctor")
        self.assertIn("CONFIGURED", dx)

    def test_direct_script_path(self):
        self.setup_policy(["{python}", "-B", "scripts/missing.py", "--output", "result.py"])
        reason = self.gate("--ready", ok=False)["reason"]
        self.assertIn("scripts/missing.py", reason)
        self.assertNotIn("result.py", reason)
        self.g.file("scripts/missing.py", "import sys\nassert sys.argv[-1]=='result.py'\n")
        self.g.commit()
        self.assertEqual(self.gate("--ready")["status"], "CONFIGURED")

    def test_no_matching_cases(self):
        self.setup_policy(self.discovery+["unmatched*.py"])
        self.assertIn("没有实际通过", self.gate("--run",ok=False)["reason"])

    def test_all_skipped(self):
        self.g.file("tests/test_skip.py","import unittest\nclass Skip(unittest.TestCase):\n"
                    " @unittest.skip('lab')\n def test_skip(self): self.fail()\n")
        self.setup_policy(self.discovery+["test_skip.py"])
        self.assertIn("没有实际通过", self.gate("--run",ok=False)["reason"])

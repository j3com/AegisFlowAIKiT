"""Reserved names are host-specific for evidence, Windows-specific for delivery."""
import hashlib
import json
import ntpath
import os
from pathlib import Path, PurePath
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from templates import context_check
    from templates.deploy import kit_core
finally:
    sys.path.pop(0)


class ReservedPaths(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.commit = "a" * 40
        self.report = ("<!-- project-version: 1.0.0 -->\n<!-- release-commit: "
                       + self.commit + " -->\nReleased\n").encode()
        for name, value in {"AGENTS.md": "Rules", "VERSION": "1.0.0",
                            "TASK_INDEX.md": "|Task|Status|\n|---|---|\n|KIT-1|active|\n",
                            "TASK_CONTEXT.md": "- [ ] KIT-1 audit\n"}.items():
            (self.root/name).write_bytes(value.encode())

    def handoff(self, name, create=False):
        rel = "docs/verification/" + name
        if create:
            (self.root/rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root/rel).write_bytes(self.report)
        (self.root/"CONTEXT.md").write_bytes(("<!-- project-version: 1.0.0 -->\n"
            "<!-- handoff-phase: released -->\n<!-- release-evidence: " + rel + " -->\n").encode())
        return context_check.inspect(self.root, strict=True, expect_commit=self.commit,
                                     expect_evidence_sha256=hashlib.sha256(self.report).hexdigest())

    def test_host_evidence(self):
        for name in ("CON.md", "aux/read.md", "COM¹.md", "LPT².log.md", "nul.test.md"):
            with self.subTest(name=name):
                result = self.handoff(name, create=os.name == "posix")
                if os.name == "nt":
                    self.assertEqual([x["code"] for x in result["issues"]], ["unsafe_evidence"])
                else:
                    self.assertEqual(result["status"], "PASS")
        for name in ("COM10.md", "说明/报告.md"):
            self.assertEqual(self.handoff(name, True)["status"], "PASS")
        for name in ("template.md", "TEMPLATE.md", "../escape.md", "foo./x.md", "foo /x.md"):
            self.assertEqual(self.handoff(name)["issues"][0]["code"], "unsafe_evidence")
        self.assertEqual(self.handoff("missing.md")["issues"][0]["code"], "missing_evidence")

    def test_windows_tokens(self):
        for name in ("NUL.txt", "aux", "PRN", "com1", "COM9.log", "Lpt3", "x.", "X"*82, "产品"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                kit_core.token(name)
        for name in ("COM10", "LPT10", "NULx.md", "X"*81):
            self.assertEqual(kit_core.token(name), name)

    def test_windows_segments(self):
        for name in ("CON", "a/COM¹/b", "LPT².md", "com³.log", "NUL .txt", "AUX/说明.md",
                     "docs/CONOUT$.log", "a/./b", "a//b", "a/../b", "a/b./c", "a/b /c",
                     "a/.git/x", "a:b", "a\\b", "a?b", "/abs"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                kit_core.child(self.root, name)
        for name in ("COM10/指南.md", "目录/产品.md", "AUXx.txt"):
            self.assertEqual(kit_core.child(self.root, name), self.root/name)

    def test_modern_api_without_legacy(self):
        # Even old CI interpreters must exercise the modern branch.
        def reserved(name):
            return str(name).upper().partition(".")[0] in {"NUL", "AUX"}

        with patch.object(ntpath, "isreserved", reserved, create=True), \
                patch.object(PurePath, "is_reserved", side_effect=AssertionError("legacy API used"),
                             create=True):
            self.assertEqual(self.handoff("报告.md", True)["status"], "PASS")
            result = self.handoff("NUL.md", create=os.name == "posix")
            if os.name == "nt":
                self.assertEqual(result["issues"][0]["code"], "unsafe_evidence")
            else:
                self.assertEqual(result["status"], "PASS")
            self.assertEqual(kit_core.token("Product"), "Product")
            self.assertEqual(kit_core.child(self.root, "说明.md"), self.root/"说明.md")
            with self.assertRaises(ValueError):
                kit_core.token("NUL")
            with self.assertRaises(ValueError):
                kit_core.child(self.root, "docs/AUX/file")

    def test_missing_predicates_fail_closed(self):
        with patch.object(ntpath, "isreserved", None, create=True), \
                patch.object(PurePath, "is_reserved", None, create=True):
            with self.assertRaises(ValueError):
                kit_core.token("Product")
            with self.assertRaises(ValueError):
                kit_core.child(self.root, "docs/file.md")
            result = self.handoff("report.md", True)
            if os.name == "nt":
                self.assertEqual(result["issues"][0]["code"], "unsafe_evidence")
            else:
                self.assertEqual(result["status"], "PASS")

    def test_release_without_deprecation(self):
        payload = self.root/"payload"
        payload.mkdir()
        (payload/"指南.md").write_bytes(b"ok")
        data = dict(format=1, version="1.0.0", product="Kit", status="PASS",
                    files={"指南.md": dict(size=2, sha256=hashlib.sha256(b"ok").hexdigest())})
        (self.root/"manifest.json").write_text(json.dumps(data), encoding="utf8")
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            self.assertEqual(self.handoff("report.md", True)["status"], "PASS")
            self.assertEqual(kit_core.verify_release(self.root), data)
            # Same length: only the digest can catch this edit.
            (payload/"指南.md").write_bytes(b"no")
            with self.assertRaisesRegex(ValueError, "产物校验失败"):
                kit_core.verify_release(self.root)

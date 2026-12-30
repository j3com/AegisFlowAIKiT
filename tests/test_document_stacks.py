"""T15 and T16. Only synthetic directory payloads, with no business builds or devices."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_documents as fixtures


class Stacks(unittest.TestCase):
    def setUp(self):
        self.t = fixtures.Documents()
        self.addCleanup(self.t.doCleanups)
        self.t.setUp()

    def install(self, stack, mode="standard", *extra):
        t = self.t
        command = [*t.init[:4], stack, "--json", "--docs-profile", mode, "--skill-policy", "local", *extra]
        t.call(*command, "--dry-run", readonly=True)
        t.call(*command)
        return json.loads((t.root/fixtures.CAT).read_bytes())

    def exercise(self, stack, reader, topic):
        t = self.t
        cat = self.install(stack, "strict")
        rows = cat["documents"]
        self.assertEqual(len(rows), 7)
        self.assertIn(reader, rows[2]["readers"])
        self.assertIn(topic, (t.root/rows[5]["source"]).read_text("utf8"))
        self.assertEqual([r["id"] for r in rows if r["classification"] == "internal"], ["DOC-02", "DOC-04"])
        for skill in ("doc-plan", "doc-maintain", "doc-check"):
            self.assertTrue((t.root/".agents/skills"/skill/"SKILL.md").is_file())
        for row in rows:
            text = (t.root/row["source"]).read_text("utf8")
            self.assertEqual(text.count("[待编写]"), 2)
            row.update(chapters=["evidence"], requirements=["REQ-21"], tests=["TEST-21"])
            mark = "PrivateOnly" if row["classification"] == "internal" else "Sample"
            t.put(row["source"], f"# Evidence\n\n{mark} {stack} {row['id']}. Field status unknown.\n")
        t.put(fixtures.CAT, cat)
        mapping = "docs/engineering/document-impact.json"
        changes = "docs/engineering/doc-changes.json"
        source = "module/"+stack+"/fixture"
        t.put(mapping, dict(schemaVersion=1, product=cat["product"], edition=cat["edition"], rules=[
            dict(path=source, document=r["id"], chapter="evidence", requirement="REQ-21", test="TEST-21")
            for r in rows]))
        t.put(changes, {"files": [source, "module/unmapped"]})
        for audience, count in (("internal", 7), ("customer", 5)):
            result = t.call(t.cli, "audit", "--audience", audience, "--changes", changes, fail=True, readonly=True)
            self.assertEqual((result["status"], result["unmapped"]), ("REVIEW", [2]))
            self.assertEqual(len(result["affected"]), count)
            self.assertTrue(all((v["test"], v["requirement"]) == ("TEST-21", "REQ-21")
                                for v in result["affected"]))
            self.assertEqual(result["field_acceptance"], "NOT_ASSERTED")
        t.put("dist/manual.txt", "Synthetic output")
        t.put("deploy/config/build.json", {"product": cat["product"], "artifacts": [{"pattern": "dist"}]})
        release = t.call(t.root/"deploy/release_build.py", "--collect", "--stage", "development",
                         "--version", "1.0.0")["release"]
        t.args = ["--release", release, "--type", "internal", "--audience", "customer"]
        t.review()
        t.call(t.cli, "archive", *t.args, *t.approval, readonly=True, fail=True)
        record = json.loads((t.root/"docs/review.json").read_bytes())
        record.update(impact="REQ-21 and TEST-21 reviewed", recovery="Synthetic restore procedure")
        review = t.put("docs/review.json", record)
        t.approval[-1] = hashlib.sha256(review.read_bytes()).hexdigest()
        t.call(t.cli, "check", *t.args, readonly=True)
        t.call(t.cli, "archive", "--release", release, "--type", "customer", "--audience", "customer",
               "--dry-run", fail=True, readonly=True)
        package = t.call(t.cli, "archive", *t.args, *t.approval)
        folder = Path(package["folder"])
        center = folder/fixtures.CENTER
        self.assertNotIn("PrivateOnly", (center/"README.html").read_text("utf8"))
        self.assertIn(reader, (center/"README.html").read_text("utf8"))
        self.assertFalse((center/"04_开发人员文档").exists())
        t.call(folder/"03_一键部署工具/verify_package.py", "--docs-sha256", t.pin,
               "--sums-sha256", package["sums_sha256"], readonly=True)
        preserved = {path: (t.root/path).read_bytes() for path in
                     [fixtures.CAT, mapping, changes, *(r["source"] for r in rows)]}
        t.call(*t.manage, "--upgrade", readonly=True)
        t.call(*t.manage, "--uninstall", "--backup")
        self.assertTrue(center.is_dir())
        key = max((t.root/".ai-kit/backups").glob("*.json")).stem
        t.call(*t.manage, "--restore", key, "--dry-run", readonly=True)
        t.call(*t.manage, "--restore", key)
        self.assertEqual(preserved, {p: (t.root/p).read_bytes() for p in preserved})
        self.assertEqual(t.call(*t.manage, "--registration", "--require-docs", readonly=True)[0]["status"], "PASS")
        t.call(t.cli, "check", *t.args, readonly=True)

    def test_docs_web(self):
        self.exercise("web", "业务操作员", "浏览器")

    def test_docs_backend(self):
        self.exercise("backend", "接口调用方", "幂等")

    def test_docs_android(self):
        self.exercise("android", "移动端用户", "真机")

    def test_docs_robot(self):
        self.exercise("robot", "设备操作员", "物理结果")

    def test_docs_embedded(self):
        self.exercise("embedded", "现场维护员", "断电")

    def test_docs_composite(self):
        t = self.t
        cat = self.install("android", "light", "--profile", "robot", "--role", "robot-simulation")
        row, = cat["documents"]
        self.assertEqual(row["readers"], ["项目负责人", "移动端用户", "设备操作员"])
        body = (t.root/row["source"]).read_text("utf8")
        for value in ("真机", "物理结果", "仿真时钟"):
            self.assertIn(value, body)
        t.put(row["source"], "Owner text")
        t.call(*t.manage, "--upgrade", readonly=True)
        self.assertEqual((t.root/row["source"]).read_text("utf8"), "Owner text")

    def test_docs_generic(self):
        t = self.t
        cat = self.install("general", "light")
        row, = cat["documents"]
        self.assertEqual(row["readers"], ["项目负责人"])
        self.assertEqual((t.root/row["source"]).read_text("utf8"),
                         "# 快速入门\n\n[待编写] 准备、运行、操作、限制、版本与验证\n")

    def test_docs_required_tools(self):
        t = self.t
        t.enable()
        for name in ("kit_core", "risk", "quality_gate", "document_audit", "delivery",
                     "verify_package", "document_set"):
            path = t.root/"deploy"/(name+".py")
            other = path.with_suffix(".offline")
            path.rename(other)
            try:
                with self.subTest(name=name):
                    before = fixtures.tree(t.tmp)
                    result = subprocess.run([sys.executable, "-B", "-X", "utf8", t.cli, "audit",
                                             "--audience", "customer"], cwd=t.tmp, capture_output=True, timeout=30)
                    self.assertEqual(before, fixtures.tree(t.tmp))
                    self.assertEqual(result.returncode, 3)
                    self.assertEqual(json.loads(result.stdout)["code"], "DOC_TOOL_REQUIRED")
                    self.assertNotIn(b"Traceback", result.stderr)
            finally:
                other.rename(path)

    def test_docs_optional_tools(self):
        t = self.t
        t.sample()
        t.call(t.cli, "build", *t.args)
        args = [t.cli, "open", *t.args, "--launch"]
        with patch.dict(os.environ, CI="true"):
            result = t.call(*args, readonly=True)
        self.assertEqual((result["status"], result["launch_status"]), ("PASS", "SKIPPED_CI"))
        self.assertFalse(result["opened"])
        env = dict(os.environ, CI="", DISPLAY="fixture")
        stub = ("import sys,runpy,webbrowser; webbrowser.open=lambda *a,**kw: False; "
                "sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')")
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", stub, *args], env=env,
                                cwd=t.tmp, capture_output=True, timeout=30, check=True)
        self.assertEqual(json.loads(result.stdout)["launch_status"], "SKIPPED_UNAVAILABLE")
        self.assertEqual(t.call(*args, "--dry-run", readonly=True)["launch_status"], "SKIPPED_PREVIEW")

    def test_docs_tool_inventory(self):
        t = self.t
        t.enable()
        result = t.call(t.cli, "tools", "--json", readonly=True)
        self.assertEqual(result["status"], "PASS")
        self.assertFalse(result["executed"])
        self.assertEqual(result["optional"]["browser"], "NOT_REQUESTED")
        self.assertEqual(result["field_acceptance"], "NOT_ASSERTED")
        t.put("deploy/kit_core.py", "raise RuntimeError('must not import')")
        self.assertFalse(t.call(t.cli, "tools", readonly=True)["executed"])
        (t.root/"deploy/document_set.py").unlink()
        result = t.call(t.cli, "tools", fail=True, readonly=True)
        self.assertEqual(result["missing"], ["document_set.py"])

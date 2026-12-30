"""T04/T14. Disposable, already governed projects containing project-owned v1 books."""
import json
import os
import stat
import unittest
from unittest.mock import patch

import test_documents as fixtures

STATE = ".ai-kit/manifest.json"
CAT = fixtures.CAT
HISTORY = "deliverables/08_交付归档/v1/receipt.md"


class Migration(unittest.TestCase):
    def setUp(self):
        t = self.t = fixtures.Documents()
        self.addCleanup(t.doCleanups)
        t.setUp()
        self.root, self.put = t.root, t.put
        t.call(*t.init)
        self.config = "deploy/config/build.example.json"
        product = json.loads((self.root/self.config).read_bytes())["product"]
        self.a = "deliverables/01_入门/用户.md"
        self.b = "deliverables/01_入门/API.md"
        self.pic = "deliverables/01_入门/示例.png"
        self.put(self.a, "# Help\r\n\r\n![Example](示例.png)\r\n")
        self.put(self.b, "# API\n\n[Help](用户.md#help)\n")
        self.put(self.pic, fixtures.PNG)
        self.put(HISTORY, "frozen")
        self.put(".ai-output/documents/demo/index.html", "old")
        self.put("AGENTS.md", "owner notes")
        self.cat = dict(schemaVersion=1, docsProfile="light", product=product, edition="2.0",
                        documents=[dict(id=ident, title=ident, source=source, classification=aud,
                                        assets=assets, ownerRole="writer", readers=["reviewer"],
                                        applicability="required", requirements=[], tests=[])
                                   for ident, source, aud, assets in (
                                       ("Help", self.a, "customer", [self.pic]),
                                       ("API", self.b, "internal", []))])
        self.put(CAT, self.cat)
        self.command = [*t.manage, "--docs-audience", "restricted", "--docs-migration"]

    def run_step(self, action="plan", pin=None, *options, fail=False):
        args = [*self.command, action]
        if pin is not None:
            args += ["--plan-sha256", pin]
        return self.t.call(*args, *options, fail=fail,
                           readonly=fail or action == "plan" or "--dry-run" in options)[0]

    def files(self):
        return {k: v for k, v in fixtures.tree(self.root).items()
                if v is not None and not k.startswith(".ai-kit/doc-migrations/")}

    def start(self):
        pin = self.run_step()["sha256"]
        self.assertEqual(self.run_step("apply", pin)["status"], "PASS")
        return pin

    def test_docs_plan(self):
        r = self.run_step()
        self.assertEqual(r, self.run_step())
        self.assertEqual(r["groups"], dict(managed=4, originals=4, history=1, derived=1, unknown=0))
        self.assertEqual(len(r["originals"]), 4)
        self.assertNotIn("receipt.md", str(r))
        self.assertNotIn("owner notes", str(r))
        self.assertEqual(r["restore"][0], STATE)
        self.assertEqual(self.run_step("apply", r["sha256"], "--dry-run")["status"], "PLAN")
        self.run_step("apply", fail=True)
        self.run_step("apply", r["sha256"], "--force", fail=True)
        self.run_step("plan", None, "--backup", fail=True)
        self.run_step("plan", None, "--scope", "both", fail=True)
        self.t.call(*self.t.manage, "--docs-migration", "plan", fail=True, readonly=True)

    def test_docs_in_place(self):
        before = self.files()
        pin = self.start()
        self.run_step(fail=True)
        self.t.call(*self.t.manage, "--registration", "--require-docs", readonly=True)
        self.assertEqual(self.t.call(self.t.cli, "audit", "--audience", "customer", readonly=True)["status"], "PASS")
        saved = self.root/".ai-kit/doc-migrations"/pin
        self.assertTrue((saved/"tools.json").is_file())
        docs = json.loads((saved/"originals.json").read_bytes())["aegisMigrationV1"]
        self.assertEqual(set(docs), {CAT, self.a, self.b, self.pic})
        self.assertFalse(set(docs) & json.loads((self.root/STATE).read_bytes())["files"].keys())
        self.assertEqual(self.run_step("restore", pin, "--dry-run")["status"], "PLAN")
        self.run_step("restore", pin)
        self.run_step("restore", pin)
        self.assertEqual(self.files(), before)

    def test_docs_stale(self):
        pin = self.run_step()["sha256"]
        for name in (self.a, CAT, STATE, self.config):
            file = self.root/name
            old = file.read_bytes()
            self.put(name, old+b"\n")
            self.run_step("apply", pin, fail=True)
            self.put(name, old)
        self.put("Open-Docs.cmd", "user")
        self.run_step("apply", pin, fail=True)

    def test_docs_conflict(self):
        from common.documents import tools
        for name, value in (("Audit-Docs.cmd", tools("light")["Audit-Docs.cmd"]),
                            ("scripts/documents/user.py", "raise RuntimeError()"),
                            ("deploy/delivery.py", "raise RuntimeError()"),
                            ("deliverables/01_入门/unknown.md", "author"),
                            ("docs/engineering/doc-changes.json", "{}")):
            path = self.root/name
            raw = path.read_bytes() if path.exists() else None
            self.put(name, value)
            self.run_step(fail=True)
            if raw is None:
                path.unlink()
            else:
                self.put(name, raw)
        self.run_step()

    def test_docs_input_limits(self):
        source = self.root/self.a
        alias = self.root/"alias.md"
        os.link(source, alias)
        self.run_step(fail=True)
        alias.unlink()
        source.unlink()
        self.run_step(fail=True)
        self.put(self.a, b"x"*(4*1024*1024+1))
        self.run_step(fail=True)
        self.put(self.a, "# Help")
        for key, value in (("source", self.a.lower()), ("id", "help"), ("source", HISTORY),
                           ("source", "deliverables/01_入门/../../private.md")):
            row = self.cat["documents"][1]
            old = row[key]
            row[key] = value
            self.put(CAT, self.cat)
            self.run_step(fail=True)
            row[key] = old

    def test_docs_projection(self):
        for target in ("API.md#api", "missing.md", "用户.md#missing"):
            self.put(self.a, "# Help\n\n[private]("+target+")")
            failure = self.run_step(fail=True)
            self.assertNotIn("private", str(failure))
            self.assertNotIn("API.md", str(failure))
        self.put(self.a, "# Help")
        self.run_step()

    def test_docs_modes(self):
        path = self.root/self.b
        pin = self.run_step()["sha256"]
        original = path.stat().st_mode
        path.chmod(stat.S_IREAD)
        try:
            self.run_step("apply", pin, fail=True)
        finally:
            path.chmod(original)

    def test_docs_later_edits(self):
        pin = self.start()
        for name in (self.a, "Build-Docs.cmd", STATE, "deploy/delivery.py",
                     ".ai-kit/doc-migrations/"+pin+"/tools.json",
                     ".ai-kit/doc-migrations/"+pin+"/originals.json"):
            raw = (self.root/name).read_bytes()
            self.put(name, raw+b" ")
            self.run_step("restore", pin, fail=True)
            self.put(name, raw)
        self.run_step("restore", pin)

    def test_docs_interrupted(self):
        from common import document_migration as migration
        before = self.files()
        pin = self.run_step()["sha256"]
        original = migration.change
        def abort_at(limit):
            def stop(*args):
                nonlocal limit
                if not limit:
                    raise KeyboardInterrupt
                limit -= 1
                original(*args)
            return patch.object(migration, "change", stop)
        with abort_at(9), self.assertRaises(KeyboardInterrupt):
            migration.execute(self.root, "apply", pin, False)
        with abort_at(2), self.assertRaises(KeyboardInterrupt):
            migration.execute(self.root, "restore", pin, False)
        self.run_step("restore", pin)
        self.assertEqual(before, self.files())

    def test_docs_backup_failure(self):
        from common import document_migration as migration
        before = self.files()
        pin = self.run_step()["sha256"]
        with patch.object(migration, "save_copy", side_effect=OSError), self.assertRaises(OSError):
            migration.execute(self.root, "apply", pin, False)
        self.assertEqual(self.files(), before)

    def test_docs_uninstall(self):
        self.start()
        self.t.call(*self.t.manage, "--uninstall")
        for name in (CAT, self.a, self.b, self.pic, HISTORY, "AGENTS.md"):
            self.assertTrue((self.root/name).is_file())
        self.assertFalse(self.t.cli.exists())

    def test_docs_alias_registration(self):
        manifest = json.loads((self.root/STATE).read_bytes())
        for name in ("scripts\\documents\\main.py", "scripts/documents/MAIN.py", "Open-Docs.cmd"):
            manifest["files"][name] = dict(owner="custom", original=None, sha="0"*64)
            self.put(STATE, manifest)
            self.run_step(fail=True)
            del manifest["files"][name]
        manifest["config"]["project"] = {}
        self.put(STATE, manifest)
        self.run_step(fail=True)

    def test_docs_gate(self):
        self.put("scripts/verify.py", "raise RuntimeError('imported')")
        self.run_step(fail=True)

    def test_docs_identity(self):
        pin = self.start()
        path = self.root/"Open-Docs.cmd"
        other = self.root/"later.cmd"
        path.rename(other)
        self.put(path.name, other.read_bytes())
        path.chmod(stat.S_IMODE(other.stat().st_mode))
        self.run_step("restore", pin, fail=True)
        path.unlink()
        other.rename(path)
        self.run_step("restore", pin)
        from common.documents import tools
        self.put(path.name, tools("light")[path.name])
        self.run_step("restore", pin, fail=True)
        self.assertTrue(path.is_file())

    def test_docs_reference_examples(self):
        self.put(self.a, "# Help\n\n~~~\n[demo](not-a-reference)\n~~~")
        report = self.run_step()
        self.assertEqual(report["references"], {"Help": [], "API": ["用户.md#help"]})

    def test_docs_ambiguous_args(self):
        import subprocess
        import sys
        args = [sys.executable, "-B", *self.t.manage, "--docs-mig", "plan",
                "--docs-a", "restricted", "--project-r", str(self.root)]
        before = fixtures.tree(self.root)
        result = subprocess.run(args, cwd=self.t.tmp, capture_output=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, fixtures.tree(self.root))

    def test_docs_backup_projection(self):
        from common.document_migration import docs
        pin = self.start()
        folder = self.root/".ai-kit/doc-migrations"/pin
        for name in ("tools.json", "originals.json"):
            copied = self.put("renamed.txt", (folder/name).read_bytes())
            with self.assertRaisesRegex(ValueError, "DOC_SCOPE"):
                docs.check_import(copied, docs.sha(copied), set())

    def test_docs_backup_retry(self):
        from common import document_migration as migration
        before = self.files()
        pin = self.run_step()["sha256"]
        save = migration.save_copy
        def second(path, raw, access):
            if path.name == "originals.json":
                raise OSError("second copy interrupted")
            save(path, raw, access)
        with patch.object(migration, "save_copy", second), self.assertRaises(OSError):
            migration.execute(self.root, "apply", pin, False)
        self.assertEqual(self.files(), before)
        self.run_step("apply", pin)
        self.run_step("restore", pin)
        self.assertEqual(self.files(), before)

    def test_docs_backup_as_book(self):
        pin = self.start()
        folder = self.root/".ai-kit/doc-migrations"/pin
        for name in ("tools.json", "originals.json"):
            self.put(self.a, (folder/name).read_bytes())
            result = self.t.call(self.t.cli, "audit", "--audience", "customer", fail=True, readonly=True)
            self.assertEqual(result["status"], "FAIL")

    def test_docs_backup_integrity(self):
        from common.document_migration import copy_bytes
        pin = self.start()
        file = self.root/".ai-kit/doc-migrations"/pin/"tools.json"
        records = json.loads(file.read_bytes())["aegisMigrationV1"]
        records[STATE]["extra"] = True
        file.write_bytes(copy_bytes(records))
        self.run_step("restore", pin, fail=True)

    def test_docs_project_binding(self):
        from common import document_migration as migration
        import shutil
        pin = self.run_step()["sha256"]
        copy = self.t.tmp/"copy"
        shutil.copytree(self.root, copy)
        with self.assertRaises(ValueError):
            migration.execute(copy, "apply", pin, True)
        self.put("deploy/config/build.json", {"product": "another"})
        self.run_step(fail=True)

    def test_docs_gate_profiles(self):
        for profile in ("standard", "strict"):
            with self.subTest(profile=profile):
                self.cat["docsProfile"] = profile
                for i in range(2, 8):
                    name = f"deliverables/{i:02}_分册/README.md"
                    self.put(name, "# Chapter")
                    if profile == "standard":
                        self.cat["documents"].append(dict(self.cat["documents"][1], id=f"Ref{i}", source=name))
                for row in self.cat["documents"]:
                    row.update(requirements=["REQ-1"], tests=["TEST-1"])
                self.put(CAT, self.cat)
                before = self.files()
                pin = self.start()
                self.t.call(*self.t.manage, "--registration", "--require-docs", readonly=True)
                self.run_step("restore", pin)
                self.assertEqual(before, self.files())

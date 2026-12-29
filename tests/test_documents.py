"""Only disposable projects and unpacked directories. No archive media."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from kit_sandbox import workspace

KIT = Path(__file__).resolve().parents[1]
CAT = "docs/engineering/delivery-docs.json"
CENTER = "06_使用说明书/交付中心"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
            for p in root.rglob("*")}


class Documents(unittest.TestCase):
    def setUp(self):
        self.tmp = workspace(self)
        self.root = self.tmp/"中文 Web 项目"
        self.root.mkdir()
        self.init = [KIT/"init_ai_kit.py", "--project-root", self.root, "--stack", "web", "--json"]
        self.manage = [KIT/"manage_ai_kit.py", "--project-root", self.root, "--json"]
        self.cli = self.root/"scripts/documents/main.py"
        self.delivery = self.root/"deploy/delivery.py"

    def put(self, path, value):
        dest = self.root/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, dict):
            value = json.dumps(value, ensure_ascii=False)
        dest.write_bytes(value if isinstance(value, bytes) else value.encode())
        return dest

    def call(self, *args, fail=False, readonly=False):
        if readonly:
            before = tree(self.tmp)
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=self.tmp,
                           capture_output=True, encoding="utf8", timeout=60)
        if readonly:
            self.assertEqual(tree(self.tmp), before)
        self.assertEqual(p.returncode != 0, fail, (args, p.stdout, p.stderr))
        self.assertNotIn("Traceback", p.stderr)
        return json.loads(p.stdout)

    def enable(self, profile="standard"):
        self.call(*self.init, "--docs-profile", profile)
        self.cat = json.loads((self.root/CAT).read_bytes())

    def sample(self):
        self.enable()
        for d in self.cat["documents"]:
            self.put(d["source"], "# Procedure\n\nConfirm sample output.\n")
        a, b = self.cat["documents"][2:4]
        self.a, self.b = a["source"], b["source"]
        self.pic = str(Path(self.a).parent.as_posix()) + "/assets/收货.png"
        self.put(self.pic, PNG)
        a["assets"] = [self.pic]
        a["title"] = "<script>读者</script>"
        self.body = "# Steps\n\n![图](assets/收货.png)\n"
        self.put(self.a, self.body + "[API](../04_开发人员文档/README.md#api)")
        self.put(self.b, "# API\n\n[Steps](../03_用户使用手册/README.md#steps)")
        self.put(CAT, self.cat)
        self.put("dist/index.html", "<title>test</title>")
        self.put("deploy/config/build.json", {"product": self.cat["product"], "artifacts": [{"pattern": "dist"}]})
        r = self.call(self.root/"deploy/release_build.py", "--collect", "--stage", "development", "--version", "1.0.0")
        self.args = ["--release", r["release"], "--type", "internal", "--audience", "internal"]

    def test_profiles(self):
        for mode in ("light", "standard", "strict"):
            with self.subTest(mode=mode):
                dest = self.tmp/mode
                init = [KIT/"init_ai_kit.py", "--project-root", dest, "--json", "--stack", "web",
                        "--profile", "backend", "--docs-profile", mode]
                self.call(*init, "--dry-run", readonly=True)
                self.call(*init)
                m = json.loads((dest/".ai-kit/manifest.json").read_bytes())
                self.assertEqual(m["config"]["project"]["profile"], "backend")
                self.assertEqual(m["config"]["documents"]["profile"], mode)
                self.assertNotIn(CAT, m["files"])
                self.assertEqual(len(json.loads((dest/CAT).read_bytes())["documents"]), 1 if mode == "light" else 7)
                self.assertFalse(any(x["status"] == "PLAN" for x in self.call(*init, readonly=True)))

    def test_ownership(self):
        self.put("Build-Docs.cmd", "private")
        self.put("scripts/documents/main.py", "# existing")
        self.put("deliverables/08_交付归档/old.txt", "locked")
        self.call(*self.init)
        self.call(*self.manage, "--upgrade", "--dry-run", readonly=True)
        self.call(*self.manage, "--upgrade", "--docs-profile", "standard", "--force", fail=True, readonly=True)
        self.call(*self.manage, "--registration", "--require-docs", fail=True, readonly=True)
        self.call(*self.manage, "--uninstall")
        self.assertEqual((self.root/"Build-Docs.cmd").read_bytes(), b"private")
        self.assertTrue(self.cli.is_file())
        self.assertEqual((self.root/"deliverables/08_交付归档/old.txt").read_bytes(), b"locked")

    def test_registration(self):
        self.call(*self.init)
        self.call(*self.manage, "--upgrade", "--docs-profile", "standard", "--dry-run", readonly=True)
        self.call(*self.manage, "--upgrade", "--docs-profile", "standard", "--backup")
        result = self.call(*self.manage, "--registration", "--require-docs", readonly=True)[0]
        self.assertEqual(result["status"], "PASS")
        self.assertGreater(result["covered"], 18)
        key = max((self.root/".ai-kit/backups").glob("*.json")).stem
        raw = (self.root/CAT).read_text("utf8")
        self.put(CAT, raw.replace('"schemaVersion":', '"schemaVersion": 1, "schemaVersion":'))
        self.call(*self.manage, "--registration", "--require-docs", readonly=True, fail=True)
        self.call(*self.manage, "--upgrade", readonly=True, fail=True)
        self.call(*self.manage, "--restore", key, "--force", readonly=True, fail=True)
        self.put(CAT, raw)
        self.call(*self.manage, "--restore", key)
        self.assertFalse((self.root/CAT).exists())
        self.call(*self.manage, "--upgrade", "--docs-profile", "standard", "--backup")
        self.put("deploy/delivery.py", "# custom")
        self.call(*self.manage, "--registration", "--require-docs", readonly=True, fail=True)
        self.call(*self.manage, "--upgrade", "--force", readonly=True, fail=True)
        self.call(*self.manage, "--uninstall")
        self.assertTrue((self.root/CAT).exists())
        self.assertEqual(self.delivery.read_bytes(), b"# custom")

    def test_catalog(self):
        self.sample()
        for key, value in (("schemaVersion", 2), ("docsProfile", "light"), ("edition", "../v1")):
            self.put(CAT, dict(self.cat, **{key: value}))
            self.call(self.cli, "build", *self.args, fail=True, readonly=True)
        a, b = self.cat["documents"][:2]
        for key, value in (("id", b["id"]), ("source", b["source"]), ("ownerRole", ""), ("status", "approved")):
            self.put(CAT, dict(self.cat, documents=[dict(a, **{key: value}), *self.cat["documents"][1:]]))
            self.call(self.cli, "build", *self.args, fail=True, readonly=True)

    def test_render(self):
        self.sample()
        self.call(self.cli, "build", *self.args, "--dry-run", readonly=True)
        built = self.call(self.cli, "build", *self.args)
        pages = Path(built["folder"])
        self.assertIn("&lt;script&gt;", (pages/"README.html").read_text("utf8"))
        self.assertTrue((pages/"04_开发人员文档/README.html").is_file())
        self.assertTrue((pages/"03_用户使用手册/assets/收货.png").is_file())
        self.call(self.cli, "check", *self.args, readonly=True)
        before = tree(pages)
        self.cat["documents"][2]["chapters"] = ["absent"]
        self.put(CAT, self.cat)
        self.call(self.cli, "build", *self.args, fail=True, readonly=True)
        self.cat["documents"][2]["chapters"] = ["steps"]
        self.put(CAT, self.cat)
        self.call(self.cli, "build", *self.args, "--dry-run", readonly=True)
        self.put(self.a, "[bad](#missing)")
        self.call(self.cli, "build", *self.args, fail=True, readonly=True)
        self.cat["documents"][2]["chapters"] = []
        self.put(CAT, self.cat)
        self.put(self.a, self.body + "new content")
        self.call(self.cli, "check", *self.args, fail=True, readonly=True)
        self.assertEqual(tree(pages), before)

    def test_filter(self):
        self.sample()
        audience = [*self.args[:-1], "customer"]
        self.call(self.cli, "build", *audience, fail=True, readonly=True)
        self.put(self.a, self.body)
        dest = Path(self.call(self.cli, "build", *audience)["folder"])
        self.assertFalse((dest/"04_开发人员文档").exists())
        self.assertNotIn(b"04_", (dest/"README.html").read_bytes())
        self.assertNotIn(b"04_", (dest/"README.md").read_bytes())

    def test_boundary(self):
        self.sample()
        for bad in ("[leak](../../docs/secret.md)", "[x](javascript:bad)", "password=not_a_real_credential",
                    "[x](%2e%2e/%2e%2e/secret)", "![x](https://example.invalid/x)"):
            self.put(self.a, bad)
            r = self.call(self.cli, "build", *self.args, fail=True, readonly=True)
            self.assertNotIn("not_a_real_credential", str(r))
        self.put(self.a, self.body)
        self.put("alias.txt", "user")
        (self.root/self.a).unlink()
        os.link(self.root/"alias.txt", self.root/self.a)
        self.call(self.cli, "build", *self.args, fail=True, readonly=True)

    def review(self):
        self.call(self.cli, "build", *self.args)
        r = self.call(self.cli, "archive", *self.args, "--dry-run", readonly=True)
        self.pin = r["documents_sha256"]
        review = self.put("docs/review.json", {"documents_sha256": self.pin, "decision": "APPROVED",
                          "reviewer": "Fixture reviewer", "date": "2026-01-01"})
        self.approval = ["--review", "docs/review.json", "--review-sha256", hashlib.sha256(review.read_bytes()).hexdigest()]

    def test_archive(self):
        self.sample()
        self.review()
        self.call(self.cli, "archive", *self.args, readonly=True, fail=True)
        r = self.call(self.cli, "archive", *self.args, *self.approval)
        folder = Path(r["folder"])
        for f in (self.a, self.b, self.pic):
            self.assertTrue((folder/CENTER/Path(f).relative_to("deliverables")).is_file())
        self.assertEqual(self.call(self.cli, "archive", *self.args, *self.approval, readonly=True)["folder"], str(folder))
        verify = folder/"03_一键部署工具/verify_package.py"
        self.call(verify, "--docs-sha256", self.pin, "--sums-sha256", r["sums_sha256"], readonly=True)
        self.call(verify, "--docs-sha256", self.pin, "--sums-sha256", "0"*64, readonly=True, fail=True)
        self.call(verify, "--docs-sha256", "0"*64, readonly=True, fail=True)
        (folder/CENTER/"README.html").write_bytes(b"damaged")
        self.call(self.cli, "archive", *self.args, *self.approval, fail=True, readonly=True)
        self.call(verify, "--docs-sha256", self.pin, fail=True, readonly=True)

    def test_promotion(self):
        self.sample()
        self.review()
        self.call(self.delivery, "--release", self.args[1], "--type", "internal", "--dry-run", fail=True, readonly=True)
        for kind in ("demo", "customer", "offline", "upgrade"):
            r = self.call(self.delivery, *self.args[:3], kind, *self.args[-2:], "--dry-run", fail=True, readonly=True)
            self.assertIn("低环境", r["reason"])
        self.put("docs/review.json", "{}")
        self.call(self.cli, "archive", *self.args, *self.approval, fail=True, readonly=True)

    def test_legacy_paths(self):
        self.sample()
        self.put("deploy/config/delivery.json", {"manuals": [self.a, self.b]})
        r = self.call(self.delivery, *self.args, "--dry-run", fail=True, readonly=True)
        self.assertIn("重名", r["reason"])
        self.put("deploy/config/delivery.json", {"manuals": [self.b]})
        r = self.call(self.delivery, *self.args, "--dry-run", fail=True, readonly=True)
        self.assertIn("不能通过附件", r["reason"])
        self.put("safe/deploy.example.json", "{}")
        self.put("deploy/config/delivery.json", {"examples": ["safe/deploy.example.json"]})
        r = self.call(self.delivery, *self.args, "--dry-run", fail=True, readonly=True)
        self.assertIn("重名", r["reason"])

    def test_frozen_identity(self):
        self.sample()
        self.review()
        dest = Path(self.call(self.cli, "archive", *self.args, "--dry-run")["folder"])
        lock = dest.with_name(dest.name+".lock")
        lock.mkdir(parents=True)
        self.call(self.cli, "archive", *self.args, *self.approval, fail=True)
        self.assertFalse(dest.exists())
        lock.rmdir()
        self.call(self.cli, "archive", *self.args, *self.approval)
        original = tree(dest)
        self.put(self.a, self.body + "Updated.")
        self.call(self.cli, "build", *self.args)
        self.call(self.cli, "archive", *self.args, *self.approval, fail=True, readonly=True)
        self.assertEqual(tree(dest), original)

    def test_receiving(self):
        self.sample()
        self.review()
        dest = Path(self.call(self.cli, "archive", *self.args, *self.approval)["folder"])
        verify = dest/"03_一键部署工具/verify_package.py"
        self.call(verify, fail=True, readonly=True)
        self.put(dest/CENTER/"extra.md", "not authorized")
        sums = dest/"SHA256SUMS.txt"
        self.put(sums, "".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.relative_to(dest).as_posix()+"\n"
                 for p in sorted(dest.rglob("*"))
                 if p.is_file() and p != sums))
        r = self.call(verify, "--docs-sha256", self.pin, fail=True, readonly=True)
        self.assertIn("文档目录", r["reason"])

    def test_strict(self):
        self.enable("strict")
        self.put("dist/app.txt", "fixture")
        self.put("deploy/config/build.json", {"product": self.cat["product"], "artifacts": [{"pattern": "dist"}]})
        r = self.call(self.root/"deploy/release_build.py", "--collect", "--stage", "development", "--version", "1.0.0")
        args = ["--release", r["release"], "--type", "internal", "--audience", "internal"]
        for row in self.cat["documents"]:
            self.put(row["source"], "# Guide\n\nFollow the service checklist.")
        self.call(self.cli, "build", *args, fail=True, readonly=True)
        for row in self.cat["documents"]:
            row.update(requirements=["REQ-1"], tests=["TEST-1"])
        self.put(CAT, self.cat)
        self.call(self.cli, "build", *args)
        pin = self.call(self.cli, "archive", *args, "--dry-run", readonly=True)["documents_sha256"]
        record = dict(documents_sha256=pin, decision="APPROVED", reviewer="QA", date="2026-01-01")
        for missing in (True, False):
            if not missing:
                record.update(impact="Reviewed REQ-1", recovery="DR-1 verified")
            raw = self.put("docs/review.json", record).read_bytes()
            self.call(self.cli, "archive", *args, "--review", "docs/review.json",
                      "--review-sha256", hashlib.sha256(raw).hexdigest(), fail=missing, readonly=missing)

    def test_project_records(self):
        self.enable()
        state = self.root/".ai-kit/manifest.json"
        raw = state.read_bytes()
        path = self.cat["documents"][2]["source"]
        for rel in (CAT, path, path.upper(), path.replace("/", "\\"), "deliverables/08_交付归档/v1.txt"):
            data = json.loads(raw)
            data["files"][rel] = dict(owner="shipping", original=None,
                                      sha=hashlib.sha256((self.root/path).read_bytes()).hexdigest())
            self.put(state, data)
            for args in (["--registration", "--require-docs"], ["--uninstall", "--dry-run"], ["--upgrade"]):
                with self.subTest(path=rel, command=args[0]):
                    self.call(*self.manage, *args, readonly=True, fail=True)
        self.put(state, raw.replace(b'"files":', b'"files": {}, "files":', 1))
        self.call(*self.manage, "--uninstall", "--dry-run", fail=True, readonly=True)

    def test_tool_ownership(self):
        self.enable()
        state = self.root/".ai-kit/manifest.json"
        raw = state.read_bytes()
        for change in ({"owner": "other"}, {"shared": True}):
            data = json.loads(raw)
            data["files"]["Build-Docs.cmd"].update(change)
            self.put(state, data)
            with self.subTest(change=change):
                self.call(*self.manage, "--registration", "--require-docs", fail=True, readonly=True)
                self.call(*self.manage, "--upgrade", "--force", fail=True, readonly=True)
        self.put(state, raw)
        self.put(self.cli, self.cli.read_bytes().replace(b"\n", b"\r\n"))
        self.call(*self.manage, "--registration", "--require-docs", fail=True, readonly=True)
        self.call(*self.manage, "--upgrade", fail=True, readonly=True)
        self.put("Build-Docs.cmd", "@echo user")
        self.call(*self.manage, "--uninstall")
        self.call(*self.init)
        self.assertEqual((self.root/"Build-Docs.cmd").read_bytes(), b"@echo user")
        self.assertTrue(self.cli.exists())
        self.assertNotIn("Build-Docs.cmd", json.loads(state.read_bytes())["files"])

    def test_reimport(self):
        self.sample()
        self.put(self.a, self.body)
        private = self.cat["documents"][3]
        image = private["source"].rsplit("/", 1)[0]+"/private.png"
        self.put(image, PNG+b"private")
        private.update(classification="restricted", assets=[image])
        self.put(CAT, self.cat)
        pages = Path(self.call(self.cli, "build", *self.args[:-1], "restricted")["folder"])
        args = [*self.args[:-1], "customer"]
        self.call(self.cli, "build", *args)
        self.put("deploy/config/delivery.json", {"manuals": ["approved/guide.txt"]})
        for path in (self.root/self.b, self.root/image, pages/"README.html",
                     pages/"04_开发人员文档/README.html", self.root/CAT):
            with self.subTest(name=path.name):
                self.put("approved/guide.txt", path.read_bytes())
                self.call(self.cli, "archive", *args, "--dry-run", fail=True, readonly=True)
        self.put("approved/guide.txt", "publication-ready guide")
        plan = self.call(self.cli, "archive", *args, "--dry-run", readonly=True)
        self.assertEqual(plan["status"], "PLAN")
        self.put("approved/交付中心", "reserved")
        self.put("deploy/config/delivery.json", {"manuals": ["approved/交付中心"]})
        self.call(self.cli, "archive", *args, "--dry-run", fail=True, readonly=True)

    def test_payload_audience(self):
        self.sample()
        self.put(self.a, self.body)
        self.put("dist/manual.txt", (self.root/self.b).read_bytes())
        r = self.call(self.root/"deploy/release_build.py", "--collect", "--stage", "development", "--version", "1.0.1")
        args = ["--release", r["release"], "--type", "internal", "--audience", "customer"]
        self.call(self.cli, "build", *args)
        self.call(self.cli, "archive", *args, "--dry-run", fail=True, readonly=True)

    def test_external_pins(self):
        self.sample()
        self.review()
        r = self.call(self.cli, "archive", *self.args, *self.approval)
        dest = Path(r["folder"])
        verify = dest/"03_一键部署工具/verify_package.py"
        self.call(verify, "--docs-sha256", self.pin, fail=True, readonly=True)
        self.call(self.delivery, "--verify", dest, "--docs-sha256", self.pin, fail=True, readonly=True)
        self.call(verify, "--docs-sha256", self.pin, "--sums-sha256", r["sums_sha256"], readonly=True)
        checksums = dest/"SHA256SUMS.txt"
        entries = checksums.read_bytes().splitlines(keepends=True)
        checksums.write_bytes(b"".join(reversed(entries)))
        self.call(verify, "--docs-sha256", self.pin, "--sums-sha256",
                  hashlib.sha256(checksums.read_bytes()).hexdigest(), readonly=True)
        checksums.write_bytes(b"".join(entries + entries[:1]))
        self.call(verify, "--docs-sha256", self.pin, "--sums-sha256",
                  hashlib.sha256(checksums.read_bytes()).hexdigest(), readonly=True, fail=True)
        self.put(dest/"04_配置文件模板/deploy.example.json", "{}")
        sums = dest/"SHA256SUMS.txt"
        self.put(sums, "".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.relative_to(dest).as_posix()+"\n"
                 for p in sorted(dest.rglob("*")) if p.is_file() and p != sums))
        self.call(self.cli, "archive", *self.args, *self.approval, fail=True, readonly=True)
        self.call(verify, "--docs-sha256", self.pin, "--sums-sha256", r["sums_sha256"], readonly=True, fail=True)

    def test_legacy_delivery_tools(self):
        self.call(*self.init)
        self.put("dist/app.txt", "demo")
        self.put("deploy/config/build.json", {"product": "demo", "artifacts": [{"pattern": "dist"}]})
        release = self.call(self.root/"deploy/release_build.py", "--collect", "--stage", "development",
                            "--version", "1.0.0")["release"]
        core = self.root/"deploy/kit_core.py"
        self.put(core, core.read_text("utf8") + "\n_current = verify_release\n"
                 "def verify_release(directory): return _current(directory)\n")
        result = self.call(self.delivery, "--release", release, "--type", "internal", "--dry-run", readonly=True)
        self.assertEqual(result["status"], "PLAN")

        # A partial opt-in upgrade must stop with a usable diagnostic.
        self.call(*self.manage, "--upgrade", "--docs-profile", "standard", fail=True, readonly=True)
        self.put(core, (KIT/"templates/deploy/kit_core.py").read_bytes())
        self.call(*self.manage, "--upgrade", "--docs-profile", "standard")
        self.put("deploy/verify_package.py", "def verify_package(folder): return {}\n")
        error = self.call(self.delivery, "--release", release, "--type", "internal", "--audience",
                          "internal", "--dry-run", fail=True, readonly=True)
        self.assertIn("增强登记检查", error["reason"])

    def test_receipt_fields(self):
        self.sample()
        self.review()
        path = self.root/"docs/review.json"
        record = json.loads(path.read_bytes())
        for value in ("20260101", "2026-W01-4", "2099-12-31"):
            self.put(path, dict(record, date=value))
            with self.subTest(value=value):
                self.call(self.cli, "archive", *self.args, "--review", "docs/review.json", "--review-sha256",
                          hashlib.sha256(path.read_bytes()).hexdigest(), fail=True, readonly=True)
        self.put("report.json", '{"status":"FAIL","status":"PASS"}')
        command = ("from quality_gate import deployment_proof; from pathlib import Path; "
                   "deployment_proof(None, {}, Path('../report.json'), receipt=True)")
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", command],
                                cwd=self.root/"deploy", capture_output=True, encoding="utf8", timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("重复字段", result.stderr)
        manifest = Path(self.args[1])/"manifest.json"
        self.put(manifest, b'{"status":"FAIL",'+manifest.read_bytes().split(b"{", 1)[1])
        self.call(self.cli, "build", *self.args, "--dry-run", fail=True, readonly=True)

    def test_doc_skills(self):
        names = {"doc-plan", "doc-maintain", "doc-check"}
        self.call(*self.init, "--all")
        def skills():
            return {p.parent.name for p in self.root.glob(".agents/skills/*/SKILL.md")}
        old = skills()
        self.assertFalse(old & names)
        self.call(*self.manage, "--upgrade", readonly=True)
        self.assertEqual(skills(), old)
        self.call(*self.manage, "--upgrade", "--docs-profile", "light", "--backup")
        self.assertEqual(skills(), old | names)
        for name in names:
            self.assertIn("$"+name, (self.root/"AGENTS.md").read_text("utf8"))
        self.call(*self.manage, "--upgrade", readonly=True)
        restore = max((self.root/".ai-kit/backups").glob("*.json")).stem
        self.call(*self.manage, "--restore", restore)
        self.assertEqual(skills(), old)
        self.assertFalse((self.root/"Audit-Docs.cmd").exists())

    def test_doc_skill_sync(self):
        content = "---\nname: doc-plan\ndescription: Local planning\n---\nshared-only\n"
        self.put(self.tmp/"home/skills/doc-plan/SKILL.md", content)
        self.enable("strict")
        plan = self.root/".agents/skills/doc-plan/SKILL.md"
        self.assertFalse(plan.exists())
        sync = [KIT/"sync_ai_rules.py", "--project-root", self.root, "--targets", "windsurf",
                "--skill-mode", "on-demand", "--json"]
        rows = self.call(*sync)
        self.assertTrue(any(r["status"] == "WARN" and "doc-plan" in r["message"] for r in rows))
        shared = self.root/".windsurfrules"
        self.assertNotIn("shared-only", shared.read_text("utf8"))
        self.call(*self.init, "--skill-policy", "local")
        self.call(*sync)
        self.call(*sync, readonly=True)
        guide = shared.read_text("utf8").split("## 按需读取技能")[-1]
        self.assertIn(".agents/skills/<name>/SKILL.md", guide)
        self.assertIn("doc-plan", guide.split("可用技能 ")[1].split())
        self.assertEqual(plan.read_bytes(), (KIT/"templates/skills/doc-plan.md").read_bytes())
        self.put(plan, content)
        self.call(*self.manage, "--upgrade", "--force")
        self.assertEqual(plan.read_text("utf8"), content)
        self.put(".agents/skills/alias/SKILL.md", content)
        self.call(*sync, fail=True, readonly=True)

    def test_doc_inventory(self):
        command = [*self.manage, "--audit-docs"]
        self.put("deploy/delivery.py", "raise RuntimeError('must never import')")
        self.put("deliverables/08_交付归档/history.md", "past")
        self.put("Open-Docs.cmd", "user")
        report = self.call(*command, "--dry-run", readonly=True)[0]
        self.assertEqual(report["registration"], "absent")
        self.assertIn("Open-Docs.cmd", report["conflicts"])
        self.assertIn("deliverables", report["conflicts"])
        self.assertNotIn("history.md", str(report))
        self.call(*self.init, "--docs-profile", "standard", "--force", fail=True, readonly=True)
        self.call(*command, "--backup", fail=True, readonly=True)

    def test_doc_audit(self):
        self.enable()
        audit = [self.cli, "audit", "--audience", "internal"]
        result = self.call(*audit, "--dry-run", fail=True, readonly=True)
        self.assertIn("DOC_DRAFT", str(result))
        for row in self.cat["documents"]:
            self.put(row["source"], "# Scope\n")
        self.put("Audit-Docs.cmd", "user")
        result = self.call(*audit, fail=True, readonly=True)
        self.assertIn("DOC_TOOL", str(result))
        self.call(*self.manage, "--upgrade", "--force", fail=True, readonly=True)
        self.call(*self.manage, "--registration", "--require-docs", fail=True, readonly=True)
        self.call(*self.manage, "--uninstall")
        self.assertEqual((self.root/"Audit-Docs.cmd").read_bytes(), b"user")

    def impact_sample(self):
        self.sample()
        rules = []
        for i, subject in enumerate(("scope", "design", "operations", "interface", "site", "regression", "limits")):
            row = self.cat["documents"][i]
            row.update(chapters=[subject], requirements=["REQ-81"], tests=["TEST-81"])
            self.put(row["source"], "# "+subject+"\n\nBatch amount.\n")
            rules.append(dict(path="src/amount.py", document=row["id"], chapter=subject,
                              requirement="REQ-81", test="TEST-81"))
        self.put(CAT, self.cat)
        self.mapping = "docs/engineering/document-impact.json"
        self.changes = "docs/engineering/doc-changes.json"
        self.table = dict(schemaVersion=1, product=self.cat["product"], edition=self.cat["edition"], rules=rules)
        self.put(self.mapping, self.table)
        self.put(self.changes, {"files": ["src/amount.py"]})
        self.audit = [self.cli, "audit", "--changes", self.changes, "--audience"]

    def test_document_impact(self):
        self.impact_sample()
        result = self.call(*self.audit, "internal", readonly=True)
        self.assertEqual(result["status"], "PLAN")
        self.assertEqual({r["chapter"] for r in result["affected"]},
                         {"scope", "design", "operations", "interface", "site", "regression", "limits"})
        self.assertTrue(result["full_gate_required"])
        self.assertFalse(result["executed"])
        self.put(self.changes, {"files": ["src/amount.py", "api/unknown.py"]})
        result = self.call(*self.audit, "internal", readonly=True, fail=True)
        self.assertEqual(result["unmapped"], [2])
        self.assertEqual(result["status"], "REVIEW")
        self.put(self.changes, {"files": [self.a]})
        result = self.call(*self.audit, "internal", readonly=True)
        self.assertEqual(result["affected"][0]["reason"], "source")
        self.put(self.changes, {"files": ["new.md"]})
        self.call(*self.audit, "internal", readonly=True, fail=True)

    def test_document_impact_scope(self):
        self.impact_sample()
        self.put(self.b, "internal notes only")
        report = self.call(*self.audit, "customer", readonly=True)
        self.assertEqual(len(report["affected"]), 5)
        for word in ("src/", "DOC-04", "interface", "design", "internal notes", "04_", str(self.root)):
            self.assertNotIn(word, str(report))
        self.put(self.changes, {"files": [self.b]})
        result = self.call(*self.audit, "customer", fail=True, readonly=True)
        self.assertNotIn("04_", str(result))
        self.call(*self.audit, "internal", fail=True, readonly=True)
        self.put(self.changes, {"files": ["src/amount.py"]})
        self.put(self.a, "# renamed\n")
        self.call(*self.audit, "customer", fail=True, readonly=True)

    def test_document_impact_invalid(self):
        self.impact_sample()
        for key, value in (("edition", "other"), ("product", "other"), ("schemaVersion", True),
                           ("rules", self.table["rules"]*2)):
            self.put(self.mapping, dict(self.table, **{key: value}))
            self.call(*self.audit, "internal", fail=True, readonly=True)
        for key, value in (("test", "TEST-8"), ("document", "missing"), ("chapter", "unknown"),
                           ("requirement", "REQ-8"), ("path", "../private")):
            self.put(self.mapping, dict(self.table, rules=[dict(self.table["rules"][0], **{key:value})]))
            self.call(*self.audit, "internal", fail=True, readonly=True)
        self.put(self.mapping, self.table)
        for raw in ('{"files":[],"files":["src/amount.py"]}', {"files":[]}, {"files":["../outside"]},
                    {"files":["src/amount.py"]*2}, {"files":["./a"]}):
            self.put(self.changes, raw)
            self.call(*self.audit, "internal", fail=True, readonly=True)
        self.put(self.changes, {"files":["src/amount.py"]})
        (self.root/self.mapping).unlink()
        result = self.call(*self.audit, "internal", fail=True, readonly=True)
        self.assertEqual(result["status"], "REVIEW")

    def test_documents_open(self):
        self.sample()
        args = [self.cli, "open", *self.args]
        missing = self.call(*args, "--dry-run", fail=True, readonly=True)
        self.assertIn("build", str(missing))
        home = Path(self.call(self.cli, "build", *self.args)["folder"])/"README.html"
        r = self.call(*args, "--dry-run", "--launch", readonly=True)
        self.assertEqual(Path(r["home"]), home)
        self.assertFalse(r["opened"])
        self.assertFalse(self.call(*args, readonly=True)["opened"])
        self.put(home, "changed")
        self.call(*args, "--dry-run", readonly=True, fail=True)

    def test_document_no_skills(self):
        self.sample()
        disabled = self.root/".agents/skills"
        disabled.rename(self.root/"unavailable")
        (self.root/".ai-kit/manifest.json").unlink()
        r = self.call(self.cli, "audit", "--audience", "internal", readonly=True)
        self.assertEqual(r["ownership"], "unknown")
        self.call(self.cli, "build", *self.args)
        self.call(self.cli, "check", *self.args, readonly=True)
        for name in ("Build-Docs", "Check-Docs", "Build-Delivery", "Open-Docs", "Audit-Docs"):
            text = (self.root/(name+".cmd")).read_text("utf8")
            self.assertIn('"%~dp0scripts\\documents\\main.py"', text)
            self.assertIn("exit /b %result%", text)

    def test_doc_reserved_inputs(self):
        for name in ("document-impact.json", "doc-changes.json"):
            path = "docs/engineering/"+name
            original = self.put(path, "existing owner")
            row = self.call(*self.manage, "--audit-docs", readonly=True)[0]
            self.assertIn(path, row["conflicts"])
            self.call(*self.init, "--docs-profile", "light", "--force", fail=True, readonly=True)
            original.unlink()
        self.impact_sample()
        args = [*self.args[:-1], "customer"]
        self.call(self.cli, "build", *args)
        self.put("deploy/config/delivery.json", {"manuals":["approved/manual.txt"]})
        for original in (self.mapping, self.changes):
            self.put("approved/manual.txt", (self.root/original).read_bytes())
            self.call(self.cli, "archive", *args, "--dry-run", fail=True, readonly=True)

    def test_doc_registry_types(self):
        self.sample()
        state = self.root/".ai-kit/manifest.json"
        raw = state.read_bytes()
        for value in (False, {"catalog":"other"}, {"schemaVersion":True}, {"schemaVersion":1.0}):
            manifest = json.loads(raw)
            if value is False:
                manifest["config"]["documents"] = False
            else:
                manifest["config"]["documents"].update(value)
            self.put(state, manifest)
            with self.subTest(value=value):
                self.call(*self.manage, "--audit-docs", fail=True, readonly=True)
                self.call(self.cli, "audit", "--audience", "internal", fail=True, readonly=True)
                self.call(*self.manage, "--registration", "--require-docs", fail=True, readonly=True)

    def test_doc_error_redaction(self):
        self.impact_sample()
        self.call(self.cli, "audit", "--changes=", "--audience", "customer", fail=True, readonly=True)
        self.call(self.cli, "audit", "--changes", self.mapping, "--audience", "customer", fail=True, readonly=True)
        secret = "src/private/plugin.py"
        self.cat["documents"][2]["chapters"] = [secret]
        self.table["rules"][2]["chapter"] = secret
        self.put(self.mapping, self.table)
        self.put(CAT, self.cat)
        result = self.call(*self.audit, "customer", fail=True, readonly=True)
        self.assertNotIn(secret, str(result))
        self.assertFalse(result.get("affected"))
        self.put(self.a, "[待编写]")
        self.assertNotIn(secret, str(self.call(*self.audit, "customer", fail=True, readonly=True)))

    def test_doc_shared_checkout(self):
        self.enable()
        self.put("AGENTS.md", "Project rules\n")
        for name in ("doc-plan","doc-maintain","doc-check"):
            (self.root/".agents/skills"/name/"SKILL.md").unlink()
        (self.root/".ai-kit/manifest.json").unlink()
        before = tree(self.tmp)
        command = ("from common.kit import Plan,distribute; from pathlib import Path; import sys,json; "
                   "plan=Plan(Path(sys.argv[1]),None); "
                   "distribute(plan,['windsurf'],skill_mode='on-demand',check_shared=True); "
                   "print(json.dumps(plan.rows))")
        rows = json.loads(subprocess.check_output([sys.executable,"-B","-c",command,str(self.root)],cwd=KIT))
        for name in ("doc-plan","doc-maintain","doc-check"):
            self.assertTrue(any(r["status"]=="WARN" and name in r["message"] for r in rows))
        self.assertEqual(tree(self.tmp),before)

    def test_doc_duplicate_skills(self):
        data = "---\nname: doc-plan\ndescription: Shared\n---\n"
        for name in ("first", "second"):
            self.put(self.tmp/"home/skills"/name/"SKILL.md", data + "custom")
        self.put(self.tmp/"home/skills/check/SKILL.md", data.replace("doc-plan","doc-check"))
        rows = self.call(*self.init, "--docs-profile", "light")
        for name in ("doc-plan", "doc-check"):
            self.assertTrue(any(r["status"]=="WARN" and name in r["message"] for r in rows))
            self.assertFalse((self.root/".agents/skills"/name/"SKILL.md").exists())

    def test_document_entrypoints(self):
        self.sample()
        self.call(self.cli, "build", *self.args)
        for action, wrapper, options in (
                ("audit", "Audit-Docs", ["--audience", "internal"]),
                ("open", "Open-Docs", [*self.args, "--launch"]),
                ("check", "Check-Docs", self.args),
                ("build", "Build-Docs", self.args),
                ("archive", "Build-Delivery", self.args)):
            with self.subTest(action=action):
                args = ["-NoPause", "--dry-run", *options]
                expected = self.call(self.cli, action, *args, readonly=True)
                if os.name == "nt":
                    before = tree(self.tmp)
                    raw = subprocess.check_output([str(self.root/(wrapper+".cmd")), *args],
                                                  cwd=self.tmp, timeout=60)
                    self.assertEqual(json.loads(raw), expected)
                    self.assertEqual(tree(self.tmp), before)
        for action in ("audit", "open"):
            invalid = [action, "--audience", "internal", "--audience", "customer"]
            result = subprocess.run([sys.executable, "-B", self.cli, *invalid],
                                    cwd=self.tmp, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 2)
        self.put(self.a, "![x](assets/absent.png)")
        self.call(self.cli, "audit", "--audience", "internal", readonly=True, fail=True)
        if os.name == "nt":
            for command, options in (("Audit-Docs", ["--audience", "internal"]), ("Open-Docs", self.args)):
                result = subprocess.run([str(self.root/(command+".cmd")), "-NoPause", *options],
                                        cwd=self.tmp, capture_output=True, timeout=60)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(json.loads(result.stdout)["status"], "FAIL")

    def test_document_payload_inputs(self):
        self.impact_sample()
        for version, path in (("1.0.1", self.changes), ("1.0.2", self.mapping)):
            self.put("dist/manual.txt", (self.root/path).read_bytes())
            r = self.call(self.root/"deploy/release_build.py", "--collect", "--stage", "development",
                          "--version", version)
            args = ["--release", r["release"], "--type", "internal", "--audience", "customer"]
            self.call(self.cli, "build", *args)
            result = self.call(self.cli, "archive", *args, "--dry-run", fail=True, readonly=True)
            self.assertIn("DOC_SCOPE", result["reason"])

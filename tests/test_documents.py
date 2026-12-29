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

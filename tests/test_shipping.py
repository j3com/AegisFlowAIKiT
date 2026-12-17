from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

KIT = Path(__file__).resolve().parents[1]


def save(p, data):
    p.write_text(json.dumps(data), encoding="utf-8")


class Shipping(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.root = self.work/"项目 with space"
        self.root.mkdir()
        self.site = self.work/"site"
        self.tools = self.root/"deploy"
        self.cfg = self.tools/"config"
        self.init()
        (self.root/"test_sample.py").write_text("import unittest\nclass Case(unittest.TestCase):\n def test_smoke(self): self.assertTrue(True)\n")
        self.build_cfg = {"product": "demo", "commands": [["{python}", "compile_app.py"]],
                          "artifacts": [{"pattern": "dist"}]}
        save(self.cfg/"build.json", self.build_cfg)
        (self.root/"compile_app.py").write_text(
            "from pathlib import Path\nPath('dist').mkdir(exist_ok=True)\n"
            "Path('dist/app.txt').write_bytes(Path('input.txt').read_bytes())\n", encoding="utf-8")
        self.settings = {"product": "demo", "stage": "development", "root": str(self.site), "type": "files",
                         "checks": [{"type": "file", "path": "app.txt"}]}
        save(self.cfg/"deploy.json", {"environments": {"test": self.settings}})
        self.params = ["--env", "test"]
        self.apply = [*self.params, "--apply", "--confirm", "test"]

    def init(self):
        subprocess.run([sys.executable, "-B", KIT/"init_ai_kit.py", "--stack", "general",
                        "--all", "--project-root", self.root], check=True, capture_output=True)

    def cli(self, name, *args, ok=True, tools=None):
        if name == "release_build":
            args = (*args, "--stage", "development")
        if name == "delivery" and "--verify" not in args:
            args = (*args, "--type", "internal")
        output = subprocess.run([sys.executable, "-B", (tools or self.tools)/(name+".py"), *args],
                                capture_output=True, encoding="utf-8", cwd=self.work, timeout=40)
        self.assertEqual(output.returncode == 0, ok, (name, output.stdout, output.stderr))
        return json.loads(output.stdout)

    def build(self, v="1.0.0"):
        (self.root/"input.txt").write_text(v)
        r = self.cli("release_build", "--version", v)
        path = Path(r["release"])
        self.assertEqual((path/"payload/app.txt").read_text(), v)
        self.assertEqual(hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest(), r["manifest_sha256"])
        return path

    def test_build_plan_and_config(self):
        self.init()
        self.assertEqual(json.loads((self.cfg/"build.json").read_bytes()), self.build_cfg)
        self.cli("release_build", "--version", "1.0.0", "--dry-run")
        self.assertFalse((self.root/".ai-output").exists())
        self.assertFalse((self.root/"dist").exists())
        self.cli("release_build", "--version", "1.0.0", ok=False)
        self.assertFalse((self.root/".ai-output/releases/demo-1.0.0").exists())
        self.build()
        self.cli("release_build", "--version", "1.0.0", ok=False)

    def test_protected(self):
        rel = self.build()
        self.cli("deploy", "--release", rel, *self.params)
        self.cli("check_environment", "--release", rel, *self.params)
        self.cli("deploy", "--release", rel, *self.params, "--apply", ok=False)
        self.assertFalse(self.site.exists())
        self.site.mkdir()
        (self.site/"unrelated").write_text("mine")
        self.cli("deploy", "--release", rel, *self.apply, ok=False)
        self.assertEqual((self.site/"unrelated").read_text(), "mine")

    def test_upgrade_rollback_and_uninstall(self):
        first = self.build()
        self.cli("deploy", "--release", first, *self.apply)
        self.assertTrue(self.cli("deploy", "--release", first, *self.apply)["unchanged"])
        settings = self.site/"config"/"site.conf"
        settings.write_text("custom")
        second = self.build("1.1.0")
        r = self.cli("deploy", "--release", second, *self.apply)
        self.assertIn("previous", r)
        self.assertTrue(Path(r["report"]).exists())
        self.cli("health_check", "--release", second, *self.params)
        self.cli("health_check", "--release", first, *self.params, ok=False)
        self.cli("rollback", *self.apply)
        self.assertEqual((self.site/"current/payload/app.txt").read_text(), "1.0.0")
        self.cli("uninstall", *self.apply)
        self.assertFalse((self.site/"current").exists())
        self.assertEqual(settings.read_text(), "custom")

    def test_automatic_recovery(self):
        (self.root/"dist").mkdir()
        with (self.root/"compile_app.py").open("a") as f:
            f.write("if Path('input.txt').read_text() == '1.0.0': Path('dist/required').write_text('original')\n")
        first = self.build()
        self.cli("deploy", "--release", first, *self.apply)
        (self.root/"dist/required").unlink()
        second = self.build("2.0.0")
        self.settings["checks"] = [{"type": "file", "path": "required"}]
        save(self.cfg/"deploy.json", {"environments": {"test": self.settings}})
        self.cli("deploy", "--release", second, *self.apply, ok=False)
        report = sorted((self.root/".ai-output/reports").glob("*.json"))[-1]
        self.assertEqual(json.loads(report.read_bytes())["recovery"], "RESTORED")
        self.assertEqual((self.site/"current/payload/app.txt").read_text(), "1.0.0")

    def test_checksum(self):
        rel = self.build()
        (rel/"payload/app.txt").write_text("altered")
        self.cli("deploy", "--release", rel, *self.apply, ok=False)
        self.cli("delivery", "--release", rel, ok=False)
        self.assertFalse(self.site.exists())

    def test_delivery_offline(self):
        rel = self.build()
        (self.root/"manual.md").write_text("Manual")
        save(self.cfg/"delivery.json", {"manuals": ["manual.md"]})
        r = self.cli("delivery", "--release", rel)
        archive = Path(r["zip"])
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), r["sha256"])
        with zipfile.ZipFile(archive) as z:
            z.extractall(self.work/"offline")
        folder = self.work/"offline"/Path(r["folder"]).name
        self.cli("delivery", "--verify", folder)
        self.cli("verify_package", tools=folder/"03_一键部署工具")
        self.assertTrue((folder/"06_使用说明书/manual.md").exists())
        tools = folder/"03_一键部署工具"
        self.cli("deploy", "--config", self.cfg/"deploy.json", *self.apply, tools=tools)
        self.cli("health_check", "--config", self.cfg/"deploy.json", *self.params, tools=tools)
        self.assertEqual((self.site/"current/payload/app.txt").read_text(), "1.0.0")

    def test_blocks_secrets(self):
        rel = self.build()
        (self.root/"creds.json").write_text('{"password":"placeholder"}')
        for path in ["creds.json", "../input.txt", "compile_app.py"]:
            save(self.cfg/"delivery.json", {"examples": [path]})
            self.cli("delivery", "--release", rel, ok=False)
        self.assertFalse((self.root/".ai-output/delivery").exists())

    def test_invalid_or_empty_input(self):
        self.cli("release_build", "--collect", "--version", "1.2.0", ok=False)
        self.build_cfg["artifacts"][0]["pattern"] = "../*"
        save(self.cfg/"build.json", self.build_cfg)
        self.cli("release_build", "--collect", "--version", "1.2.0", ok=False)

    def test_ssh_plan(self):
        rel = self.build()
        save(self.cfg/"deploy.json", {"environments": {"test": {
            "product": "demo", "stage": "development", "type": "ssh", "host": "demo.invalid",
            "environment": "edge", "script": "/opt/kit/deploy.py", "config": "/etc/kit/site.json"}}})
        if shutil.which("ssh") and shutil.which("scp"):
            self.assertEqual(self.cli("deploy", "--release", rel, *self.params)["status"], "PLAN")
        self.assertFalse(self.site.exists())

    def test_version_disagreement(self):
        (self.root/"VERSION").write_text("1.1.1")
        self.cli("release_build", "--version", "1.1.2", "--dry-run", ok=False)


    def test_isolated_recovery(self):
        for version in ("1.0.0", "2.0.0"):
            report = self.cli("deploy", "--release", self.build(version), *self.apply)
        (self.site/"current/payload/app.txt").write_text("corrupt")
        self.cli("health_check", *self.params, ok=False)
        self.cli("rollback", *self.apply, ok=False)
        (self.site/"current").rename(self.work/"quarantine")
        self.cli("rollback", *self.apply, "--backup-id", report["previous"])
        self.assertEqual(self.cli("health_check", *self.params)["version"], "1.0.0")

    def test_windows_launcher_cancel(self):
        rel = self.build()
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", self.tools/"launcher.py"],
                                input=f"\ntest\n{rel}\n\n", encoding="utf-8", capture_output=True)
        self.assertIn("PLAN", result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.site.exists())

    def test_manifest_digest(self):
        self.cli("deploy", "--release", self.build(), *self.apply, "--manifest-sha256", "0"*64, ok=False)
        self.assertFalse(self.site.exists())

    def test_adapters(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(self.tools)] + sys.path):
            import adapters
            import site_install
        settings = {"type": "systemd", "unit": "site.service"}
        with patch.object(site_install, "run_command", return_value="web") as call:
            site_install.service(settings, self.site, "start")
            call.assert_called_with(["systemctl", "restart", "site.service"])
            site_install.service({"type": "nginx"}, self.site, "start")
            call.assert_called_with(["systemctl", "reload", "nginx"])
            (self.site/"payload").mkdir(parents=True)
            (self.site/"payload/compose.yaml").write_text("services: {}")
            site_install.service({"type":"compose", "project":"site", "services":["web"]}, self.site, "status")
            self.assertEqual(call.call_args.args[0][:4], ["docker", "compose", "-p", "site"])
        rel = self.build()
        (rel/"payload/app.txt").rename(rel/"payload/app.apk")
        cert = "a"*64
        metadata = {"type": "apk", "package":"org.example", "versionCode":"10", "certificate_sha256":cert}
        fake = {"product":"demo", "android":{"app.apk":metadata}, "version":"1.0.0", "files":{"app.apk":{}}}
        cfg = {"product":"demo", "serial":"TEST", "application_id":"org.example", "certificate_sha256":cert}
        outputs = ["certificate SHA-256 digest: " + cert, "package: name='org.example' versionCode='10' versionName='1.0.0'",
                   "device", "Success", "versionCode=10 versionName=1.0.0",
                   "package:/data/app/lab/base.apk",
                   hashlib.sha256((rel/"payload/app.apk").read_bytes()).hexdigest()+"  /data/app/lab/base.apk"]
        with patch.object(adapters, "verify_release", return_value=fake), patch.object(adapters.shutil, "which", return_value="test"), patch.object(adapters, "run_command", side_effect=outputs) as run:
            report = {}
            adapters.android("install", cfg, rel, report, True)
            self.assertTrue(report["installed"])
            self.assertEqual(report["device_identity"], "MATCH")
            run.side_effect = outputs[:3]+outputs[4:-1]+["0"*64+"  /data/app/lab/base.apk"]
            with self.assertRaisesRegex(ValueError, "设备 APK 摘要"):
                adapters.android("verify", cfg, rel, {}, True)
            self.assertEqual(run.call_args_list[3].args[0][:5], ["adb", "-s", "TEST", "install", "-r"])

    def test_http_and_port_health(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ready")

        with ThreadingHTTPServer(("127.0.0.1", 0), Endpoint) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                port = server.server_port
                self.settings["checks"] = [
                    {"type": "http", "url": f"http://127.0.0.1:{port}/health", "contains": "ready"},
                    {"type": "tcp", "host": "127.0.0.1", "port": port}]
                save(self.cfg/"deploy.json", {"environments": {"test": self.settings}})
                r = self.cli("deploy", "--release", self.build(), *self.apply)
                self.assertEqual(r["checks"], ["files", "http", "tcp"])
                self.settings["checks"][0]["contains"] = "not ready"
                save(self.cfg/"deploy.json", {"environments": {"test": self.settings}})
                self.cli("health_check", *self.params, ok=False)
            finally:
                server.shutdown()

    def test_reject_renamed_archive(self):
        with zipfile.ZipFile(self.root/"release.aab", "w") as archive:
            archive.writestr("not-a-bundle", "sample")
        self.build_cfg["artifacts"] = [{"pattern": "*.aab"}]
        save(self.cfg/"build.json", self.build_cfg)
        r = self.cli("release_build", "--version", "1.2.3", "--collect", ok=False)
        self.assertIn("BundleConfig", r["reason"])

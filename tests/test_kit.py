from pathlib import Path
import base64
import hashlib
import json
import os
import subprocess
import sys
from kit_sandbox import workspace
import unittest
from unittest.mock import patch
from argparse import Namespace

from common.environment import VERSION
from common.file_ops import Plan, safe
from common.kit import project
from templates.themes.colors import THEMES, contrast
from templates.ui import STACKS
import doctor_release as dr

KIT = Path(__file__).resolve().parents[1]
INIT = "init_ai_kit"
SYNC = "sync_ai_rules"
MANAGE = "manage_ai_kit"
DOCTOR = "doctor_release"
WEB = ("--stack", "web", "--theme", "teal", "--all")


class KitTest(unittest.TestCase):
    def setUp(self):
        self.root = workspace(self)
        env = patch.dict(os.environ, CODEX_HOME=str(self.root/"home"), PYTHONIOENCODING="gbk",
                         GIT_CONFIG_COUNT="0", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                         GIT_AUTHOR_NAME="Kit Test", GIT_COMMITTER_NAME="Kit Test",
                         GIT_AUTHOR_EMAIL="kit@example.invalid", GIT_COMMITTER_EMAIL="kit@example.invalid")
        env.start()
        self.addCleanup(env.stop)
        self.args = Namespace(project_root=self.root, force=False, backup=False, dry_run=False)

    def cmd(self, *cmd, ok=True):
        result = subprocess.run(cmd, cwd=self.root, capture_output=True, timeout=60, encoding="utf-8", errors="replace")
        self.assertEqual(result.returncode == 0, ok, (cmd, result.stdout, result.stderr))
        return result.stdout.strip()

    def kit(self, script, *args, ok=True):
        return json.loads(self.cmd(sys.executable, "-B", KIT/(script + ".py"), *args, "--json", ok=ok))

    def git(self, *args, **kw):
        return self.cmd("git", *args, **kw)

    def seed(self):
        self.git("init", "-q")
        (self.root/"base").write_text("ok")
        self.git("add", "base")
        self.git("commit", "-m", "feat: first commit")

    def registration(self, ok=True, *extra):
        def inventory():
            return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                    for p in self.root.rglob("*")}
        before = inventory()
        rows = self.kit(MANAGE, "--registration", *extra, ok=ok)
        self.assertEqual(inventory(), before)
        return rows

    def newer_manifest(self, version=None):
        self.kit(INIT, "--stack", "general", "--all")
        path = self.root/".ai-kit/manifest.json"
        state = json.loads(path.read_bytes())
        major, minor, _ = map(int, VERSION.split("."))
        state["version"] = version if version is not None else f"{major}.{minor + 10}.0"
        path.write_text(json.dumps(state), encoding="utf-8")
        return path

    def assert_version_blocked(self, script, *args):
        def inventory():
            return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                    for p in self.root.rglob("*")}
        before = inventory()
        rows = self.kit(script, *args, ok=False)
        self.assertEqual(inventory(), before)
        self.assertEqual([r["status"] for r in rows], ["FAIL"])
        self.assertIn("清单版本", rows[0]["message"])

    def test_manifest_guard_writes(self):
        self.newer_manifest()
        for script, args in [(MANAGE, ["--upgrade"]), (MANAGE, ["--uninstall"]),
                             (INIT, ["--stack", "web"]), (SYNC, ["--targets", "claude"]),
                             ("install_ui_verify_skill", ["--scope", "project"])]:
            for flags in (["--dry-run"], ["--backup", "--force"]):
                with self.subTest(script=script, args=args, flags=flags):
                    self.assert_version_blocked(script, *args, *flags)

    def test_manifest_guard_both(self):
        self.newer_manifest()
        self.kit("install_global_codex")
        self.assert_version_blocked(MANAGE, "--scope", "both", "--uninstall")
        self.assert_version_blocked("install_handover_skill", "--scope", "both")

    def test_manifest_guard_read_and_recover(self):
        path = self.newer_manifest()
        initial = path.read_bytes()
        self.kit(MANAGE, "--skills")
        self.assertEqual(self.registration()[0]["status"], "PASS")
        snaps = self.root/".ai-kit/backups"
        before = set(snaps.iterdir())
        self.kit(MANAGE, "--backup")
        snap, = set(snaps.iterdir()) - before
        self.assertEqual(path.read_bytes(), initial)
        self.kit(MANAGE, "--restore", snap.stem, "--dry-run")
        self.kit(MANAGE, "--restore", snap.stem)
        self.assertEqual(path.read_bytes(), initial)

    def test_manifest_guard_numbers(self):
        major, minor, patch_number = map(int, VERSION.split("."))
        path = self.newer_manifest(f"{major}.{minor}.{patch_number + 1}")
        self.assert_version_blocked(MANAGE, "--upgrade")
        state = json.loads(path.read_bytes())
        for version in (f"{major + 1}.0", "broken", 530, None):
            state["version"] = version
            path.write_text(json.dumps(state), encoding="utf-8")
            self.assert_version_blocked(MANAGE, "--upgrade")
        del state["version"]
        path.write_text(json.dumps(state), encoding="utf-8")
        self.assert_version_blocked(MANAGE, "--upgrade")
        for version in ("5.2.99", "5.3", "5.10.0", "6.0", VERSION):
            state["version"] = version
            path.write_text(json.dumps(state), encoding="utf-8")
            self.kit(MANAGE, "--upgrade")
            self.assertEqual(json.loads(path.read_bytes())["version"], VERSION)

    def test_handoff_gate_unregistered(self):
        name = "scripts/context_check.py"
        path = self.root/name
        path.parent.mkdir()
        original = b"from pathlib import Path\nPath('must-not-run').touch()\n# private-marker\n"
        path.write_bytes(original)
        self.kit(INIT, "--stack", "general", "--all")
        rows = self.registration(False)
        self.assertEqual((rows[0]["registration"], rows[0]["covered"], rows[0]["required"]),
                         ("partial", 14, 15))
        self.assertTrue(any(r.get("path") == name and r["record"] == "unregistered"
                            and r["template"] == "different" for r in rows))
        args = (MANAGE, "--upgrade", "--backup")
        preview = self.kit(*args, "--dry-run")
        actual = self.kit(*args)
        self.assertEqual(preview[:-1], actual[:-1])
        self.assertTrue(any(r["status"] == "WARN" and name in r["message"]
                            and "独立备份" in r["message"] for r in preview))
        key = actual[-1]["message"].split()[-1]
        self.assertNotIn(name, json.loads((self.root/f".ai-kit/backups/{key}.json").read_bytes()))
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.root/"must-not-run").exists())
        self.assertNotIn("private-marker", str(rows + actual))

    def test_handoff_gate_drift(self):
        self.kit(INIT, "--stack", "general")
        name = "scripts/context_check.py"
        path = self.root/name
        self.assertEqual(self.registration()[0]["required"], 15)
        original = path.read_bytes()
        path.write_bytes(original.replace(b"\n", b"\r\n"))
        self.assertEqual(self.registration()[1]["template"], "eol")
        path.write_bytes(b"# old checker\n")
        rows = self.registration(False)
        self.assertEqual(rows[1]["template"], "different")
        self.assertEqual(rows[1]["status"], "FAIL")
        path.unlink()
        self.assertEqual(self.registration(False)[1]["template"], "missing")
        path.write_bytes(original)
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        del saved["files"][name]
        state.write_text(json.dumps(saved), encoding="utf-8")
        rows = self.registration(False)
        self.assertEqual(rows[1]["record"], "unregistered")
        self.assertEqual(rows[1]["template"], "match")
        self.assertTrue(any("独立备份" in r["message"] for r in self.kit(MANAGE, "--upgrade", "--dry-run")))

    def test_handoff_gate_legacy_eol(self):
        self.kit(INIT, "--stack", "general")
        name = "scripts/context_check.py"
        path = self.root/name
        current = path.read_bytes()
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        legacy = b"# legacy checker\n"
        saved["files"][name]["sha"] = hashlib.sha256(legacy).hexdigest()
        state.write_text(json.dumps(saved), encoding="utf-8")
        for raw, warn in ((legacy, True), (current, False)):
            path.write_bytes(raw.replace(b"\n", b"\r\n"))
            rows = self.kit(MANAGE, "--upgrade", "--dry-run")
            self.assertEqual(any(name in r["message"] and "--strict" in r["message"]
                                 for r in rows if r["status"] == "WARN"), warn)
            if warn:
                self.assertEqual(self.registration(False)[1]["record"], "eol")

    def test_handoff_gate_retained_files(self):
        self.kit(INIT, "--stack", "general")
        files = {"TASK_INDEX.md": "|编号|目标|状态|详情|\n|---|---|---|---|\n|TASK-42|private-marker|待执行||",
                 "CONTEXT.md": "# private-marker",
                 "scripts/context_check.py": "# private-marker",
                 ".github/workflows/ci-quality-gate.yml": "# private-marker"}
        for name, value in files.items():
            (self.root/name).write_text(value, encoding="utf-8")
        plan = self.kit(MANAGE, "--upgrade", "--dry-run")
        warnings = "\n".join(r["message"] for r in plan if r["status"] == "WARN")
        for token in ("missing_phase", "unknown_focus", "--strict", "ci-quality-gate.yml", "context_check.py"):
            self.assertIn(token, warnings)
        self.assertNotIn("private-marker", warnings)
        self.assertEqual(plan, self.kit(MANAGE, "--upgrade"))
        for name, value in files.items():
            self.assertEqual((self.root/name).read_text(encoding="utf-8"), value)

    def test_handoff_gate_planned_docs(self):
        self.kit(INIT, "--stack", "general")
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        for name in ("CONTEXT.md", "TASK_INDEX.md", "TASK_CONTEXT.md"):
            raw = b"# older seed\n"
            (self.root/name).write_bytes(raw)
            saved["files"][name]["sha"] = hashlib.sha256(raw).hexdigest()
        state.write_text(json.dumps(saved), encoding="utf-8")
        (self.root/"VERIFICATION_CHEATSHEET.md").unlink()
        plan = self.kit(MANAGE, "--upgrade", "--dry-run")
        self.assertFalse(any("交接预检" in r["message"] for r in plan))
        self.assertEqual((self.root/"CONTEXT.md").read_bytes(), b"# older seed\n")
        (self.root/"TASK_CONTEXT.md").write_bytes(b"- [ ] original task\n")
        preview = self.kit(MANAGE, "--upgrade", "--dry-run")
        self.assertIn("missing_focus_id", str(preview))
        self.assertNotIn("missing_phase", str(preview))
        self.assertNotIn("missing_link", str(preview))

    def test_evolution_profiles(self):
        for main, extra, topics in (("web", "backend", ["web", "backend"]),
                                    ("android", "robot", ["android", "ros2"]),
                                    ("robot", "android", ["ros2", "android"]),
                                    ("embedded", "robot", ["embedded", "ros2"])):
            with self.subTest(stack=main, profile=extra):
                root = self.root/(main + "-project")
                self.kit(INIT, "--project-root", root, "--stack", main, "--profile", extra, "--all")
                registered = self.registration(True, "--project-root", root, "--require-evolution")[0]
                self.assertEqual((registered["status"], registered["covered"]), ("PASS", 17))
                # Simulate a teammate without the private manifest.
                (root/".ai-kit/manifest.json").unlink()
                result = json.loads(self.cmd(sys.executable, "-B", root/"scripts/lifecycle.py",
                                             "evolve", "--root", root))
                self.assertEqual(result["sources"], topics+["agent-evals", "harness", "ssdf"])
                self.assertEqual(result["profile"]["stack"], main)
                self.assertEqual(result["profile"]["profile"], extra)
                if main in ("robot", "embedded") or extra == "robot":
                    self.assertGreaterEqual(result["risk_floor"], "L3")
                if main == "web":
                    self.compare_quality_preview(root)
        self.kit(INIT, "--stack", "android", "--role", "robot-edge", "--all")
        declaration = self.root/"deploy/config/governance.json"
        role = json.loads(declaration.read_bytes())
        self.assertEqual(role["roles"], ["robot-edge"])
        self.assertEqual(self.registration(True, "--require-evolution")[0]["status"], "PASS")
        (self.root/"docs/engineering/PROFILE.md").write_text("Local notes", encoding="utf-8")
        profile = json.loads(self.cmd(sys.executable, "-B", "scripts/lifecycle.py", "evolve"))["profile"]
        self.assertEqual(profile["roles"], ["robot-edge"])
        self.assertEqual(profile["profile"], "robot")
        del role["profile"]
        declaration.write_text(json.dumps(role), encoding="utf-8")
        self.assertEqual(self.registration(False, "--require-evolution")[0]["status"], "FAIL")

    def compare_quality_preview(self, root):
        config = root/"deploy/config"
        example, custom = config/"quality.example.json", config/"quality.json"
        gate = [sys.executable, "-B", root/"deploy/quality_gate.py", "--stage", "development"]
        advice = [sys.executable, "-B", root/"scripts/lifecycle.py", "evolve", "--root", root]
        example.write_text(json.dumps(dict(mode="strict", minimum_risk="L4")), encoding="utf-8")
        custom.mkdir()
        planned, suggested = json.loads(self.cmd(*gate)), json.loads(self.cmd(*advice))
        self.assertEqual((planned["status"], planned["policy_source"], planned["risk"]),
                         ("PLAN", "quality.example.json", "L4"))
        self.assertEqual((planned["policy_source"], planned["risk"], planned["mode"]),
                         (suggested["policy_source"], suggested["risk_floor"], suggested["profile"]["mode"]))
        custom.rmdir()
        custom.write_text(json.dumps(dict(mode="standard", minimum_risk="L0", commands=[])), encoding="utf-8")
        for cmd in (gate, advice):
            self.assertEqual(json.loads(self.cmd(*cmd, ok=False))["reason"], "commands 需要对象")

    def test_registration_signoff(self):
        flag = "--require-signoff"
        self.kit("install_handover_skill", "--scope", "project")
        self.registration(False, flag)
        self.kit(MANAGE, "--upgrade", flag, ok=False)
        root = self.root/"fresh"
        args = ("--project-root", root)
        self.kit(INIT, *args, "--stack", "general", "--all")
        for extra, count in (((), 16), (("--require-evolution",), 18)):
            result = self.registration(True, *args, flag, *extra)[0]
            self.assertEqual((result["status"], result["required"], result["covered"]), ("PASS", count, count))
        name = "deploy/acceptance.py"
        (root/name).write_bytes(b"# custom signoff")
        rows = self.registration(False, *args, flag)
        self.assertEqual((rows[1]["path"], rows[1]["template"]), (name, "different"))
        preview = self.kit(MANAGE, *args, "--upgrade", "--dry-run")
        self.assertTrue(any(name in row["message"] and flag in row["message"] for row in preview))
        other = self.root/"existing"
        (other/"deploy").mkdir(parents=True)
        (other/name).write_bytes(b"# legacy signoff")
        self.kit(INIT, "--project-root", other, "--stack", "general", "--all")
        rows = self.registration(False, "--project-root", other, flag)
        self.assertEqual((rows[0]["required"], rows[0]["covered"]), (16, 15))
        self.assertEqual((other/name).read_bytes(), b"# legacy signoff")

    def test_registration_evolution(self):
        self.kit(INIT, "--stack", "backend", "--all")
        flag = "--require-evolution"
        self.assertEqual(self.registration()[0]["required"], 15)
        result = self.registration(True, flag)[0]
        self.assertEqual((result["status"], result["required"], result["covered"]), ("PASS", 17, 17))
        for name in ("scripts/evolution.py", "scripts/frontier.py"):
            with self.subTest(path=name):
                path = self.root/name
                original = path.read_bytes()
                path.write_bytes(original.replace(b"\n", b"\r\n"))
                self.assertEqual(self.registration(True, flag)[1]["template"], "eol")
                path.write_bytes(b"raise RuntimeError('private-marker')\n")
                rows = self.registration(False, flag)
                self.assertNotIn("private-marker", str(rows))
                self.assertEqual((rows[1]["path"], rows[1]["template"]), (name, "different"))
                path.unlink()
                self.assertEqual(self.registration(False, flag)[1]["template"], "missing")
                path.write_bytes(original)

    def test_registration_evolution_collision(self):
        flag = "--require-evolution"
        self.kit("install_handover_skill", "--scope", "project")
        self.assertEqual(self.registration(False, flag)[0]["status"], "FAIL")
        self.kit(MANAGE, "--upgrade", flag, ok=False)
        root = self.root/"fresh"
        for name in ("scripts/evolution.py", "scripts/frontier.py"):
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"# custom local file\n")
        self.kit(INIT, "--stack", "general", "--project-root", root, "--all")
        default = self.registration(True, "--project-root", root)
        self.assertEqual(default[0]["required"], 15)
        rows = self.registration(False, flag, "--project-root", root)
        self.assertEqual((rows[0]["registration"], rows[0]["required"], rows[0]["covered"]), ("partial", 17, 15))
        self.assertEqual({row["path"] for row in rows[1:] if row.get("record")=="unregistered"},
                         {"scripts/evolution.py", "scripts/frontier.py"})
        preview = self.kit(MANAGE, "--upgrade", "--project-root", root, "--dry-run")
        for name in ("scripts/evolution.py", "scripts/frontier.py"):
            self.assertTrue(any(name in row["message"] and flag in row["message"] for row in preview))
            self.assertEqual((root/name).read_bytes(), b"# custom local file\n")

    def test_registration_absent_and_empty(self):
        self.assertEqual(self.registration(False)[0]["registration"], "absent")
        self.kit(INIT, "--stack", "general", "--all")
        state = self.root/".ai-kit/manifest.json"
        state.unlink()
        self.kit(INIT, "--stack", "general", "--all")
        rows = self.registration(False)
        self.assertEqual(rows[0]["registration"], "empty")
        self.assertEqual(rows[0]["registered"], 0)
        self.assertTrue(any(r.get("path") == "scripts/verify.py" and
                            r["record"] == "unregistered" and r["template"] == "match" for r in rows))

    def test_registration_partial_and_stale(self):
        self.kit(INIT, *WEB)
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        name = ".github/workflows/ci-quality-gate.yml"
        del saved["files"][name]
        state.write_bytes(json.dumps(saved).encode())
        (self.root/name).write_bytes(b"# private-marker\n")
        rows = self.registration(False)
        self.assertEqual(rows[0]["registration"], "partial")
        self.assertTrue(any(r.get("path") == name and r["record"] == "unregistered"
                            and r["template"] == "different" for r in rows))
        self.assertNotIn("private-marker", str(rows))

    def test_registration_old_managed_content(self):
        self.kit(INIT, "--stack", "general")
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        name = "scripts/ci_check.py"
        (self.root/name).write_bytes(b"# older installer\n")
        saved["files"][name]["sha"] = hashlib.sha256((self.root/name).read_bytes()).hexdigest()
        state.write_bytes(json.dumps(saved).encode())
        rows = self.registration(False)
        self.assertEqual(rows[0]["registration"], "covered")
        self.assertTrue(any(r.get("path") == name and r["record"] == "match"
                            and r["template"] == "different" for r in rows))

    def test_registration_eol_and_hook(self):
        self.kit(INIT, "--stack", "general")
        self.assertEqual(self.registration()[0]["status"], "PASS")
        for name in ("scripts/verify.py", ".githooks/pre-commit"):
            path = self.root/name
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
            rows = self.registration(not name.startswith(".githooks"))
            self.assertTrue(any(r.get("path") == name and r["record"] == "eol" for r in rows))

    def test_registration_changed_missing_and_private(self):
        self.kit(INIT, "--stack", "android", "--profile", "robot", "--all")
        (self.root/"deploy/quality_gate.py").unlink()
        (self.root/"scripts/verify.py").write_bytes(b"# private-marker\n")
        (self.root/"README.md").write_bytes(b"personal note\n")
        rows = self.registration(False)
        kinds = {r["path"]:r["record"] for r in rows[1:]}
        self.assertEqual(kinds["scripts/verify.py"], "changed")
        self.assertEqual(kinds["deploy/quality_gate.py"], "missing")
        self.assertEqual(kinds["README.md"], "changed")
        self.assertNotIn("private-marker", str(rows))
        self.assertNotIn("personal note", str(rows))

    def test_registration_invalid_manifest(self):
        self.kit(INIT, "--stack", "general")
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        item = saved["files"]["scripts/verify.py"]
        for key in ("../escape", ".git/config", ".ai-kit/backups/a.json"):
            state.write_bytes(json.dumps(dict(saved, files={key:item})).encode())
            self.assertEqual(self.registration(False)[0]["status"], "FAIL")
        for invalid in (b"", b"{", b'{"files": [],"config":{}}'):
            state.write_bytes(invalid)
            self.assertEqual(self.registration(False)[0]["status"], "FAIL")

    def test_registration_excludes_writes(self):
        self.kit(INIT, "--stack", "general")
        for extra in (("--scope", "both"), ("--scope", "global"), ("--backup",), ("--force",)):
            self.assertEqual(self.registration(False, *extra)[0]["status"], "FAIL")
        self.assertEqual(self.registration(True, "--dry-run"), self.registration())

    def test_registration_governance_and_project_notes(self):
        self.kit(INIT, "--stack", "android", "--profile", "robot", "--governance", "strict")
        (self.root/"README.md").write_bytes(b"local notes\n")
        rows = self.registration()
        self.assertEqual(rows[0]["status"], "WARN")
        self.assertEqual(rows[0]["covered"], 15)
        name = "deploy/config/governance.json"
        path = self.root/name
        conf = json.loads(path.read_bytes())
        conf["mode"] = "light"
        path.write_bytes(json.dumps(conf).encode())
        rows = self.registration(False)
        self.assertTrue(any(r.get("path") == name and r["template"] == "different"
                            and r["status"] == "FAIL" for r in rows))

    def test_registration_handover_only(self):
        agents = self.root/"AGENTS.md"
        agents.write_bytes(b"Project rules\n")
        self.kit("install_handover_skill", "--scope", "project")
        result = self.registration()[0]
        self.assertEqual((result["status"], result["registration"]), ("WARN", "components_only"))
        self.assertEqual(result["components"], ["handover"])
        self.assertEqual((result["covered"], result["required"]), (2, 2))
        agents.write_bytes(b"Team note\r\n" + agents.read_bytes().replace(b"\n", b"\r\n"))
        rows = self.registration()
        self.assertEqual(rows[1]["record"], "changed")
        self.assertEqual(rows[1]["template"], "match")
        agents.write_bytes(agents.read_bytes().replace(b"## ", b"## changed ", 1))
        self.assertEqual(self.registration(False)[1]["template"], "different")

    def test_registration_ui_only(self):
        self.kit("install_ui_verify_skill", "--scope", "project")
        result = self.registration()[0]
        self.assertEqual((result["required"], result["covered"]), (4, 4))
        self.assertEqual(result["components"], ["ui-verify"])
        script = self.root/"scripts/ui_audit.mjs"
        script.write_bytes(b"private-marker")
        rows = self.registration(False)
        self.assertEqual(rows[1]["path"], "scripts/ui_audit.mjs")
        self.assertNotIn("private-marker", str(rows))
        script.unlink()
        self.assertEqual(self.registration(False)[1]["template"], "missing")

    def test_registration_two_components(self):
        for skill in ("ui_verify", "handover"):
            self.kit("install_" + skill + "_skill", "--scope", "project")
        result = self.registration()[0]
        self.assertEqual(result["components"], ["handover", "ui-verify"])
        self.assertEqual(result["required"], 5)
        path = self.root/"AGENTS.md"
        path.write_bytes(path.read_bytes() * 2)
        self.assertEqual(self.registration(False)[1]["template"], "different")

    def test_registration_component_missing_record(self):
        self.kit("install_handover_skill", "--scope", "project")
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        name = ".agents/skills/handover/SKILL.md"
        del saved["files"][name]
        state.write_bytes(json.dumps(saved).encode())
        rows = self.registration(False)
        self.assertEqual(rows[0]["registration"], "components_only")
        self.assertEqual((rows[1]["record"], rows[1]["template"]), ("unregistered", "match"))

    def test_registration_rejects_component_fallback(self):
        self.kit(INIT, "--stack", "general", "--all")
        state = self.root/".ai-kit/manifest.json"
        saved = json.loads(state.read_bytes())
        for cfg in ({"components": ["handover", "ui-verify"]}, {"components": ["handover"], "project": None},
                    {"components": ["baseline"]}, {"components": ["handover", "handover"]}, {"components": []}):
            state.write_bytes(json.dumps(dict(saved, config=cfg)).encode())
            rows = self.registration(False)
            self.assertEqual(rows[0]["status"], "FAIL")
            self.assertNotEqual(rows[0].get("registration"), "components_only")

    def test_stack_matrix(self):
        for name in STACKS:
            for theme in THEMES if name in ("web", "android") else ["zinc"]:
                root = self.root / (name + theme)
                plan = Plan(root, self.args)
                project(plan, name, theme, "robot" if name == "android" else None, "org.demo.client")
                plan.apply()
                rules = (root/"AGENTS.md").read_text(encoding="utf-8")
                self.assertIn(STACKS[name], rules)
                if name == "android":
                    self.assertIn("遥测", rules)
                    for kt in (root/"blocks").glob("*.kt"):
                        code = kt.read_text(encoding="utf-8")
                        self.assertIn("package org.demo.client", code)
                        self.assertEqual(code.count("@Preview"), 2)
                if name == "web":
                    self.assertIn(".dark", (root/"styles/theme-preset.css").read_text(encoding="utf-8"))

    def test_colors(self):
        for theme in THEMES.values():
            for kind, fg in (("web", "primary_fg_"), ("android", "on_primary_")):
                for mode in ("dark", "light"):
                    p = theme[kind]
                    self.assertGreaterEqual(contrast(p["primary_"+mode], p[fg+mode]), 4.5)

    def test_repeat_project_upgrade_has_no_file_plan(self):
        self.kit(INIT, "--stack", "general", "--all")

        def inventory():
            return {p: (p.stat().st_mtime_ns, p.read_bytes())
                    for p in self.root.rglob("*") if p.is_file()}

        before = inventory()
        preview = self.kit(MANAGE, "--upgrade", "--dry-run")
        self.assertEqual(inventory(), before)
        applied = self.kit(MANAGE, "--upgrade")
        self.assertEqual(inventory(), before)
        self.assertEqual(preview, applied)
        self.assertEqual([row["status"] for row in applied], ["PASS"])
        self.assertIn("无待写入变更", applied[0]["message"])
        text = self.cmd(sys.executable, "-B", KIT/"manage_ai_kit.py", "--upgrade", "--dry-run")
        self.assertEqual(text, "[PASS] " + applied[0]["message"])

    def test_initial_plan_matches_snapshot_once_per_path(self):
        args = ("--stack", "general", "--all")
        preview = self.kit(INIT, *args, "--dry-run")
        self.assertFalse(list(self.root.iterdir()))
        applied = self.kit(INIT, *args)
        self.assertEqual(preview[:-1], applied[:-1])
        snapshot, = (self.root/".ai-kit/backups").glob("*.json")
        expected = set(json.loads(snapshot.read_bytes()))
        messages = [row["message"].split(" | ", 1)[1] for row in preview if row["status"] == "PLAN"]
        self.assertIn("新增 AGENTS.md", messages)
        self.assertIn("新增 .gitignore", messages)
        self.assertIn(f"新增 .ai-kit/manifest.json（版本 未登记 -> {VERSION}）", messages)
        self.assertCountEqual([msg.split(" ", 1)[1].split("（版本 ")[0] for msg in messages], expected)

    def test_upgrade_plan_keeps_real_change_warning_and_restore(self):
        self.kit(INIT, "--stack", "general", "--all")
        agents = self.root/"AGENTS.md"
        original = agents.read_bytes()
        manifest = self.root/".ai-kit/manifest.json"
        state = json.loads(manifest.read_bytes())
        # Simulate an older registered template and an unrelated user edit.
        agents.write_bytes(b"old managed rules\n")
        state["files"]["AGENTS.md"]["sha"] = hashlib.sha256(agents.read_bytes()).hexdigest()
        state["version"] = "5.1.0"
        manifest.write_bytes(json.dumps(state).encode())
        custom = self.root/"scripts/ci_check.py"
        custom.write_bytes(b"# local rules\n")
        before = {p: p.read_bytes() for p in (agents, manifest, custom)}
        preview = self.kit(MANAGE, "--upgrade", "--dry-run")
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        applied = self.kit(MANAGE, "--upgrade")
        self.assertEqual(preview[:-1], applied[:-1])
        self.assertTrue(any(r["status"] == "WARN" and "scripts/ci_check.py" in r["message"] for r in applied))
        plans = [r["message"].split(" | ", 1)[1] for r in applied if r["status"] == "PLAN"]
        self.assertEqual(plans, ["更新 AGENTS.md", f"更新 .ai-kit/manifest.json（版本 5.1.0 -> {VERSION}）"])
        self.assertEqual(agents.read_bytes(), original)
        self.assertEqual(custom.read_bytes(), before[custom])
        key = applied[-1]["message"].split()[-1]
        restore = self.kit(MANAGE, "--restore", key, "--dry-run")
        self.assertEqual(agents.read_bytes(), original)
        self.assertEqual(restore[:-1], self.kit(MANAGE, "--restore", key)[:-1])
        self.assertCountEqual([r["message"].split(" | ", 1)[1] for r in restore if r["status"] == "PLAN"],
                              ["恢复 AGENTS.md", "恢复 .ai-kit/manifest.json"])
        self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_uninstall_plan_distinguishes_restored_and_removed(self):
        ignore = self.root/".gitignore"
        ignore.write_bytes(b"local-only/\n")
        self.kit(INIT, "--stack", "general", "--all")
        preview = self.kit(MANAGE, "--uninstall", "--dry-run")
        applied = self.kit(MANAGE, "--uninstall")
        self.assertEqual(preview[:-1], applied[:-1])
        plans = [r["message"].split(" | ", 1)[1] for r in applied if r["status"] == "PLAN"]
        self.assertIn("恢复原件 .gitignore", plans)
        self.assertIn("移除 AGENTS.md", plans)
        self.assertEqual(ignore.read_bytes(), b"local-only/\n")
        self.assertFalse((self.root/"AGENTS.md").exists())

    def test_dry_run_and_upgrade(self):
        self.kit(INIT, *WEB, "--dry-run")
        self.assertFalse(list(self.root.iterdir()))
        self.kit(INIT, *WEB)
        old = (self.root/"AGENTS.md").read_bytes()
        self.kit(INIT, *WEB)
        self.kit(MANAGE, "--upgrade")
        self.assertEqual((self.root/"AGENTS.md").read_bytes(), old)
        self.assertEqual(len(list((self.root/".ai-kit/backups").glob("*.json"))), 1)
        self.assertIn(".ui-audit/", (self.root/".gitignore").read_text())
        self.assertEqual(len(list(self.root.glob(".agents/skills/*/SKILL.md"))), 26)

    def test_global(self):
        home = self.root/"home"
        home.mkdir()
        (home/"AGENTS.md").write_text("custom")
        self.kit("install_global_codex")
        self.kit("install_handover_skill", "--scope", "global")
        self.kit("install_ui_verify_skill", "--scope", "global")
        self.assertEqual(len(list(home.glob("skills/*/SKILL.md"))), 26)
        self.assertIn(b"custom", (home/"AGENTS.md").read_bytes())
        self.kit(MANAGE, "--scope", "global", "--uninstall")
        self.assertEqual((home/"AGENTS.md").read_text(), "custom")

    def test_user_rules_survive(self):
        file = self.root/"AGENTS.md"
        file.write_text("custom")
        self.kit(INIT, *WEB)
        self.kit(MANAGE, "--upgrade")
        self.assertIn(b"custom", file.read_bytes())
        file.write_text("more")
        self.kit(MANAGE, "--uninstall")
        self.assertEqual(file.read_text(), "more")

    def test_sync_on_demand(self):
        self.kit(INIT, "--stack", "general", "--all", "--skill-policy", "local")
        self.kit(SYNC, "--targets", "all")
        entries = {"CLAUDE.md":".claude/commands/roadmap.md",
                   ".cursor/rules/project-rules.mdc":".cursor/rules/skill-roadmap.mdc",
                   ".trae/rules/project_rules.md":".trae/rules/skill_roadmap.md",
                   ".windsurfrules":".agents/skills/roadmap/SKILL.md",
                   ".github/copilot-instructions.md":".agents/skills/roadmap/SKILL.md"}
        def snapshot():
            return {p:p.read_bytes() for p in self.root.rglob("*") if p.is_file() and "backups" not in p.parts}
        original = snapshot()
        self.assertIn(b"--fingerprints", original[self.root/".windsurfrules"])
        args = ("--targets", "all", "--skill-mode", "on-demand")
        self.kit(SYNC, *args, "--dry-run")
        self.assertEqual(original, snapshot())
        self.kit(SYNC, *args)
        short = snapshot()
        for name, location in entries.items():
            body = short[self.root/name]
            self.assertIn(original[self.root/"AGENTS.md"].strip(), body)
            self.assertIn(location.encode(), body)
            self.assertIn(b"--fingerprints", short[self.root/location])
            self.assertNotIn(b"--fingerprints", body)
        for name in (".windsurfrules", "CLAUDE.md"):
            self.assertLess(len(short[self.root/name]), len(original[self.root/name]))
        self.kit(SYNC, "--targets", "all")
        self.kit(MANAGE, "--upgrade")
        self.assertEqual(snapshot(), short)
        self.kit(SYNC, "--targets", "all", "--skill-mode", "default")
        self.assertEqual(snapshot(), original)

    def test_sync_mode_scope(self):
        self.kit(INIT, *WEB)
        self.kit(SYNC, "--targets", "all")
        manifest = self.root/".ai-kit/manifest.json"
        def modes():
            return json.loads(manifest.read_bytes())["config"].get("on_demand_targets", [])
        wind = self.root/".windsurfrules"
        original = wind.read_bytes()
        rows = self.kit(SYNC, "--targets", "windsurf", "--skill-mode", "on-demand", "--backup")
        self.assertEqual(modes(), ["windsurf"])
        self.assertNotEqual(wind.read_bytes(), original)
        self.kit(MANAGE, "--restore", rows[-1]["message"].split()[-1])
        self.assertEqual(modes(), [])
        self.assertEqual(wind.read_bytes(), original)
        self.kit(SYNC, "--targets", "windsurf", "copilot", "--skill-mode", "on-demand")
        self.kit(SYNC, "--targets", "copilot", "--clean")
        self.assertEqual(modes(), ["windsurf"])
        self.assertFalse((self.root/".github/copilot-instructions.md").exists())
        self.kit(SYNC, "--clean", "--skill-mode", "default", ok=False)
        wind.write_bytes(b"personal")
        self.kit(SYNC, "--targets", "windsurf", "--skill-mode", "default")
        self.kit(SYNC, "--clean")
        self.assertEqual(wind.read_bytes(), b"personal")
        self.assertFalse(modes())

    def test_sync_skill_sources(self):
        external = self.root/"home/skills/code-review/SKILL.md"
        external.parent.mkdir(parents=True)
        external.write_bytes(b"---\nname: code-review\ndescription: private\n---\nprivate-global\n")
        self.kit(INIT, "--stack", "general", "--all", "--skill-policy", "reuse")
        route = self.root/".agents/skills/roadmap/SKILL.md"
        content = route.read_bytes()
        route.unlink()
        warnings = self.kit(SYNC, "--targets", "all", "--dry-run")
        self.assertTrue(any(x["status"]=="WARN" and "roadmap" in x["message"] for x in warnings))
        args = ("--targets", "all", "--skill-mode", "on-demand")
        warnings = self.kit(SYNC, *args)
        self.assertTrue(any(x["status"]=="WARN" and "code-review" in x["message"] for x in warnings))
        wind = self.root/".windsurfrules"
        self.assertNotIn(b"private-global", wind.read_bytes())
        self.assertNotIn(b"roadmap/SKILL.md", wind.read_bytes())
        custom = route.parent.parent/"path-alias/SKILL.md"
        custom.parent.mkdir()
        custom.write_bytes(content)
        self.kit(SYNC, *args)
        self.assertIn(b".agents/skills/path-alias/SKILL.md", wind.read_bytes())
        self.assertIn(b".claude/commands/roadmap.md", (self.root/"CLAUDE.md").read_bytes())
        before = wind.read_bytes()
        route.write_bytes(content)
        self.kit(SYNC, *args, ok=False)
        self.assertEqual(wind.read_bytes(), before)

    def test_check_project_materials(self):
        self.seed()
        self.kit(INIT, "--stack", "general", "--all", "--skill-policy", "local")
        self.kit(SYNC, "--targets", "claude", "--skill-mode", "on-demand")
        self.git("add", ".")
        self.git("commit", "-qm", "test: full project")
        self.kit(SYNC, "--check-project")
        names = ("AGENTS.md", "CONTEXT.md", "TASK_INDEX.md", "TASK_CONTEXT.md",
                 "ARCHITECTURE.md", "ROADMAP.md", "LIFECYCLE.md",
                 "scripts/lifecycle.py", "scripts/context_check.py", "scripts/portfolio.py")
        for name in names:
            with self.subTest(path=name):
                path = self.root/name
                raw = path.read_bytes()
                path.unlink()
                rows = self.kit(SYNC, "--check-project", ok=False)
                self.assertIn(name, str(rows))
                self.assertFalse(path.exists())
                path.write_bytes(raw)
        self.git("rm", "--cached", "ARCHITECTURE.md", "LIFECYCLE.md")
        self.git("commit", "-qm", "test: omit two documents")
        self.kit(SYNC, "--check-shared", "--targets", "claude")
        rows = self.kit(SYNC, "--check-project", ok=False)
        for name in ("ARCHITECTURE.md", "LIFECYCLE.md"):
            self.assertIn(name, str(rows))

    def test_check_project_checkout(self):
        self.seed()
        self.kit(INIT, "--stack", "general", "--all")
        script = self.root/"scripts/lifecycle.py"
        script.write_bytes(b"from pathlib import Path\nPath('unexpected').touch()\n")
        self.git("add", ".")
        self.git("commit", "-qm", "test: shared material")
        copy = self.root/"consumer"
        self.git("clone", "--quiet", "--local", ".", str(copy))
        def verify(ok=True):
            def inventory():
                return {p:p.read_bytes() for p in copy.rglob("*") if p.is_file() and ".git" not in p.parts}
            before = inventory()
            rows = self.kit(SYNC, "--project-root", copy, "--check-project", ok=ok)
            self.assertEqual(inventory(), before)
            self.assertEqual(rows[-1]["status"], "PASS" if ok else "FAIL")
            return str(rows)
        self.assertFalse((copy/".ai-kit").exists())
        self.assertIn(self.git("rev-parse", "HEAD"), verify())
        doc = copy/"LIFECYCLE.md"
        raw = doc.read_bytes().replace(b"\r\n", b"\n")
        doc.write_bytes(raw.replace(b"\n", b"\r\n"))
        verify()
        doc.write_bytes(raw + b"private-change\n")
        self.assertIn(doc.name, verify(False))
        self.git("-C", str(copy), "add", doc.name)
        self.assertNotIn("private-change", verify(False))
        self.assertFalse((copy/".ai-kit").exists())

    def test_check_project_index(self):
        self.seed()
        self.kit(INIT, "--stack", "general", "--all")
        self.git("add", ".")
        self.git("commit", "-qm", "test: project materials")
        doc = self.root/"LIFECYCLE.md"
        raw = doc.read_bytes()
        with self.subTest("mixed line endings"):
            doc.write_bytes(raw.replace(b"\n", b"\r\n", 1))
            self.assertIn(doc.name, str(self.kit(SYNC, "--check-project", ok=False)))
        doc.write_bytes(raw + b"staged-only\n")
        self.git("add", doc.name)
        doc.write_bytes(raw)
        index = self.git("ls-files", "-s")
        with self.subTest("staged only"):
            rows = self.kit(SYNC, "--check-project", ok=False)
            self.assertIn("暂存", str(rows))
            self.assertNotIn("staged-only", str(rows))
            self.assertEqual(self.git("ls-files", "-s"), index)
        self.git("add", doc.name)
        (self.root/"unrelated").write_bytes(b"change")
        self.git("add", "unrelated")
        self.kit(SYNC, "--check-project")

    def test_check_project_boundaries(self):
        self.seed()
        self.assertIn("ROADMAP.md", str(self.kit(SYNC, "--check-project", ok=False)))
        self.assertFalse((self.root/".ai-kit").exists())
        self.kit(INIT, "--stack", "general", "--all")
        (self.root/"LIFECYCLE.md").write_bytes(b"\xef\xbb\xbf \t\n")
        (self.root/"ARCHITECTURE.md").write_bytes(b"\xff")
        (self.root/"scripts/portfolio.py").write_bytes(b"x\x00")
        self.git("add", ".")
        self.git("commit", "-qm", "test: invalid text")
        rows = self.kit(SYNC, "--check-project", "--dry-run", ok=False)
        for name in ("LIFECYCLE.md", "ARCHITECTURE.md", "scripts/portfolio.py"):
            self.assertIn(name, str(rows))
        for args in [("--clean",), ("--backup",), ("--force",), ("--targets", "all"),
                     ("--skill-mode", "on-demand"), ("--check-shared",)]:
            rows = self.kit(SYNC, "--check-project", *args, ok=False)
            self.assertIn("--check-project", str(rows))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_sync_shared_commit(self):
        self.seed()
        self.kit(INIT, "--stack", "general", "--all", "--skill-policy", "local")
        self.kit(SYNC, "--targets", "all", "--skill-mode", "on-demand")
        def inventory():
            return {p:p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}
        def verify(target, ok):
            before = inventory()
            result = self.kit(SYNC, "--check-shared", "--targets", target, ok=ok)
            self.assertEqual(inventory(), before)
            return result
        self.git("add", ".")
        verify("all", False)  # staged files are not in HEAD
        self.git("commit", "-qm", "test: shared rules")
        rows = verify("all", True)
        self.assertIn(self.git("rev-parse", "HEAD"), rows[-1]["message"])
        path = self.root/".agents/skills/roadmap/SKILL.md"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        verify("windsurf", True)
        path.write_bytes(path.read_bytes()+b"\nlocal adjustment\n")
        rows = verify("copilot", False)
        self.assertIn("roadmap/SKILL.md", str(rows))
        self.assertNotIn("local adjustment", str(rows))
        self.kit(SYNC, "--check-shared", "--clean", ok=False)
        self.kit(SYNC, "--check-shared", "--backup", ok=False)
        self.kit(SYNC, "--check-shared", "--force", ok=False)

    def test_sync_shared_ignored(self):
        self.seed()
        (self.root/".gitignore").write_bytes(b".agents/\n")
        self.kit(INIT, "--stack", "general", "--all", "--skill-policy", "local")
        self.kit(SYNC, "--targets", "all", "--skill-mode", "on-demand")
        self.git("add", ".")
        self.git("commit", "-qm", "test: omit local skill files")
        self.kit(SYNC, "--check-shared", "--targets", "claude", "cursor", "trae")
        for target in ("windsurf", "copilot"):
            rows = self.kit(SYNC, "--check-shared", "--targets", target, ok=False)
            self.assertIn("roadmap/SKILL.md", str(rows))
        self.assertEqual(self.git("status","--porcelain"), "")
        entry = self.root/".claude/commands/roadmap.md"
        entry.write_bytes(b"personal copy")
        self.git("add", ".")
        self.git("commit", "-qm", "test: preserve a custom command")
        self.kit(SYNC, "--check-shared", "--targets", "claude", ok=False)
        self.assertEqual(entry.read_bytes(), b"personal copy")
        (self.root/".agents/skills/strict-engineering/SKILL.md").unlink()
        self.kit(SYNC, "--targets", "cursor")
        self.git("add", ".")
        self.git("commit", "-qm", "test: remove required skill")
        rows = self.kit(SYNC, "--check-shared", "--targets", "cursor", ok=False)
        self.assertIn("strict-engineering", str(rows))

    def test_sync(self):
        self.kit(INIT, *WEB)
        custom = self.root/"CLAUDE.md"
        custom.write_text("custom")
        self.kit(SYNC, "--targets", "all")
        self.assertEqual(custom.read_text(), "custom")
        for path in (".claude/commands/handover.md", ".trae/rules/project_rules.md",
                     ".cursor/rules/project-rules.mdc", ".windsurfrules", ".github/copilot-instructions.md"):
            self.assertTrue((self.root/path).is_file())
        other = self.root/".cursor/rules/user.mdc"
        other.write_text("untouched")
        modified = self.root/".claude/commands/handover.md"
        modified.write_text("edited")
        self.kit(SYNC, "--clean")
        self.assertTrue(other.is_file())
        self.assertEqual(modified.read_text(), "edited")
        self.assertFalse((self.root/".windsurfrules").exists())
        self.assertEqual(custom.read_text(), "custom")

    def test_backup_restore(self):
        self.kit(INIT, *WEB)
        f = self.root/"scripts/ui_audit.mjs"
        f.write_text("custom")
        self.kit("install_ui_verify_skill", "--scope", "project")
        self.assertEqual(f.read_text(), "custom")
        self.kit("install_ui_verify_skill", "--scope", "project", "--force")
        key = sorted((self.root/".ai-kit/backups").glob("*.json"))[-1].stem
        self.kit(MANAGE, "--restore", key)
        self.assertEqual(f.read_text(), "custom")

    def test_path_guard(self):
        for name in ("../outside", ".git/config", "/absolute"):
            with self.assertRaises(ValueError):
                safe(self.root, name)
        self.kit(INIT, *WEB)
        (self.root/".agents/skills/ui-verify/SKILL.md").write_text("---\nname: ../bad\n---\ntext")
        self.kit(SYNC, ok=False)
        self.assertFalse((self.root/"CLAUDE.md").exists())

    def test_doctor_fails_missing(self):
        self.seed()
        self.git("config", "core.hooksPath", "missing")
        rows = self.kit(DOCTOR, "doctor", "--strict", ok=False)
        self.assertEqual(rows[-1]["status"], "FAIL")

    def test_index(self):
        self.seed()
        self.kit(INIT, *WEB)
        name = "示例 文件.js"
        file = self.root/name
        for contents, working, valid in (("console.log(1)", "let a=1", False), ("let a=1", "console.log(1)", True)):
            file.write_text(contents)
            self.git("add", name)
            file.write_text(working)
            self.cmd(sys.executable, "-X", "utf8", ".githooks/check.py", "pre-commit", ok=valid)

    @unittest.skipUnless(os.getenv("AI_KIT_HOOK_TEST"), "Set AI_KIT_HOOK_TEST=1 to run native Git hooks")
    def test_native(self):
        self.seed()
        self.kit(INIT, *WEB)
        self.cmd(sys.executable, "scripts/install-git-hooks.py")
        self.git("add", ".")
        self.git("commit", "-m", "invalid", ok=False)
        self.git("commit", "-m", "feat(ui)!: add web governance")
        (self.root/"sample.py").write_text("print(1)")
        self.git("add", "sample.py")
        self.git("commit", "-m", "fix: reject debug", ok=False)
        self.cmd(sys.executable, "scripts/install-git-hooks.py", "--uninstall")

    def test_release(self):
        self.seed()
        release = ("release", "--tag", "--version", "1.2.3")
        self.kit(DOCTOR, *release, "--dry-run")
        self.assertFalse((self.root/"VERSION").exists())
        self.kit(DOCTOR, *release)
        before = self.git("rev-parse", "HEAD")
        self.kit(DOCTOR, *release, ok=False)
        self.assertEqual(before, self.git("rev-parse", "v1.2.3^{}"))
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual((self.root/"CHANGELOG.md").read_bytes().count(b"## [v1.2.3]"), 1)

    def test_reject_staged(self):
        self.seed()
        (self.root/"other").write_text("other")
        self.git("add", "other")
        self.kit(DOCTOR, "release", "--tag", ok=False)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "other")
        self.assertFalse((self.root/"VERSION").exists())

    def test_release_rollback(self):
        self.seed()
        self.args.tag, self.args.version, self.args.bump = True, None, "patch"
        before = self.git("rev-parse", "HEAD")
        git = dr.git
        for failure in ("commit", "tag"):
            def reject(root, *args, **kwargs):
                if args[0] == failure and args[1] in ("--only", "-a"):
                    raise RuntimeError("deliberate failure")
                return git(root, *args, **kwargs)
            with patch.object(dr, "git", reject), self.assertRaisesRegex(RuntimeError, "deliberate"):
                dr.release(self.args)
            self.assertEqual(self.git("status", "--porcelain"), "")
            self.assertEqual(self.git("rev-parse", "HEAD"), before)


    def test_explicit_backup_and_uninstall(self):
        self.kit(INIT, *WEB)
        result = self.kit(MANAGE, "--backup")
        key = result[-1]["message"].split()[-1]
        f = self.root/"TASK_CONTEXT.md"
        initial = f.read_bytes()
        f.write_text("changed")
        self.kit(MANAGE, "--restore", key, ok=False)
        self.assertEqual(f.read_text(), "changed")
        self.kit(MANAGE, "--restore", key, "--force")
        self.assertEqual(f.read_bytes(), initial)
        self.kit(MANAGE, "--uninstall")
        self.assertFalse(f.exists())
        self.assertFalse((self.root/".githooks/check.py").exists())

    def test_ignored_release_file(self):
        self.seed()
        (self.root/".gitignore").write_text("VERSION\n")
        self.git("add", ".gitignore")
        self.git("commit", "-m", "chore: protect version")
        self.kit(DOCTOR, "release", "--tag", ok=False)
        self.assertFalse((self.root/"CHANGELOG.md").exists())

    def test_node_version(self):
        self.seed()
        pkg = self.root/"package.json"
        lock = self.root/"package-lock.json"
        pkg.write_text('{"version":"1.0.0"}')
        lock.write_text('{"version":"1.0.0","packages":{"":{"version":"1.0.0"}}}')
        self.git("add", ".")
        self.git("commit", "-m", "chore: node files")
        self.kit(DOCTOR, "release", "--bump", "minor", "--tag")
        self.assertEqual(json.loads(pkg.read_bytes())["version"], "1.1.0")
        self.assertEqual(json.loads(lock.read_bytes())["packages"][""]["version"], "1.1.0")

    def test_invalid_package(self):
        self.seed()
        (self.root/"package.json").write_text("{")
        self.kit(DOCTOR, "release", ok=False)
        self.assertFalse((self.root/"VERSION").exists())

    def test_android_audit_mock(self):
        from templates import android_audit
        initial = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.object(sys, "argv", ["audit", "--serial", "demo", "--activity", "org.demo/.Main", "--wait", "0"]):
                with patch.object(subprocess, "check_output", side_effect=[
                    b"device", b"100", b"Status: ok", b"\x89PNG\r\n\x1a\n", b"AndroidRuntime: crash"
                ]) as adb:
                    self.assertEqual(android_audit.main(), 1)
                    self.assertTrue(list(self.root.glob(".ui-audit/*/screen.png")))
                    self.assertTrue(all(call.args[0][1:3] == ["-s", "demo"] for call in adb.call_args_list))
                    self.assertTrue(all("-c" not in call.args[0] for call in adb.call_args_list))
        finally:
            os.chdir(initial)

    def test_force_sync_restores_original(self):
        self.kit(INIT, *WEB)
        f = self.root/"CLAUDE.md"
        f.write_bytes(b"custom file")
        self.kit(SYNC, "--targets", "claude", "--force")
        self.assertIn(b"AUTO-GENERATED", f.read_bytes())
        self.kit(SYNC, "--clean", "--targets", "claude")
        self.assertEqual(f.read_bytes(), b"custom file")

    def test_missing_git_and_invalid_marker(self):
        self.kit(DOCTOR, "release", "--tag", ok=False)
        self.assertFalse((self.root/"CHANGELOG.md").exists())
        rules = self.root/"AGENTS.md"
        rules.write_bytes(b"user rules\n<!-- AI-KIT-HANDOVER-START -->")
        self.kit("install_handover_skill", "--scope", "project", ok=False)
        self.assertFalse((self.root/".agents").exists())

    def old_install(self, root, *, global_scope=True):
        if global_scope:
            self.kit("install_global_codex", "--codex-home", root)
        else:
            self.kit(INIT, "--project-root", root, "--stack", "general")
        state = root/".ai-kit/manifest.json"
        previous = json.loads(state.read_bytes())
        previous["version"] = "5.1.0"
        # Deliberately retain non-canonical bytes to detect reserialization.
        state.write_bytes(json.dumps(previous, ensure_ascii=False).encode() + b"\r\n")
        return state

    def test_backup_only_preserves_bytes(self):
        for scope in ("project", "global"):
            with self.subTest(scope=scope):
                root = self.root/scope
                state = self.old_install(root, global_scope=scope == "global")
                args = ("--scope", scope, "--codex-home" if scope == "global" else "--project-root", root)
                before = state.read_bytes()
                skill = root/"AGENTS.md"
                skill.write_bytes(skill.read_bytes() + b"\nPersonal note.\n")
                edited = skill.read_bytes()
                folder = root/".ai-kit/backups"
                prior = set(folder.iterdir())
                self.kit(MANAGE, *args, "--backup", "--dry-run")
                self.assertEqual(set(folder.iterdir()), prior)
                self.assertEqual(state.read_bytes(), before)
                rows = self.kit(MANAGE, *args, "--backup")
                self.assertEqual(state.read_bytes(), before)
                self.assertEqual(skill.read_bytes(), edited)
                snapshot, = set(folder.iterdir()) - prior
                records = json.loads(snapshot.read_bytes())
                self.assertEqual(set(records), set(json.loads(before)["files"]) | {".ai-kit/manifest.json"})
                for name, raw in ((".ai-kit/manifest.json", before), ("AGENTS.md", edited)):
                    self.assertEqual(base64.b64decode(records[name]["data"]), raw)
                    self.assertEqual(records[name]["after"], hashlib.sha256(raw).hexdigest())
                self.assertIn("已应用 0 项", rows[-1]["message"])

    def test_backup_preview_scope(self):
        home = self.root/"home"
        state = self.old_install(home)
        rows = self.kit(MANAGE, "--scope", "global", "--backup", "--dry-run")
        self.assertFalse(any(row["status"] == "PLAN" for row in rows))
        count = len(json.loads(state.read_bytes())["files"]) + 1
        self.assertTrue(any(f"快照 {count} 项" in row["message"] for row in rows))

    def test_manifest_plan_and_full_restore(self):
        home = self.root/"home"
        state = self.old_install(home)
        before = state.read_bytes()
        args = ("--scope", "global", "--upgrade", "--backup")
        preview = self.kit(MANAGE, *args, "--dry-run")
        self.assertEqual(state.read_bytes(), before)
        changes = [r["message"] for r in preview if r["status"] == "PLAN"]
        self.assertEqual(len(changes), 1)
        self.assertIn(".ai-kit/manifest.json", changes[0])
        self.assertIn(f"5.1.0 -> {VERSION}", changes[0])
        applied = self.kit(MANAGE, *args)
        self.assertEqual(applied[:-1], preview[:-1])
        key = applied[-1]["message"].split()[-1]
        self.assertEqual(json.loads(state.read_bytes())["version"], VERSION)
        folder = home/".ai-kit/backups"
        prior = set(folder.iterdir())
        again = self.kit(MANAGE, "--scope", "global", "--upgrade")
        self.assertFalse(any(r["status"] == "PLAN" for r in again))
        self.assertEqual(set(folder.iterdir()), prior)
        self.kit(MANAGE, "--scope", "global", "--restore", key)
        self.assertEqual(state.read_bytes(), before)

    def test_backup_concurrent_manifest_edit(self):
        home = self.root/"home"
        state = self.old_install(home)
        args = Namespace(backup=True, dry_run=False, force=False)
        plan = Plan(home, args)
        modified = state.read_bytes() + b" "
        state.write_bytes(modified)
        prior = set((home/".ai-kit/backups").iterdir())
        with self.assertRaisesRegex(ValueError, "计划后文件变化"):
            plan.apply(update_manifest=False)
        self.assertEqual(state.read_bytes(), modified)
        self.assertEqual(set((home/".ai-kit/backups").iterdir()), prior)

    def check_pointer(self, version, path, *, warn):
        home = self.root/"home"
        state = self.old_install(home)
        agents = home/"AGENTS.md"
        text = f"\n## 后续项目的工程治理基线\n\n默认采用 AI Kit v{version}，套件目录为 `{path}`。保留用户内容。\n"
        raw = agents.read_bytes() + text.encode()
        agents.write_bytes(raw)
        before = state.read_bytes()
        args = ("--scope", "global", "--upgrade")
        preview = self.kit(MANAGE, *args, "--dry-run")
        self.assertEqual(state.read_bytes(), before)
        applied = self.kit(MANAGE, *args)
        self.assertEqual(preview[:-1], applied[:-1])
        again = self.kit(MANAGE, *args)
        for rows in (preview, applied, again):
            warnings = [r for r in rows if r["status"] == "WARN" and "默认套件" in r["message"]]
            self.assertEqual(len(warnings), int(warn))
            if warn:
                self.assertIn(VERSION, warnings[0]["message"])
                self.assertIn("AGENTS.md", warnings[0]["message"])
                self.assertNotIn("保留用户内容", warnings[0]["message"])
        self.assertEqual(agents.read_bytes(), raw)

    def test_global_old_pointer(self):
        self.check_pointer("5.1", KIT.parent/"v5.1", warn=True)

    def test_global_same_version_wrong_directory(self):
        self.check_pointer(VERSION, KIT.parent/"elsewhere"/KIT.name, warn=True)

    def test_global_old_version_right_directory(self):
        self.check_pointer("5.1.0", KIT, warn=True)

    def test_global_matching_pointer(self):
        self.check_pointer(VERSION, KIT.as_posix() + "/", warn=False)

    def test_project_ignores_global_pointer(self):
        root = self.root/"project"
        self.old_install(root, global_scope=False)
        agents = root/"AGENTS.md"
        text = "\n## 后续项目的工程治理基线\n默认采用 AI Kit v5.1，套件目录为 `old`。\n"
        raw = agents.read_bytes() + text.encode()
        agents.write_bytes(raw)
        rows = self.kit(MANAGE, "--project-root", root, "--upgrade")
        self.assertFalse(any("默认套件" in row["message"] for row in rows))
        self.assertEqual(agents.read_bytes(), raw)

    def test_ambiguous_global_default(self):
        home = self.root/"home"
        self.old_install(home)
        agents = home/"AGENTS.md"
        raw = agents.read_bytes()
        header = "## 后续项目的工程治理基线\n"
        line = f"默认采用 AI Kit v{VERSION}，套件目录为 `{KIT}`。\n"
        for section in (header + "用户自定义说明\n", (header + line) * 2):
            content = raw + section.encode()
            agents.write_bytes(content)
            rows = self.kit(MANAGE, "--scope", "global", "--upgrade", "--dry-run")
            self.assertTrue(any(r["status"] == "WARN" and "无法唯一识别" in r["message"] for r in rows))
            self.assertEqual(agents.read_bytes(), content)

    def test_global_full_restore_guards_pointer_edit(self):
        home = self.root/"home"
        state = self.old_install(home)
        original = state.read_bytes()
        args = ("--scope", "global")
        applied = self.kit(MANAGE, *args, "--upgrade", "--backup")
        key = applied[-1]["message"].split()[-1]
        updated = state.read_bytes()
        rules = home/"AGENTS.md"
        old = rules.read_bytes()
        edited = old + b"\nNew user default\n"
        rules.write_bytes(edited)
        for flags in (("--dry-run",), ()):
            rows = self.kit(MANAGE, *args, "--restore", key, *flags, ok=False)
            self.assertIn("AGENTS.md", rows[-1]["message"])
            self.assertEqual(state.read_bytes(), updated)
            self.assertEqual(rules.read_bytes(), edited)
        rules.write_bytes(old)
        self.kit(MANAGE, *args, "--restore", key)
        self.assertEqual(state.read_bytes(), original)
        self.assertEqual(rules.read_bytes(), old)

    def test_snapshot_isolation(self):
        self.kit(INIT, *WEB)
        before = (self.root/".ai-kit/manifest.json").read_bytes()
        self.kit(MANAGE, "--uninstall", "--dry-run")
        self.assertEqual((self.root/".ai-kit/manifest.json").read_bytes(), before)
        self.assertTrue((self.root/"AGENTS.md").exists())

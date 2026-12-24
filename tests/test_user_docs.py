"""Check the commands readers copy and the documentation included in a distribution."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import unittest

from kit_sandbox import workspace

ROOT = Path(__file__).resolve().parents[1]


def text(name):
    return (ROOT / name).read_text(encoding="utf-8")


def prose(body):
    return re.sub(r"(?ms)^```[^\n]*\n.*?^```[ \t]*$", "", body)


def commands(body):
    return [shlex.split(line) for line in body.splitlines() if line.startswith("python ")]


class UserDocs(unittest.TestCase):
    def test_quick_start(self):
        sandbox = workspace(self)
        kit = sandbox / "kit"
        kit.mkdir()
        profile = sandbox / "user with spaces"
        env = dict(os.environ, USERPROFILE=str(profile), HOME=str(profile))
        target = profile / "AegisFlow-demo"
        prefix = ["python", "-B", "-X", "utf8"]
        doctor, preview, registration = commands(text("README.md"))
        self.assertEqual(doctor, prefix + ["doctor_release.py", "doctor", "--mode", "kit", "--strict"])
        self.assertEqual(preview, prefix + [
            "init_ai_kit.py", "--project-root", "~/AegisFlow-demo", "--stack", "general",
            "--governance", "standard", "--skill-policy", "local", "--all", "--backup", "--dry-run"])
        self.assertEqual(registration, prefix + [
            "manage_ai_kit.py", "--scope", "project", "--project-root", "~/AegisFlow-demo", "--registration"])

        def invoke(cmd):
            return json.loads(subprocess.check_output(
                [sys.executable, *cmd[1:4], ROOT / cmd[4], *cmd[5:], "--json"], cwd=kit, env=env, timeout=60))

        self.assertTrue(any(r["status"] == "PLAN" for r in invoke(preview)))
        self.assertFalse(target.exists())
        invoke(preview[:-1])
        result = invoke(registration)[0]
        self.assertEqual((result["status"], result["covered"], result["required"]), ("PASS", 15, 15))
        self.assertTrue((target / "TASK_CONTEXT.md").is_file())
        self.assertFalse((sandbox / "home").exists())

        section = text("README_AI_KIT.md").split("### 完成第一个任务\n", 1)[1].split("\n### ", 1)[0]
        expected = ["scripts/context_check.py --strict --json",
                    "scripts/lifecycle.py brief --budget 1200",
                    "scripts/lifecycle.py status --require-contracts", "scripts/verify.py --list"]
        steps = commands(section)
        self.assertEqual(steps, [prefix + step.split() for step in expected])
        for cmd in steps:
            subprocess.run([sys.executable, *cmd[1:]], cwd=target, check=True,
                           stdout=subprocess.PIPE, timeout=60)

    def test_quick_start_locations(self):
        sandbox = workspace(self)
        repo = sandbox / "AegisFlowAIKiT"
        name = "AegisFlowAIKiT-v" + text("VERSION").strip()
        _, preview, registration = commands(text("README.md"))
        self.assertEqual(preview[-1], "--dry-run")
        for entry in (repo, repo / "dist" / name, sandbox / "offline" / name):
            with self.subTest(entry=entry):
                entry.mkdir(parents=True)
                profile = sandbox / "user with spaces"
                env = dict(os.environ, USERPROFILE=str(profile), HOME=str(profile))
                target = profile / "AegisFlow-demo"
                for cmd in (preview, registration):
                    self.assertEqual(cmd[cmd.index("--project-root")+1], "~/AegisFlow-demo")
                rows = json.loads(subprocess.check_output(
                    [sys.executable, *preview[1:4], ROOT / "init_ai_kit.py", *preview[5:], "--json"],
                    cwd=entry, env=env, timeout=60))
                plans = [r for r in rows if r["status"] == "PLAN"]
                self.assertTrue(plans)
                self.assertTrue(all(r["message"].startswith(str(target) + " | ") for r in plans))
                self.assertFalse(target.exists())
                self.assertFalse((entry.parent / "demo").exists())

    def test_quick_start_migration(self):
        guide = text("README_AI_KIT.md").split("## v7.3.6 快速体验目录迁移\n", 1)[-1].split("\n## ", 1)[0]
        for marker in ("dist/demo", "~/AegisFlow-demo", ".ai-kit", "备份", "--registration", "回退",
                       "保留原目录名", "deploy/config/", "产品名", "WARN"):
            self.assertIn(marker, guide)
        self.assertIn("v736-快速体验目录迁移", text("README.md"))

    def test_relocate_existing_demo(self):
        sandbox = workspace(self)
        original = sandbox / "dist" / "demo"

        def run(script, project, *args):
            return json.loads(subprocess.check_output(
                [sys.executable, "-B", ROOT / script, "--project-root", project, "--json", *args],
                cwd=sandbox, timeout=60))

        run("init_ai_kit.py", original, "--stack", "general", "--all", "--skill-policy", "local", "--backup")
        rules = original / "AGENTS.md"
        rules.write_bytes(rules.read_bytes() + b"\nLocal note\n")
        backup = shutil.copytree(original, sandbox / "backup")
        examples = {"deploy/config/" + label + ".example.json"
                    for label in ("build", "deploy", "trace", "adapters")}

        def files(folder):
            return {p.relative_to(folder).as_posix(): p.read_bytes()
                    for p in folder.rglob("*") if p.is_file()}

        before = files(original)
        self.assertIn(".ai-kit/manifest.json", before)
        self.assertTrue(any(n.startswith(".ai-kit/backups/") for n in before))
        for name in ("demo", "AegisFlow-demo"):
            with self.subTest(name=name):
                copy = shutil.copytree(backup, sandbox / "projects" / name)
                registration = run("manage_ai_kit.py", copy, "--registration")
                self.assertEqual(registration[0]["status"], "WARN")
                self.assertEqual((registration[0]["covered"], registration[0]["required"]), (15, 15))
                self.assertEqual([(r["path"], r["record"]) for r in registration[1:]], [("AGENTS.md", "changed")])
                rows = run("manage_ai_kit.py", copy, "--upgrade", "--backup", "--dry-run")
                planned = {r["message"].split(" | ")[-1] for r in rows if r["status"] == "PLAN"}
                if name == "demo":
                    self.assertFalse(planned)
                else:
                    self.assertEqual({line for line in planned if ".ai-kit/manifest.json" not in line},
                                     {"更新 " + key for key in examples})
                    self.assertTrue(any(".ai-kit/manifest.json" in line for line in planned))
                self.assertEqual(files(copy), before)
        self.assertEqual(files(backup), before)
        self.assertEqual(files(original), before)

    def test_setup_preview(self):
        guide = text("README_AI_KIT.md")
        section = guide.split("## 一、快速接入\n", 1)[1].split("## 二、", 1)[0]
        examples = [line.split() for line in section.splitlines()
                    if line.startswith("python ") and "init_ai_kit.py" in line]
        self.assertCountEqual([cmd[cmd.index("--stack") + 1] for cmd in examples],
                              ["android", "web", "backend", "embedded"])
        for cmd in examples:
            self.assertTrue({"--project-root", "--backup", "--dry-run"} <= set(cmd))
            self.assertNotIn("--force", cmd)
        section = guide.split("## 六、升级、恢复和卸载\n", 1)[1].split("## 七、", 1)[0]
        for action in ("--upgrade", "--restore", "--uninstall"):
            lines = [line.split() for line in section.splitlines()
                     if line.startswith("python ") and action in line.split()]
            self.assertTrue(lines, action)
            for cmd in lines:
                self.assertIn("--dry-run", cmd)
                self.assertNotIn("--force", cmd)
                if action == "--upgrade":
                    self.assertIn("--backup", cmd)

    def test_distribution_layout(self):
        handoff = text("README_AI_KIT.md")
        self.assertIn("AegisFlowAIKiT/dist/AegisFlowAIKiT-v7.3.5", handoff)
        self.assertNotIn("从同级 dist", handoff)
        self.assertIn("tools/check_dist.py", handoff)

    def test_distribution_history(self):
        notes = text("版本说明.md")
        self.assertIn("| v7.3.5 |", notes)
        self.assertIn("dist/", notes)
        self.assertIn("v7.3.5 版本目录迁移", text("README_AI_KIT.md"))

    def test_version_history(self):
        notes = text("版本说明.md")
        table = notes.split("## 版本能力演进\n", 1)[1].split("\n## ", 1)[0]
        versions = re.findall(r"^\| v(\d+\.\d+\.\d+) \| [^|\n]*\S \|$", table, re.M)
        self.assertEqual(versions[0], text("VERSION").strip())
        self.assertEqual(versions, sorted(set(versions), key=lambda v: tuple(map(int, v.split("."))),
                                          reverse=True))
        self.assertEqual(versions[versions.index("7.3.3"):],
                         "7.3.3 7.3.2 7.3.1 7.3.0 7.2.1 7.2.0 7.0.0 6.0.1 6.0.0 "
                         "5.5.0 5.4.1 5.4.0 5.3.1 5.3.0 5.2.4".split())
        self.assertIn("版本说明.md#版本能力演进", text("README.md"))

    def test_guide_links(self):
        docs = {"README.md", "README_AI_KIT.md", "REGISTRATION.md", "专项验证配置.md",
                "版本说明.md", "templates/LIFECYCLE.md", "templates/deploy/GOVERNANCE.md",
                "templates/deploy/README_DEPLOY.md"}
        for name in sorted(docs):
            body = text(name)
            self.assertEqual(body.count("```") % 2, 0, name)
            for ref in re.findall(r"\]\(([^)]+)\)", prose(body)):
                if ref.startswith(("https://", "mailto:")):
                    continue
                with self.subTest(page=name, link=ref):
                    filename, _, anchor = ref.partition("#")
                    page = ROOT / name
                    dest = (page.parent / filename).resolve() if filename else page
                    self.assertIn(dest.relative_to(ROOT).as_posix(), docs | {"LICENSE", "ROADMAP.md"})
                    self.assertTrue(dest.is_file())
                    if anchor:
                        headings = re.findall(r"^#+ (.*)$", prose(dest.read_text(encoding="utf-8")), re.M)
                        self.assertIn(anchor, [re.sub(r"[^\w -]", "", h.strip().lower()).replace(" ", "-")
                                               for h in headings])

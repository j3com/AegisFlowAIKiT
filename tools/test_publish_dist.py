"""Use a disposable local clone under the maintenance workspace for release tests."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import publish_dist as pub

sys.path.insert(0, str(pub.ROOT / "tests"))
from kit_sandbox import quick_start_commands


class Distribution(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                         GIT_CONFIG_COUNT="0", GIT_ALLOW_PROTOCOL="file",
                         GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
                         GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid")
        env.start()
        self.addCleanup(env.stop)
        build = pub.ROOT / "build"
        pub.check_path(build)
        build.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=build)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / pub.NAME
        subprocess.run(["git", "-c", "core.hooksPath=NUL", "clone", "--local", "--no-hardlinks", "-n",
                        "--quiet", "-c", "core.autocrlf=false", str(pub.ROOT), str(self.root)], check=True)
        # Exercise first publication without checking out historical releases into each fixture.
        pub.git(self.root, "sparse-checkout", "set", "--no-cone", "/*", "!/dist/")
        self.dist = self.root / "dist"
        self.approved()
        # This sparse test repository models the interval before the archive PR.
        pins = self.root / "tools/candidate.json"
        data = json.loads(pins.read_text("utf8"))
        if "published" in data:
            del data["published"]
            pins.write_text(json.dumps(data), encoding="utf8")

    def invoke(self, script="init_ai_kit", *args, kit=None, blocked=False):
        root = self.root.parent
        target, home = root / "sample", root / "home"
        cmd = [sys.executable, "-B", (kit or self.root) / (script + ".py"),
               "--project-root", target, "--codex-home", home, "--json", *args]
        result = subprocess.run(cmd, capture_output=True, timeout=45)
        self.assertEqual(result.returncode, int(blocked), (result.stdout, result.stderr))
        rows = json.loads(result.stdout)
        if blocked:
            self.assertEqual([r["status"] for r in rows], ["FAIL"])
            self.assertIn("dist/AegisFlowAIKiT-", rows[0]["message"])
            self.assertFalse(target.exists() or home.exists())
        return rows

    def approved(self):
        pub.git(self.root, "checkout", "-q", "-B", "main")
        pub.git(self.root, "update-ref", "refs/remotes/origin/main", "HEAD")

    def test_approved_and_read_only(self):
        self.approved()
        (self.root / "TASK_CONTEXT.md").write_text("maintenance only")
        self.invoke()
        pub.git(self.root, "checkout", "-q", "--detach")
        rows = self.invoke("manage_ai_kit", "--registration")
        self.assertEqual(rows[0]["status"], "PASS")
        self.invoke("manage_ai_kit", "--skills")

    def test_branch_blocks_all_writers(self):
        self.approved()
        pub.git(self.root, "checkout", "-qb", "development")
        for cmd in (("init_ai_kit", "--force"), ("manage_ai_kit", "--upgrade", "--scope", "both"),
                    ("manage_ai_kit", "--uninstall"), ("manage_ai_kit", "--restore", "x"),
                    ("manage_ai_kit", "--backup"), ("install_global_codex",),
                    ("install_ui_verify_skill",), ("install_handover_skill",), ("sync_ai_rules",)):
            with self.subTest(cmd=cmd):
                self.invoke(*cmd, blocked=True)
        pub.git(self.root, "checkout", "-q", "--detach")
        self.invoke(blocked=True)

    def test_drift(self):
        self.approved()
        extra = self.root / "templates" / "new.txt"
        extra.write_text("test")
        self.invoke(blocked=True)
        pub.git(self.root, "add", "templates/new.txt")
        self.invoke(blocked=True)
        pub.git(self.root, "commit", "-qm", "test: unapproved local commit")
        self.invoke(blocked=True)
        self.approved()
        (self.root / "VERSION").write_text("0.0.2")
        self.invoke(blocked=True)
        pub.git(self.root, "update-ref", "-d", "refs/remotes/origin/main")
        self.invoke(blocked=True)

    def test_branch_cannot_publish(self):
        pub.git(self.root, "checkout", "-qb", "candidate")
        with self.assertRaisesRegex(ValueError, "main"):
            pub.run(self.root, "publish")
        self.assertFalse(self.dist.exists())

    def test_distribution_source(self):
        kit = pub.run(self.root, "publish")
        version = (kit / "VERSION").read_bytes()
        (kit / "VERSION").write_bytes(b"0.0.1")
        self.invoke(kit=kit, blocked=True)
        (kit / "VERSION").write_bytes(version)
        file = kit / "README.md"
        original = file.read_bytes()
        file.write_bytes(b"modified")
        self.invoke(kit=kit, blocked=True)
        file.write_bytes(original)
        self.invoke(kit=kit)

    def test_runtime_rejects_extras(self):
        kit = pub.run(self.root, "publish")
        for extra in ("note.txt", "common/__pycache__/note", "common/__pycache__/ghost.cpython-311.pyc"):
            path = kit / extra
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"unexpected")
            with self.subTest(extra=extra):
                self.invoke(kit=kit, blocked=True)
                with self.assertRaises(ValueError):
                    pub.run(self.root, "verify")
                self.assertEqual(path.read_bytes(), b"unexpected")
            path.unlink()
        (kit / "empty").mkdir()
        self.invoke(kit=kit, blocked=True)

    def test_valid_cache(self):
        import py_compile
        kit = pub.run(self.root, "publish")
        cache = Path(py_compile.compile(str(kit / "common" / "baseline.py"), doraise=True))
        pub.run(self.root, "verify")
        self.invoke("init_ai_kit", "--dry-run", kit=kit)
        raw = cache.read_bytes()
        for damaged in (raw[:17], raw[:37], raw[:-1], raw[:-1] + bytes([raw[-1] ^ 1])):
            with self.subTest(length=len(damaged)):
                cache.write_bytes(damaged)
                with self.assertRaises(ValueError):
                    pub.run(self.root, "verify")
        cache.write_bytes(b"unexpected")
        self.invoke(kit=kit, blocked=True)
        with self.assertRaises(ValueError):
            pub.run(self.root, "verify")

    def test_cache_marker_in_constant(self):
        import py_compile
        source = self.root / "common" / "baseline.py"
        source.write_bytes(source.read_bytes() + b'\nBLOB = b"prefixZ\\x01[suffix"\n')
        pub.git(self.root, "commit", "-qm", "test: literal marker fixture", "--", "common/baseline.py")
        self.approved()
        kit = pub.run(self.root, "publish")
        cache = Path(py_compile.compile(str(kit / "common" / "baseline.py"), doraise=True))
        pub.run(self.root, "verify")
        raw = cache.read_bytes()
        self.assertIn(b"prefixZ\x01[suffix", raw)
        cache.write_bytes(raw.replace(b"prefixZ\x01[suffix", b"prefixz\x01[suffix"))
        with self.assertRaises(ValueError):
            pub.run(self.root, "verify")

    def test_import_generated_cache(self):
        kit = pub.run(self.root, "publish")
        subprocess.run([sys.executable, "-E", "-c", "import common.baseline, common.kit"],
                       cwd=kit, check=True, timeout=30)
        self.assertTrue(list((kit / "common" / "__pycache__").glob("*.pyc")))
        # An interned punctuation literal can have a different marshal tag in the parent.
        punctuation = sys.intern("[")
        self.assertEqual(punctuation, "[")
        pub.run(self.root, "verify")
        self.invoke(kit=kit)

    def test_links_and_reparse_points(self):
        kit = pub.run(self.root, "publish")
        cache = kit / "common" / "__pycache__"
        target = self.root.parent / "outside"
        target.mkdir()
        if os.name == "nt":
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(cache), str(target)],
                           check=True, stdout=subprocess.DEVNULL)
        else:
            cache.symlink_to(target, target_is_directory=True)
        self.invoke(kit=kit, blocked=True)
        with self.assertRaisesRegex(ValueError, "链接"):
            pub.run(self.root, "verify")
        if os.name != "nt":
            cache.unlink()
            record = kit / pub.RECORD
            saved = target / "original.json"
            record.rename(saved)
            record.symlink_to(saved)
            self.invoke(kit=kit, blocked=True)
            with self.assertRaisesRegex(ValueError, "链接"):
                pub.run(self.root, "verify")

    def test_sandbox_cannot_write_outside(self):
        self.approved()
        pub.git(self.root, "checkout", "-qb", "development")
        with tempfile.TemporaryDirectory(prefix="aegis-test-") as tmp:
            with patch.dict(os.environ, AI_KIT_TEST_ROOT=tmp):
                self.invoke(blocked=True)
                result = subprocess.run([sys.executable, "-B", self.root / "install_handover_skill.py",
                                         "--project-root", tmp, "--codex-home", self.root.parent / "home",
                                         "--scope", "both", "--json"], capture_output=True, timeout=45)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(list(Path(tmp).iterdir()), [])
                self.assertFalse((self.root.parent / "home").exists())

    def test_preview_publish_verify_and_protect(self):
        version = (self.root / "VERSION").read_text().strip()
        target = pub.run(self.root, "dry-run")
        self.assertEqual(target, self.dist / ("AegisFlowAIKiT-v" + version))
        self.assertFalse(self.dist.exists())
        pub.run(self.root, "publish")
        pub.run(self.root, "verify")
        self.assertFalse((target / ".git").exists())
        self.assertFalse((target / "tools").exists())
        self.assertFalse((target / "dist").exists())
        self.assertFalse((self.root.parent / "dist").exists())
        self.assertFalse((target / "TASK_CONTEXT.md").exists())
        for script in ("init_ai_kit.py", "manage_ai_kit.py"):
            subprocess.run([sys.executable, "-B", script, "--help"], cwd=target,
                           stdout=subprocess.DEVNULL, check=True)
        (target / "README.md").write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "拒绝覆盖"):
            pub.run(self.root, "publish")
        with self.assertRaisesRegex(ValueError, "摘要"):
            pub.run(self.root, "verify")
        self.assertEqual((target / "README.md").read_bytes(), b"keep")

    def test_distinct_versions_coexist(self):
        for version in ("0.0.1", "0.0.2"):
            (self.root / "VERSION").write_bytes(version.encode("ascii"))
            route = self.root / "ROADMAP.md"
            route.write_text(route.read_text("utf8").replace("|7.0.0|", "|"+version+"|").replace("|0.0.1|", "|"+version+"|"), encoding="utf8")
            pub.git(self.root, "commit", "-qm", "test: fixture " + version, "--", "VERSION", "ROADMAP.md")
            self.approved()
            target = pub.run(self.root, "publish")
            self.assertEqual(target, self.dist / ("AegisFlowAIKiT-v" + version))
            pub.run(self.root, "verify")
        self.assertEqual((self.dist / "AegisFlowAIKiT-v0.0.1" / "VERSION").read_bytes(), b"0.0.1")
        self.assertEqual(len(list(self.dist.iterdir())), 2)

    def test_evidence_guard_legacy(self):
        from templates import lifecycle as lc
        historical = (self.root/"docs/verification/KIT-701-after.md").read_bytes()
        for case in ("test_metrics_point_source", "test_metrics_point_task", "test_metrics_identity_cli",
                     "test_efficiency_metrics", "test_metrics"):
            with self.subTest(case=case):
                self.assertTrue(lc.passed_case(historical, case))
                self.assertFalse(lc.passed_case(historical+b" ", case))

    def test_archived_source_verification(self):
        target = pub.run(self.root, "publish")
        pins = self.root / "tools/candidate.json"
        data = json.loads(pins.read_text("utf8"))
        record = target / pub.RECORD
        data["published"] = {"commit": json.loads(record.read_text("utf8"))["commit"],
                             "manifest": pub.hashlib.sha256(record.read_bytes()).hexdigest()}
        pins.write_text(json.dumps(data), encoding="utf8")
        pub.git(self.root, "commit", "-qm", "test: archive marker", "--", "tools/candidate.json")
        self.approved()
        # An archive stored at the current release commit is verifiable after maintenance.
        # For an existing archive, exercise the real published source in the complete checkout.
        original = pub.git(self.root, "log", "-1", "--first-parent", "--format=%H", "--", "VERSION").decode().strip()
        if original == data["published"]["commit"]:
            pub.run(self.root, "verify")
        else:
            with self.assertRaisesRegex(ValueError, "原正式提交"):
                pub.run(self.root, "verify")
        with self.assertRaisesRegex(ValueError, "拒绝覆盖"):
            pub.run(self.root, "publish")

    def test_update_guidance_routes_required(self):
        self.check_omissions(range(262, 266))

    def test_advice_routes_required(self):
        self.check_omissions(range(245, 262))

    def test_reserved_paths_routes_required(self):
        self.check_omissions(range(239, 245))

    def test_documents_routes_required(self):
        self.check_omissions(range(157, 239))

    def test_site_clock_routes_required(self):
        self.check_omissions(range(152, 157))

    def test_evolution_routes_required(self):
        self.check_omissions(range(100, 152))

    def test_evidence_routes_required(self):
        self.check_omissions(range(93, 100))

    def test_time_basis_routes_required(self):
        self.check_omissions(range(89, 93))

    def test_efficiency_routes_required(self):
        self.check_omissions(range(83, 89))

    def test_quick_start_routes_required(self):
        self.check_omissions((81, 82))

    def test_quick_start_real_locations(self):
        archive = pub.run(self.root, "publish")
        offline = shutil.copytree(archive, self.root.parent / "offline" / archive.name)
        for i, kit in enumerate((self.root, archive, offline)):
            with self.subTest(kit=kit):
                profile = self.root.parent / f"user profile {i}"
                target = profile / "AegisFlow-demo"
                home = profile / "codex"
                env = dict(os.environ, HOME=str(profile), USERPROFILE=str(profile), CODEX_HOME=str(home))
                env.pop("AI_KIT_TEST_ROOT", None)
                _, preview, register = quick_start_commands((kit / "README.md").read_text("utf8"))

                def invoke(cmd):
                    return json.loads(subprocess.check_output(
                        [sys.executable, *cmd[1:], "--json"], cwd=kit, env=env, timeout=60))

                plans = [row for row in invoke(preview) if row["status"] == "PLAN"]
                self.assertTrue(plans)
                self.assertTrue(all(row["message"].startswith(str(target) + " | ") for row in plans))
                self.assertFalse(target.exists())
                invoke(preview[:-1])
                self.assertTrue((target / "TASK_CONTEXT.md").is_file())
                row = invoke(register)[0]
                self.assertEqual((row["status"], row["covered"], row["required"]), ("PASS", 15, 15))
                self.assertFalse((kit.parent / "demo").exists())
                self.assertFalse(home.exists())
        pub.run(self.root, "verify")

    def test_dist_routes_required(self):
        self.check_omissions((79, 80))

    def test_user_docs_route_omission(self):
        self.check_omissions(range(75, 79))

    def test_approval_route_omission(self):
        self.check_omissions((73, 74))

    def test_handoff_route_omission(self):
        self.check_omissions(range(69, 73))

    def test_read_plan_route_omission(self):
        self.check_omissions(range(65, 69))

    def test_contract_route_omission(self):
        self.check_omissions(range(58, 65))

    def test_recovery_route_omission(self):
        self.check_omissions((55, 56, 57))

    def check_omissions(self, numbers):
        route = self.root / "ROADMAP.md"
        source = route.read_text("utf8")
        for number in numbers:
            with self.subTest(number=number):
                changed = source.replace(f"|REQ-{number}|", f"|REQ-absent-{number}|")
                self.assertNotEqual(source, changed)
                route.write_text(changed, encoding="utf8")
                pub.git(self.root, "commit", "-qm", "test: changed required route", "--", "ROADMAP.md")
                self.approved()
                with self.assertRaisesRegex(ValueError, "缺少已登记的基线路线"):
                    pub.run(self.root, "dry-run")

    def test_roadmap_omission(self):
        route = self.root / "ROADMAP.md"
        route.write_text("\n".join(route.read_text("utf8").splitlines()[:-1])+"\n", encoding="utf8")
        pub.git(self.root, "commit", "-qm", "test: omitted route", "--", "ROADMAP.md")
        self.approved()
        with self.assertRaisesRegex(ValueError, "路线"):
            pub.run(self.root, "publish")
        self.assertFalse(self.dist.exists())

    def test_dirty_and_invalid_version(self):
        (self.root / "VERSION").write_text("../unexpected")
        with self.assertRaisesRegex(ValueError, "未提交"):
            pub.run(self.root, "publish")
        pub.git(self.root, "commit", "-qm", "test: invalid version", "--", "VERSION")
        with self.assertRaisesRegex(ValueError, "VERSION"):
            pub.run(self.root, "publish")
        self.assertFalse(self.dist.exists())

    def test_unrelated_local_files_and_missing_output(self):
        (self.root / "TASK_CONTEXT.md").write_text("private")
        target = pub.run(self.root, "publish")
        self.assertFalse((target / "TASK_CONTEXT.md").exists())
        (target / ".git").mkdir()
        with self.assertRaisesRegex(ValueError, "额外"):
            pub.run(self.root, "verify")
        (target / ".git").rmdir()
        (target / "local.txt").write_text("extra")
        with self.assertRaisesRegex(ValueError, "额外"):
            pub.run(self.root, "verify")
        (target / "local.txt").unlink()
        (target / "VERSION").unlink()
        with self.assertRaisesRegex(ValueError, "缺少"):
            pub.run(self.root, "verify")


class ArchiveChecks(unittest.TestCase):
    def test_history_and_modes(self):
        import check_dist
        version = "7.3.4"
        folder = pub.ROOT / "dist" / (pub.NAME + "-v" + version)
        original = json.loads((folder / pub.RECORD).read_text("utf8"))["commit"]
        tracked = check_dist.tree(pub.ROOT, "HEAD", "dist/" + folder.name)
        entries = {path.split("/", 2)[2]: pair for path, pair in tracked.items()}
        check_dist.compare(pub.ROOT, folder, version, original, entries)
        for override in ({"VERSION": ("100755", entries["VERSION"][1])},
                         {"VERSION": ("100644", "0" * 40)}, {"unexpected": entries["VERSION"]}):
            with self.subTest(change=override), self.assertRaises(ValueError):
                check_dist.compare(pub.ROOT, folder, version, original, {**entries, **override})

    def test_manifest_drift(self):
        import check_dist
        import shutil
        version = "7.3.4"
        folder = pub.ROOT / "dist" / (pub.NAME + "-v" + version)
        original = json.loads((folder / pub.RECORD).read_text("utf8"))["commit"]
        tracked = check_dist.tree(pub.ROOT, "HEAD", "dist/" + folder.name)
        entries = {path.split("/", 2)[2]: pair for path, pair in tracked.items()}
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / folder.name
            shutil.copytree(folder, copy)
            manifest = copy / pub.RECORD
            manifest.write_bytes(manifest.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "检出内容"):
                check_dist.compare(pub.ROOT, copy, version, original, entries)
            entries[pub.RECORD] = ("100644", pub.git(pub.ROOT, "hash-object", "--no-filters", str(manifest)).decode().strip())
            with self.assertRaisesRegex(ValueError, "清单"):
                check_dist.compare(pub.ROOT, copy, version, original, entries)


if __name__ == "__main__":
    unittest.main(verbosity=2)

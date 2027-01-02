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

    def test_cycle_scope_routes_required(self):
        self.check_omissions(range(281, 291))

    def test_cycle_routes_required(self):
        self.check_omissions(range(266, 281))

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


class ReleaseWorkspace(unittest.TestCase):
    """Use a real source/archive pair. Never alter the parent checkout or publish again."""

    @classmethod
    def setUpClass(cls):
        import check_release_workspace as guard
        cls.guard = guard
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                         GIT_CONFIG_COUNT="0", GIT_ALLOW_PROTOCOL="file")
        env.start()
        cls.addClassCleanup(env.stop)
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
            os.environ.pop(key, None)
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.temp = Path(tmp.name).resolve()
        cls.repo = cls.temp / pub.NAME
        cls.relative = "dist/AegisFlowAIKiT-v7.8.1"
        cls.folder = cls.repo / cls.relative
        cls.archive = pub.git(pub.ROOT, "log", "--first-parent", "--reverse", "--format=%H",
                              "--", cls.relative).decode().splitlines()[0]
        cls.source = pub.git(pub.ROOT, "rev-parse", cls.archive + "^").decode().strip()
        pub.git(pub.ROOT, "clone", "--shared", "--quiet", "--no-checkout",
                "-c", "core.autocrlf=false", str(pub.ROOT), str(cls.repo))

    def setUp(self):
        # A fresh checkout of these two known revisions is local to this test class.
        pub.git(self.repo, "checkout", "--detach", "--quiet", self.source)
        self.note = self.repo / "docs/tasks/手改 one.md"
        self.tracked = self.repo / "AUTHORS.md"
        self.note.write_bytes(b"draft")
        self.addCleanup(self.note.unlink, missing_ok=True)
        old = self.tracked.read_bytes()
        self.tracked.write_bytes(old + b"\nlocal")
        self.addCleanup(self.tracked.write_bytes, old)
        self.before = self.guard.audit(self.repo, "before", approved_head=self.source)
        self.assertEqual(self.before["local_count"], 2)
        self.digest = self.before["workspace_sha256"]

    def pending(self):
        shutil.copytree(pub.ROOT / self.relative, self.folder)
        self.addCleanup(self.keep_copy)

    def keep_copy(self):
        # Only move the untracked copy in the disposable fixture, never a tracked release.
        if self.folder.exists() and not pub.git(self.repo, "ls-files", "--", self.relative):
            self.folder.rename(self.temp / self._testMethodName)

    def check_phase(self, phase="pending"):
        return self.guard.audit(self.repo, phase, self.digest,
                                approved_head=pub.git(self.repo, "rev-parse", "HEAD").decode().strip())

    def test_round_trip(self):
        self.pending()
        self.assertEqual(self.check_phase()["files"], 154)
        with self.assertRaises(ValueError):
            self.guard.audit(self.repo, "before", approved_head=self.source)
        self.keep_copy()
        pub.git(self.repo, "checkout", "--detach", "--quiet", self.archive)
        before = pub.git(self.repo, "status", "--porcelain", "-z", "-uall")
        self.assertEqual(self.check_phase("archived")["source"], self.source)
        self.assertEqual(pub.git(self.repo, "status", "--porcelain", "-z", "-uall"), before)
        with self.assertRaises(ValueError):
            self.check_phase()
        path = self.folder / "VERSION"
        original = path.read_bytes()
        try:
            path.write_bytes(b"7.8.2\n")
            with self.assertRaises(ValueError):
                self.check_phase("archived")
        finally:
            path.write_bytes(original)

    def test_local_drift(self):
        self.pending()
        for path in (self.note, self.tracked):
            with self.subTest(path=path.name):
                saved = path.read_bytes()
                path.write_bytes(saved[:-1] + b"X")
                with self.assertRaisesRegex(ValueError, "workspace_changed"):
                    self.check_phase()
                path.write_bytes(saved)
        self.note.unlink()
        with self.assertRaises(ValueError):
            self.check_phase()

    def test_pending_tree(self):
        self.pending()
        for name in ("VERSION", pub.RECORD):
            with self.subTest(name=name):
                path = self.folder / name
                old = path.read_bytes()
                path.write_bytes(b"X" + old[1:])
                with self.assertRaises(ValueError):
                    self.check_phase()
                path.unlink()
                with self.assertRaises(ValueError):
                    self.check_phase()
                path.write_bytes(old)
        for name in ("extra.txt", "ignored.pyc"):
            path = self.folder / name
            path.write_bytes(b"extra")
            with self.assertRaises(ValueError):
                self.check_phase()
            path.unlink()

    def test_unrelated_distribution(self):
        self.pending()
        extra = self.repo / (self.relative + "0") / "extra.md"
        extra.parent.mkdir()
        extra.write_bytes(b"other")
        self.addCleanup(extra.parent.rmdir)
        self.addCleanup(extra.unlink, missing_ok=True)
        with self.assertRaisesRegex(ValueError, "unexpected_dist"):
            self.check_phase()
        extra.unlink()
        old = self.repo / "dist/AegisFlowAIKiT-v7.7.0/VERSION"
        self.addCleanup(old.write_bytes, old.read_bytes())
        old.write_bytes(b"7.7.9\n")
        with self.assertRaisesRegex(ValueError, "unexpected_dist"):
            self.check_phase()

    def test_staged(self):
        self.pending()
        for path in (self.note, self.folder / "VERSION"):
            with self.subTest(name=path.name):
                name = path.relative_to(self.repo).as_posix()
                pub.git(self.repo, "add", "--", name)
                try:
                    with self.assertRaisesRegex(ValueError, "unsupported_status"):
                        self.check_phase()
                finally:
                    pub.git(self.repo, "restore", "--staged", "--", name)

    def test_workspace_registration(self):
        self.pending()
        path = self.repo / "tools/candidate.json"
        self.addCleanup(path.write_bytes, path.read_bytes())
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "registration_changed"):
            self.check_phase()

    def test_require_proof(self):
        self.pending()
        for phase, value in (("pending", None), ("archived", "bad"), ("pending", "0"*64),
                             ("wrong", None), ("before", self.digest)):
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                self.guard.audit(self.repo, phase, value, approved_head=self.source)

    def test_candidate_cannot_stand_in_for_merge(self):
        pub.git(self.repo, "checkout", "--detach", "--quiet", self.archive + "^2")
        with self.assertRaisesRegex(ValueError, "archive_parents"):
            self.check_phase("archived")

    def test_hidden_local_edit(self):
        self.pending()
        name = "AUTHORS.md"
        for flag in ("assume-unchanged", "skip-worktree"):
            with self.subTest(flag=flag):
                pub.git(self.repo, "update-index", "--" + flag, name)
                try:
                    with self.assertRaisesRegex(ValueError, "hidden_index_entry"):
                        self.check_phase()
                finally:
                    pub.git(self.repo, "update-index", "--no-" + flag, name)

    def test_ignored_insert_during_check(self):
        self.pending()
        verify = pub.verify

        def drift(*args):
            verify(*args)
            (self.folder / "ignored.pyc").write_bytes(b"unexpected")

        with patch.object(pub, "verify", drift):
            with self.assertRaises(ValueError):
                self.check_phase()

    def test_pending_changed_after_verify(self):
        self.pending()
        verify = pub.verify

        def drift(*args):
            verify(*args)
            (self.folder / "VERSION").write_bytes(b"7.8.2\n")

        with patch.object(pub, "verify", drift):
            with self.assertRaisesRegex(ValueError, "release_changed"):
                self.check_phase()

    def test_private_cli_error(self):
        tool = pub.ROOT / "tools/check_release_workspace.py"
        proc = subprocess.run([sys.executable, "-B", str(tool), "--phase", "private-path"],
                              capture_output=True, timeout=30)
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn(b"private-path", proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["reason"], "invalid_arguments")

    def test_source_candidate_and_wrong_approval(self):
        with self.assertRaisesRegex(ValueError, "head_changed"):
            self.guard.audit(self.repo, "before", approved_head=self.archive)
        # The candidate's own VERSION introduction has one parent, not an approved merge.
        candidate = pub.git(self.repo, "rev-parse", self.source + "^2").decode().strip()
        first = pub.git(self.repo, "log", "-1", "--first-parent", "--format=%H", candidate,
                        "--", "VERSION").decode().strip()
        pub.git(self.repo, "checkout", "--detach", "--quiet", first)
        with self.assertRaisesRegex(ValueError, "source_parents"):
            self.guard.audit(self.repo, "before", approved_head=first)

    def test_read_only(self):
        self.pending()
        index = self.repo / ".git/index"
        original = (index.read_bytes(), index.stat().st_mtime_ns)
        fake = self.temp / "must-not-use.index"
        with patch.dict(os.environ, GIT_INDEX_FILE=str(fake), GIT_OPTIONAL_LOCKS="1"):
            result = self.guard.audit(self.repo, "pending", self.digest, approved_head=self.source)
            self.assertEqual(os.environ["GIT_INDEX_FILE"], str(fake))
            self.assertEqual(os.environ["GIT_OPTIONAL_LOCKS"], "1")
        self.assertNotIn("draft", json.dumps(result))
        self.assertNotIn("AUTHORS", json.dumps(result))
        self.assertFalse(fake.exists())
        self.assertEqual((index.read_bytes(), index.stat().st_mtime_ns), original)

    def test_changed_during_check(self):
        self.pending()
        verify = pub.verify

        def drift(*args):
            verify(*args)
            self.note.write_bytes(b"edits")
        with patch.object(pub, "verify", drift):
            with self.assertRaisesRegex(ValueError, "workspace_changed"):
                self.check_phase()


if __name__ == "__main__":
    unittest.main(verbosity=2)

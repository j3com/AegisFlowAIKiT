"""Replay both sides of the v7.2.0 promotion in a disposable, offline checkout."""
from contextlib import contextmanager
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

from check_candidate import ROOT, check_trace, git, load, publication_base, verify, verify_publication


# Freeze the transition independently of future edits to tools/candidate.json.
RELEASE = "2f74340e4b46d6cbbb80555be4cd3c822104ba07"
REPORT = "docs/verification/BASELINE-7.2.0.md"
PUBLISHED = dict(commit=RELEASE,
                 head="d811d954d181b775e7a8406434875ef2b22fba35",
                 tree="627f586af42c97f7f4b1b4648284dbd05e1e3ce1",
                 evidence="5588d5140e2453eed24d7ebb0b6e3ea1c170ff2337679aa484331c49838dac4e",
                 manifest="5f54134722817de6ca375490310aadf9446e27f30dc52999120164756b2c2b75")


class TraceTests(unittest.TestCase):
    def test_practice_replay(self):
        from replay_practice import replay
        self.assertEqual(replay(), dict(pairs=85, false_allow=25, false_block=20, remaining=0))

    def test_practice_replay_drift(self):
        from unittest.mock import patch
        import replay_practice as trial
        with patch.object(trial, "run", return_value=["allow"] * 85):
            with self.assertRaisesRegex(ValueError, "trial_mismatch"):
                trial.replay()

    def test_policy_replay(self):
        from replay_policy import replay
        self.assertEqual(replay(), dict(pairs=18, false_allow=9, false_block=0, remaining=0))

    def test_policy_worker_directory(self):
        from unittest.mock import patch
        import replay_policy as policy

        # A noncanonical spelling also exercises this on volumes without 8.3 aliases.
        with tempfile.TemporaryDirectory() as home:
            root = Path(home).resolve(strict=True)
            (root / "nested").mkdir()
            with patch.object(tempfile, "TemporaryDirectory") as temp, \
                    patch.object(subprocess, "run", wraps=subprocess.run) as invoke:
                temp.return_value.__enter__.return_value = str(root / "nested" / "..")
                actual = policy.run(policy.AFTER)
            self.assertEqual(actual, {key: step for key, _, _, step in policy.CASES})
            self.assertEqual(Path(invoke.call_args.kwargs["cwd"]), root)
            self.assertEqual(Path(invoke.call_args.kwargs["env"]["CODEX_HOME"]), root)

    def test_policy_outcomes(self):
        from unittest.mock import patch
        import replay_policy as trial
        expected = {key: step for key, _, _, step in trial.CASES}
        for broken in ({}, dict.fromkeys(expected, "verify_full"), dict.fromkeys(expected, "test_first"),
                       dict(expected, directory="missing_or_large_file")):
            with patch.object(trial, "run", side_effect=[expected, broken]):
                with self.assertRaisesRegex(ValueError, "policy_outcome"):
                    trial.compare()
        with patch.object(trial, "run", side_effect=[expected, expected]):
            with self.assertRaisesRegex(ValueError, "trial_mismatch"):
                trial.replay()

    def test_policy_evidence(self):
        from unittest.mock import patch
        import replay_policy as trial
        stored = json.loads(trial.REPORT.read_bytes())
        with tempfile.TemporaryDirectory() as home:
            local = Path(home)/"report.json"
            with patch.object(trial, "REPORT", local), patch.object(trial, "compare", return_value=stored["cases"]):
                with self.assertRaisesRegex(ValueError, "trial_file"):
                    trial.replay()
                local.write_text(json.dumps(dict(stored, verdict="test_effective_quality FAIL")), "utf8")
                with self.assertRaisesRegex(ValueError, "trial_mismatch"):
                    trial.replay()

    def test_policy_fixture_guard(self):
        import replay_policy as trial
        from templates.lifecycle import HEADER

        def advice(root, data):
            (root/"AGENTS.md").write_text("different", "utf8")
            return dict(status="ADVISORY", full_gate_required=True, next_step="test_first",
                        local="targeted", task="TASK-1")

        with tempfile.TemporaryDirectory() as home:
            with self.assertRaisesRegex(ValueError, "fixture_changed"):
                trial.observe(Path(home)/"write", advice, HEADER)
            with self.assertRaisesRegex(ValueError, "unexpected_advice"):
                trial.observe(Path(home)/"bypass",
                              lambda r, data: dict(advice(r, data), full_gate_required=False), HEADER)

    def test_policy_directory_guard(self):
        from unittest.mock import patch
        import replay_policy as trial
        from templates.lifecycle import HEADER

        def remove_input(root, data):
            path = root/"deploy/config/quality.json"
            self.assertTrue(path.is_dir())
            path.rmdir()
            return dict(status="ADVISORY", full_gate_required=True, next_step="verify_full",
                        local="full", task="TASK-1")

        directory, = (case for case in trial.CASES if case[0] == "directory")
        with tempfile.TemporaryDirectory() as home, patch.object(trial, "CASES", (directory,)):
            with self.assertRaisesRegex(ValueError, "fixture_changed"):
                trial.observe(Path(home)/"projects", remove_input, HEADER)

    def test_cycle_scope_trace(self):
        check_trace(ROOT, "8.1.0", "8522e51b0059a7111b4e3fd1b5d54bb9e756e97c")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "8.1.0", "d60aea903165d267ae4df50c59028cd948999148")

    def test_cycle_trace(self):
        check_trace(ROOT, "8.0.0", "befc559e546031127230217c55c0398d16d4922d")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "8.0.0", "cbc70351a730e5c9e264101df0a94c4bb7c17147")

    def test_update_guidance_trace(self):
        check_trace(ROOT, "7.8.1", "7c0cb43f4381a87a1f5451fe4fff984010e6726e")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.8.1", "8ed08e8a111b3d40dff0cc4fdc46c5fd73c04a91")

    def test_advice_trace(self):
        check_trace(ROOT, "7.8.0", "a18e83e4874d1f24d3f10e9c080c264c597d13da")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.8.0", "d28d805593f56b256295792d378a732c170f1a43")

    def test_reserved_paths_trace(self):
        check_trace(ROOT, "7.7.1", "e389ed85b13e976bad619288339d913d4c2e0680")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.7.1", "3ff8212947cfd2d4d309fbaf7556f7411e671ec9")

    def test_site_clock_trace(self):
        check_trace(ROOT, "7.6.0", "a4417cf42ac0edabef279dbbf21e89b4828cdaf8")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.6.0", "e51739e9dbafade985fd5afe6816b60b748b7d9d")

    def test_evolution_trace(self):
        check_trace(ROOT, "7.5.0", "971682b4a78fda95a7efbebf140bbdfbbac8229f")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.5.0", "847fa4962870d8a1d342946b3f98a150ab0e8adf")

    def test_evidence_trace(self):
        check_trace(ROOT, "7.4.2", "971682b4a78fda95a7efbebf140bbdfbbac8229f")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.4.2", "563970be858e08d1ae829ce465aca4cc6a7d7e91")

    def test_time_basis_trace(self):
        check_trace(ROOT, "7.4.1", "f36581bc286237c5dc7788ff49999c8b6d9cc8af")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.4.1", "6788affe363bcf7b2ed9dad5be2c0a6cde3230ff")

    def test_efficiency_trace(self):
        check_trace(ROOT, "7.4.0", "d1914dc9f2bd310a5ad65b20954b9f76ff56a55e")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.4.0", "0ba0f0a46b666e3c7555fc8c630d1b7faa40fda4")

    def test_quick_start_trace(self):
        check_trace(ROOT, "7.3.6", "ad8c84252828fc80409d64f9f142ad4503ac6aed")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.3.6", "ed14624a26af1ff0a31ef4bd6826e7e4dc9d615d")

    def test_project_dist_publication_chain(self):
        pins = dict(version="7.3.5", release="7a5ed5e233a1541b0c2092afc80a50e413a95896",
                    maintenance="85346b5a37dc98d0002007ee368baa8406f61470")
        head = "5e4d16e32dd2b805339ce33612483a8ef2f80575"
        self.assertEqual(publication_base(ROOT, pins, head), pins["release"])
        for bad, wrong_head in [(dict(pins, release=pins["maintenance"]), head),
                                (dict(pins, maintenance=pins["release"]), head),
                                (pins, pins["maintenance"])]:
            with self.assertRaisesRegex(ValueError, "publication_chain"):
                publication_base(ROOT, bad, wrong_head)

    def test_project_dist_trace(self):
        check_trace(ROOT, "7.3.5", "85346b5a37dc98d0002007ee368baa8406f61470")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.3.5", "7a5ed5e233a1541b0c2092afc80a50e413a95896")

    def test_user_docs_trace(self):
        check_trace(ROOT, "7.3.4", "646063e2b0238f0ebc7f27a6133df0ac9073c486")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.3.4", "5a81b5b094f4af139bedbf518f31a881737276ec")

    def test_approval_reading_trace(self):
        check_trace(ROOT, "7.3.3", "5e868a9bb583138133edb3daa542233915ed197f")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.3.3", "4b8b352ba989d77855801caa67f07216ec962a7c")

    def test_handoff_trace(self):
        check_trace(ROOT, "7.3.2", "89a7ce12f8dfabb2b59dcd688535e38c2f5d595b")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.3.2", "2ddb0c39f68b7e5a941c21a89c53a468607d3da7")

    def test_read_plan_trace(self):
        check_trace(ROOT, "7.3.1", "d5206c8cc4529053f1170664d1ccf1acd6ca280c")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.3.1", "6179cd15906d56605c2ac3394952faf339a8f958")

    def test_contract_trace(self):
        check_trace(ROOT, "7.3.0", "452548f59fd099e7de82dde9040cb2a937bc80dc")
        with self.assertRaisesRegex(ValueError, "maintenance_record"):
            check_trace(ROOT, "7.3.0", RELEASE)

    def test_candidate_trace(self):
        base = "ecf1a2410fb9bfd61862c4e2f4d5bada79c4abbb"
        check_trace(ROOT, "7.2.1", base)
        with self.assertRaisesRegex(ValueError, "trace_version"):
            check_trace(ROOT, "7.2.2", base)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / "docs/verification"
            folder.mkdir(parents=True)
            data = dict(vcs="git", version="7.2.1", base=base, check=True)
            (folder / "KIT-720-trace.json").write_text(json.dumps(data), encoding="utf8")
            path = folder / "KIT-721A-trace.json"
            for change in (dict(vcs="svn"), dict(version="7.2.0"), dict(base=RELEASE),
                           dict(check=False), dict(check=1), dict(head=RELEASE)):
                path.write_text(json.dumps({**data, **change}), encoding="utf8")
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "maintenance_record"):
                    check_trace(root, "7.2.1", base)


class PromotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve() / "kit"
        git(ROOT, "clone", "--shared", "-qn", "-c", "core.autocrlf=false", str(ROOT), str(cls.root))
        git(cls.root, "checkout", "-q", "--detach", RELEASE)
        cls.pins = load(cls.root, "tools/candidate.json")
        cls.final = dict(cls.pins, published=PUBLISHED)
        (cls.root / REPORT).write_bytes((ROOT / REPORT).read_bytes())

    @contextmanager
    def replace(self, name, old, new):
        path = self.root / name
        before = path.read_bytes()
        self.assertEqual(before.count(old.encode()), 1)
        path.write_bytes(before.replace(old.encode(), new.encode()))
        try:
            yield
        finally:
            path.write_bytes(before)

    def directory(self, version="7.2.0"):
        return self.replace("ARCHITECTURE.md", "v7.0.0/  当前正式发布目录",
                            f"v{version}/  当前正式发布目录")

    def phase(self, phase):
        return self.replace("CONTEXT.md", "handoff-phase: candidate", "handoff-phase: " + phase)

    def test_contract_upgrade(self):
        self.upgrade_from("348de6e750ff631018e2e6155621d534852fa36e", contracts=True)

    def test_handoff_upgrade(self):
        for name in ("context_check.py", "lifecycle.py"):
            with self.subTest(script=name):
                self.upgrade_from("2ddb0c39f68b7e5a941c21a89c53a468607d3da7", script_name=name, reading=True)

    def test_read_plan_upgrade(self):
        self.upgrade_from("6179cd15906d56605c2ac3394952faf339a8f958", script_name="lifecycle.py")

    def upgrade_from(self, previous, **options):
        with tempfile.TemporaryDirectory() as tmp:
            self.root = Path(tmp).resolve() / "kit"
            git(ROOT, "clone", "--shared", "-qn", "-c", "core.autocrlf=false", str(ROOT), str(self.root))
            git(self.root, "checkout", "-q", "--detach", previous)
            for edited in (False, True):
                with self.subTest(edited=edited):
                    self.recovery_upgrade(edited, **options)

    def recovery_upgrade(self, edited, contracts=False, script_name="portfolio.py", reading=False):
        tmp = tempfile.TemporaryDirectory(prefix="aegis-test-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        target, home = root / "project", root / "home"
        env = dict(os.environ, AI_KIT_TEST_ROOT=str(root), CODEX_HOME=str(home))

        def invoke(script, *args, fail=False):
            run = subprocess.run([sys.executable, "-B", "-X", "utf8", script, *args],
                                 cwd=root, env=env, capture_output=True, timeout=60)
            self.assertEqual(run.returncode, int(fail), (run.stdout, run.stderr))
            return json.loads(run.stdout)

        def manage(*args, fail=False):
            return invoke(ROOT / "manage_ai_kit.py", "--scope", "project", *common, *args, fail=fail)

        def inventory():
            return {p.relative_to(target): p.read_bytes() for p in target.rglob("*")
                    if p.is_file() and target / ".ai-kit/backups" not in p.parents}

        common = ("--json", "--project-root", target, "--codex-home", home)
        invoke(self.root / "init_ai_kit.py", *common, "--stack", "general", "--all")
        relative = "scripts/" + script_name
        script = target / relative

        def check_pair(code):
            result = subprocess.run([sys.executable, "-B", "scripts/lifecycle.py", "status",
                                     "--require-contracts"], cwd=target, env=env, capture_output=True, timeout=60)
            self.assertEqual(result.returncode, code, (result.stdout, result.stderr))
            if code == 1:
                self.assertEqual(json.loads(result.stdout)["reason"], "contract_upgrade_required")
            if code == 0:
                self.assertEqual(json.loads(result.stdout)["context"]["status"], "PASS")

        if contracts:
            check_pair(2)
        if edited:
            script.write_bytes(script.read_bytes() + b"\n# local edit\n")
        (target / "unmanaged.txt").write_bytes(b"local note")
        original = inventory()  # Independent copy also covers files outside the manifest.
        manage("--backup")
        preview = manage("--upgrade", "--backup", "--dry-run")
        self.assertEqual(original, inventory())
        applied = manage("--upgrade", "--backup")
        self.assertEqual(preview[:-1], applied[:-1])
        snapshot = applied[-1]["message"].split()[-1]
        upgraded = inventory()
        if contracts:
            check_pair(1 if edited else 0)
        if reading and (not edited or script_name == "context_check.py"):
            request = target / "read.json"
            request.write_text(json.dumps(dict(files=["unmanaged.txt"], required=[],
                                               optional=[], risk="L2")), encoding="utf8")
            result = invoke(target / "scripts/lifecycle.py", "read-plan", "--root", target,
                            "--input", "read.json", fail=edited)
            if edited:
                self.assertEqual(result["reason"], "handoff_upgrade_required")
            else:
                self.assertEqual(result["mode"], "full")
                self.assertTrue(result["full_gate_required"])
            request.unlink()
        rows = manage("--registration", fail=edited)
        self.assertEqual(original[Path("unmanaged.txt")], upgraded[Path("unmanaged.txt")])
        self.assertEqual(json.loads(upgraded[Path(".ai-kit/manifest.json")])["version"],
                         (ROOT / "VERSION").read_text().strip())
        if edited:
            self.assertEqual(original[Path(relative)], script.read_bytes())
            self.assertTrue(any(r["status"] == "WARN" and relative in r["message"]
                                for r in preview))
            self.assertTrue(any(r["status"] == "FAIL" and r.get("path") == relative
                                for r in rows))
        else:
            self.assertEqual(rows[0]["status"], "PASS")
            self.assertEqual(script.read_text("utf8"), (ROOT / "templates" / script_name).read_text("utf8"))
        for args in [("--dry-run",), ()]:
            self.assertFalse(any(r["status"] == "PLAN" for r in manage("--upgrade", *args)))
            self.assertEqual(upgraded, inventory())
        manage("--restore", snapshot, "--dry-run")
        self.assertEqual(upgraded, inventory())
        manage("--restore", snapshot)
        self.assertEqual(original, inventory())
        if contracts:
            check_pair(2)

    def test_recovery_upgrade(self):
        self.recovery_upgrade(False)

    def test_recovery_upgrade_preserves_edits(self):
        self.recovery_upgrade(True)

    def test_candidate(self):
        self.assertEqual(verify(self.root, self.pins, RELEASE)["phase"], "candidate")
        with self.directory(), self.assertRaisesRegex(ValueError, "directory_version"):
            verify(self.root, self.pins)
        with self.phase("source"), self.assertRaisesRegex(ValueError, "handoff_phase"):
            verify(self.root, self.pins)

    def test_source(self):
        with self.directory(), self.phase("source"):
            result = verify(self.root, self.final, RELEASE)
            self.assertEqual((result["phase"], result["published"]), ("source", RELEASE))
            with self.assertRaisesRegex(ValueError, "checkout_revision"):
                verify(self.root, self.final, PUBLISHED["head"])

    def test_released(self):
        with self.directory(), self.phase("released -->\n<!-- release-evidence: " + REPORT):
            self.assertEqual(verify(self.root, self.final)["phase"], "released")
            with self.replace("CONTEXT.md", REPORT, "docs/verification/missing.md"):
                with self.assertRaisesRegex(ValueError, "invalid_handoff"):
                    verify(self.root, self.final)

    def test_phase_and_directory(self):
        with self.directory(), self.assertRaisesRegex(ValueError, "handoff_phase"):
            verify(self.root, self.final)
        with self.phase("source"):
            for name in ("7.0.0", "7.9.9", "7.2.0/  当前正式发布目录\nAegisFlowAIKiT-v7.2.0"):
                with self.subTest(name=name), self.directory(name):
                    with self.assertRaisesRegex(ValueError, "directory_version"):
                        verify(self.root, self.final)
            with self.directory(), self.replace("CONTEXT.md", "project-version: 7.2.0",
                                                "project-version: 7.9.9"):
                with self.assertRaisesRegex(ValueError, "invalid_handoff"):
                    verify(self.root, self.final)

    def test_conflicting_release(self):
        from templates.lifecycle import sha
        other = self.root / "docs/verification/other.md"
        other.write_bytes((self.root / REPORT).read_bytes().replace(RELEASE.encode(), b"1"*40))
        with self.directory(), self.phase("released -->\n<!-- release-evidence: docs/verification/other.md"):
            with self.assertRaisesRegex(ValueError, "handoff_commit"):
                verify(self.root, self.final)
        duplicate = "<!-- release-commit: " + RELEASE + " -->"
        with self.replace(REPORT, duplicate, duplicate + "\n" + duplicate):
            changed = dict(PUBLISHED, evidence=sha((self.root / REPORT).read_bytes()))
            with self.assertRaisesRegex(ValueError, "publication_record"):
                verify_publication(self.root, dict(self.final, published=changed), RELEASE)

    def test_committed_payload_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve() / "kit"
            git(self.root, "clone", "--shared", "-q", str(self.root), str(repo))
            (repo / REPORT).write_bytes((ROOT / REPORT).read_bytes())
            git(repo, "update-index", "--chmod=+x", "VERSION")
            changed = git(repo, "commit-tree", git(repo, "write-tree"), "-p", RELEASE,
                          "-m", "test: KIT-720C file mode")
            with self.assertRaisesRegex(ValueError, "publication_files"):
                verify_publication(repo, self.final, changed)

    def test_release_pins(self):
        for key, value, reason in [
                ("commit", RELEASE[:7], "publication_ids"),
                ("commit", PUBLISHED["head"], "publication_parents"),
                ("head", RELEASE, "publication_parents"),
                ("tree", "0"*40, "publication_tree"),
                ("manifest", "0"*64, "publication_record"),
                ("evidence", "0"*64, "evidence_drift")]:
            pins = dict(self.final, published={**PUBLISHED, key: value})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                verify_publication(self.root, pins, RELEASE)
        with self.assertRaisesRegex(ValueError, "git_merge-base"):
            verify_publication(self.root, self.final, PUBLISHED["head"])

    def test_evidence_and_payload(self):
        with self.replace(REPORT, "275 项", "274 项"), self.assertRaisesRegex(ValueError, "evidence_drift"):
            verify_publication(self.root, self.final, RELEASE)
        with self.replace("VERSION", "7.2.0", "7.2.1"), self.assertRaisesRegex(ValueError, "发布范围"):
            verify_publication(self.root, self.final, RELEASE)

    def test_recomputed_manifest(self):
        from templates.lifecycle import sha
        with self.replace(REPORT, PUBLISHED["manifest"], "0"*64):
            changed = dict(PUBLISHED, evidence=sha((self.root / REPORT).read_bytes()), manifest="0"*64)
            with self.assertRaisesRegex(ValueError, "publication_manifest"):
                verify_publication(self.root, dict(self.final, published=changed), RELEASE)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped or not result.testsRun:
        raise SystemExit(1)
    print(f"Promotion tests passed={result.testsRun}")

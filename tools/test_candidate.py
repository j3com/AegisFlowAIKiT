"""Replay both sides of the v7.2.0 promotion in a disposable, offline checkout."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
import unittest

from check_candidate import ROOT, git, load, verify, verify_publication


# Freeze the transition independently of future edits to tools/candidate.json.
RELEASE = "2f74340e4b46d6cbbb80555be4cd3c822104ba07"
REPORT = "docs/verification/BASELINE-7.2.0.md"
PUBLISHED = dict(commit=RELEASE,
                 head="d811d954d181b775e7a8406434875ef2b22fba35",
                 tree="627f586af42c97f7f4b1b4648284dbd05e1e3ce1",
                 evidence="5588d5140e2453eed24d7ebb0b6e3ea1c170ff2337679aa484331c49838dac4e",
                 manifest="5f54134722817de6ca375490310aadf9446e27f30dc52999120164756b2c2b75")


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

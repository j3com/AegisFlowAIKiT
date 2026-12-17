"""Use a disposable local clone under the maintenance workspace for release tests."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import publish_dist as pub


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
        subprocess.run(["git", "-c", "core.hooksPath=NUL", "clone", "--local", "--no-hardlinks",
                        "--quiet", "-c", "core.autocrlf=false", str(pub.ROOT), str(self.root)], check=True)
        self.dist = self.root.parent / "dist"

    def test_preview_publish_verify_and_protect(self):
        version = (self.root / "VERSION").read_text().strip()
        target = pub.run(self.root, "dry-run")
        self.assertEqual(target, self.dist / ("AegisFlowAIKiT-v" + version))
        self.assertFalse(self.dist.exists())
        pub.run(self.root, "publish")
        pub.run(self.root, "verify")
        self.assertFalse((target / ".git").exists())
        self.assertFalse((target / "tools").exists())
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
            pub.git(self.root, "commit", "-qm", "test: fixture " + version, "--", "VERSION")
            target = pub.run(self.root, "publish")
            self.assertEqual(target, self.dist / ("AegisFlowAIKiT-v" + version))
            pub.run(self.root, "verify")
        self.assertEqual((self.dist / "AegisFlowAIKiT-v0.0.1" / "VERSION").read_bytes(), b"0.0.1")
        self.assertEqual(len(list(self.dist.iterdir())), 2)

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


if __name__ == "__main__":
    unittest.main(verbosity=2)

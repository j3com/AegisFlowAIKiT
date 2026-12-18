"""Only disposable test targets can opt into a development checkout."""
import os
from pathlib import Path
import tempfile
from unittest.mock import patch


def workspace(case):
    temp = tempfile.TemporaryDirectory(prefix="aegis-test-")
    case.addCleanup(temp.cleanup)
    root = Path(temp.name).resolve()
    env = patch.dict(os.environ, AI_KIT_TEST_ROOT=str(root), CODEX_HOME=str(root / "home"))
    env.start()
    case.addCleanup(env.stop)
    return root

"""Only disposable test targets can opt into a development checkout."""
import os
from pathlib import Path
import shlex
import tempfile
from unittest.mock import patch


def git_test_env():
    """Replace inherited repository, config and hook settings before any Git command."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_COUNT="0",
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file", GIT_NO_LAZY_FETCH="1")
    return env


def workspace(case):
    temp = tempfile.TemporaryDirectory(prefix="aegis-test-")
    case.addCleanup(temp.cleanup)
    root = Path(temp.name).resolve()
    env = patch.dict(os.environ, AI_KIT_TEST_ROOT=str(root), CODEX_HOME=str(root / "home"))
    env.start()
    # Test projects have their own Git history, independent of the outer CI checkout.
    for key in ("AI_KIT_RISK_EVENT", "GITHUB_ACTIONS", "GITHUB_EVENT_NAME",
                "GITHUB_EVENT_PATH", "GITHUB_ENV", "GITHUB_PATH"):
        os.environ.pop(key, None)
    case.addCleanup(env.stop)
    return root


def quick_start_commands(body):
    """Check every argument before running any example from the README."""
    prefix = ["python", "-B", "-X", "utf8"]
    target = ["--project-root", "~/AegisFlow-demo"]
    expected = [
        prefix + ["doctor_release.py", "doctor", "--mode", "kit", "--strict"],
        prefix + ["init_ai_kit.py", *target, "--stack", "general", "--governance", "standard",
                  "--skill-policy", "local", "--all", "--backup", "--dry-run"],
        prefix + ["manage_ai_kit.py", "--scope", "project", *target, "--registration"],
    ]
    parsed = [shlex.split(line) for line in body.splitlines() if line.startswith("python ")]
    if parsed != expected:
        raise ValueError("README quick start arguments changed")
    return parsed

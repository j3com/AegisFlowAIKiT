from pathlib import Path
import subprocess


def execute(command, cwd, timeout=60):
    try:
        return subprocess.run(command, cwd=cwd, capture_output=True, encoding="utf-8",
                              errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"命令超时 {command[0]}") from exc


def git(root, *args, allowed=(0,)):
    result = execute(["git", *args], root)
    if result.returncode not in allowed:
        raise RuntimeError(f"git {args[0]} 失败 {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout.strip()


def is_root(root):
    return (root / ".git").exists() and Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root


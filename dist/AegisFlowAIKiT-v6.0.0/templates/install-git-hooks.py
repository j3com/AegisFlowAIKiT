"""Run from the target project's root. Do not silently displace other hooks."""
import argparse
from pathlib import Path
import stat
import subprocess
import sys


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, encoding="utf-8", errors="replace")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    if not Path(".git").exists() or git("rev-parse", "--show-toplevel").returncode:
        sys.exit("请在 Git 项目根目录运行")
    current = git("config", "--get", "core.hooksPath")
    if current.returncode not in (0, 1):
        sys.exit(current.stderr)
    if args.uninstall:
        if git("config", "--local", "--get", "core.hooksPath").stdout.strip() == ".githooks" and not args.dry_run:
            subprocess.run(["git", "config", "--local", "--unset", "core.hooksPath"], check=True)
        return
    if current.stdout.strip() not in ("", ".githooks"):
        sys.exit("已有其他 core.hooksPath，保留原设置，请手动整合")
    if not current.stdout.strip():
        hooks = Path(git("rev-parse", "--git-path", "hooks").stdout.strip())
        if hooks.is_dir() and any(p.is_file() and not p.name.endswith(".sample") for p in hooks.iterdir()):
            sys.exit("已有原生 Git Hooks，请手动整合")
    for name in ("commit-msg", "pre-commit", "check.py"):
        path = Path(".githooks") / name
        if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
            sys.exit(f"缺少有效文件 {path}")
        if not args.dry_run:
            path.chmod(path.stat().st_mode | stat.S_IXUSR)
    if not args.dry_run:
        subprocess.run(["git", "config", "--local", "core.hooksPath", ".githooks"], check=True)
    sys.stdout.write("预览启用 .githooks\n" if args.dry_run else "已启用 .githooks\n")


if __name__ == "__main__":
    main()


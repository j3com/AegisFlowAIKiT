"""Prevent accidental writes from development checkouts. No network or checkout."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from common.git_ops import git, is_root

NAME = "AegisFlowAIKiT"
FILES = {
    ".gitignore", "LICENSE", "README.md", "README_AI_KIT.md", "REGISTRATION.md",
    "VERSION", "专项验证配置.md", "版本说明.md", "doctor_release.py", "init_ai_kit.py",
    "install_global_codex.py", "install_handover_skill.py", "install_ui_verify_skill.py",
    "manage_ai_kit.py", "sync_ai_rules.py",
}
FOLDERS = {"common", "templates", "tests"}
RECORD = "BASELINE.json"


def record(commit, version, files):
    return {"commit": commit, "version": version,
            "sha256": {name: hashlib.sha256(data).hexdigest() for name, (data, _) in files.items()}}


def isolated(args):
    # A test fixture can opt in only for targets inside its own temporary directory.
    value = os.getenv("AI_KIT_TEST_ROOT")
    if not value:
        return False
    root = Path(value).resolve()
    if (not root.is_dir() or root.parent != Path(tempfile.gettempdir()).resolve()
            or not re.fullmatch(r"aegis-test-[a-z0-9_]{8}", root.name)):
        return False
    targets = [args.project_root]
    if hasattr(args, "codex_home"):
        targets.append(args.codex_home)
    return all(path.is_relative_to(root) for path in targets)


def check_checkout(root, version):
    if not is_root(root) or git(root, "branch", "--show-current") != "main":
        raise ValueError("当前套件并非 main 分支")
    head = git(root, "rev-parse", "--verify", "HEAD")
    if head != git(root, "rev-parse", "--verify", "refs/remotes/origin/main"):
        raise ValueError("HEAD 与本地记录的 origin/main 不一致")
    if version != git(root, "show", head + ":VERSION"):
        raise ValueError("VERSION 与正式提交不一致")
    if git(root, "--no-optional-locks", "status", "--porcelain", "--untracked-files=all",
           "--", *sorted(FILES | FOLDERS)):
        raise ValueError("发布范围存在未提交的变更")


def check_distribution(root, version):
    data = json.loads((root / RECORD).read_bytes())
    if (not isinstance(data, dict) or data.get("version") != version
            or not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", str(data.get("commit", "")))
            or not isinstance(data.get("sha256"), dict)):
        raise ValueError("发布记录缺失或版本不一致")
    expected = data["sha256"]
    found = set()

    def visit(path):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("发布范围出现链接")
        if path.is_dir():
            for child in path.iterdir():
                if child.name != "__pycache__":
                    visit(child)
            return
        key = path.relative_to(root).as_posix()
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected.get(key):
            raise ValueError(f"发布文件校验失败，{key}")
        found.add(key)

    for name in sorted(FILES | FOLDERS):
        visit(root / name)
    if found != set(expected):
        raise ValueError("发布文件不完整")


def check_source(args, root, version):
    if (getattr(args, "command", None) == "doctor" or getattr(args, "registration", False)
            or getattr(args, "skills", False) or isolated(args)):
        return
    try:
        if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
            raise ValueError("VERSION 格式无效")
        if os.path.lexists(root / ".git") or (root / "tools/publish_dist.py").exists():
            check_checkout(root, version)
        else:
            check_distribution(root, version)
    except (ValueError, OSError, RuntimeError) as error:
        raise ValueError(f"套件基线检查失败，{error}。请核对已批准的 main 或使用已验证的 "
                         f"dist/{NAME}-vX.Y.Z 目录。未自动切换或写入。") from error

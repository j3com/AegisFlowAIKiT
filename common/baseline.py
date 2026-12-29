"""Prevent accidental writes from development checkouts. No network or checkout."""
import hashlib
import importlib.util
import json
import marshal
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

from common.git_ops import git, is_root

NAME = "AegisFlowAIKiT"
FILES = {
    ".gitignore", "LICENSE", "README.md", "README_AI_KIT.md", "REGISTRATION.md",
    "ROADMAP.md", "VERSION", "专项验证配置.md", "版本说明.md", "doctor_release.py", "init_ai_kit.py",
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


def check_path(path):
    if os.path.lexists(path):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"拒绝链接或重解析点，{path}")


def check_name(name):
    parts = name.split("/")
    if (any(p in ("", ".", "..", "__pycache__") or p.lower() == ".git" or p.endswith((" ", "."))
            or ":" in p or "\\" in p for p in parts) or name.lower().endswith((".zip", ".pyc"))):
        raise ValueError(f"发布范围含不支持的路径或类型，{name}")


def cache_payload_matches(actual, raw, source, optimize):
    try:
        code = compile(raw, str(source), "exec", dont_inherit=True, optimize=optimize)
    except (ValueError, SyntaxError) as error:
        raise ValueError(f"无法核对缓存源码，{source.name}") from error
    expected = marshal.dumps(code)
    if actual == expected:
        return True
    if len(actual) != len(expected):
        return False
    # String interning can change marshal tags. Retry from a clean interpreter,
    # requiring an exact match without interpreting any bytes from the cache.
    program = ("import marshal, sys; "
               "code = compile(sys.stdin.buffer.read(), sys.argv[1], 'exec', "
               "dont_inherit=True, optimize=int(sys.argv[2])); "
               "sys.stdout.buffer.write(marshal.dumps(code))")
    try:
        result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", program, str(source), str(optimize)],
                                input=raw, capture_output=True, timeout=30)
    except subprocess.TimeoutExpired as error:
        raise ValueError("复核缓存超时") from error
    return result.returncode == 0 and result.stdout == actual


def check_cache(folder, sources):
    # Recompile managed source in memory. Never import or unmarshal the cache.
    for entry in folder.iterdir():
        check_path(entry)
        match = re.fullmatch(r"(.+)\.([a-zA-Z0-9_-]+)(?:\.opt-([12]))?\.pyc", entry.name)
        if (not entry.is_file() or not match or match[2] != sys.implementation.cache_tag
                or match[1] + ".py" not in sources):
            raise ValueError(f"额外缓存文件或目录，{entry.name}")
        with entry.open("rb") as stream:
            header = stream.read(16)
        if (len(header) != 16 or header[:4] != importlib.util.MAGIC_NUMBER
                or int.from_bytes(header[4:8], "little") not in (0, 1, 3)):
            raise ValueError(f"缓存格式或解释器版本不符，{entry.name}")
        source = folder.parent / (match[1] + ".py")
        check_path(source)
        if not source.is_file():
            raise ValueError(f"缓存缺少对应源码，{entry.name}")
        raw = source.read_bytes()
        if header[4] & 1:
            signature = importlib.util.source_hash(raw)
        else:
            info = source.stat()
            signature = b"".join((n & 0xffffffff).to_bytes(4, "little")
                                 for n in (int(info.st_mtime), info.st_size))
        if header[8:16] != signature:
            raise ValueError(f"缓存与源码不符，{entry.name}")
        if not cache_payload_matches(entry.read_bytes()[16:], raw, source, int(match[3] or 0)):
            raise ValueError(f"缓存内容与重新编译结果不符，{entry.name}")


def verify_tree(root, expected):
    check_path(root)
    if not root.is_dir():
        raise ValueError(f"缺少发布目录，{root}")
    allowed_dirs = set()
    sources = {}
    seen = set()
    for key in expected:
        check_name(key)
        if key.casefold() in seen:
            raise ValueError(f"发布路径重复，{key}")
        seen.add(key.casefold())
        path = root / key
        allowed_dirs.update(path.relative_to(root).parents)
        if key.endswith(".py"):
            sources.setdefault(path.parent, set()).add(path.name)
    found = set()
    caches = []

    def visit(folder):
        for path in folder.iterdir():
            check_path(path)
            relative = path.relative_to(root)
            key = relative.as_posix()
            if path.is_dir():
                if path.name == "__pycache__" and folder in sources:
                    caches.append((path, sources[folder]))
                elif relative in allowed_dirs:
                    visit(path)
                else:
                    raise ValueError(f"出现额外目录，{key}")
            elif key not in expected or not path.is_file():
                raise ValueError(f"出现额外文件，{key}")
            elif hashlib.sha256(path.read_bytes()).hexdigest() != expected[key]:
                raise ValueError(f"文件摘要不一致，{key}")
            else:
                found.add(key)

    visit(root)
    if found != set(expected):
        raise ValueError(f"缺少发布文件，{sorted(set(expected) - found)[0]}")
    for path, managed in caches:
        check_cache(path, managed)


def check_distribution(root, version):
    check_path(root)
    path = root / RECORD
    check_path(path)
    if not path.is_file():
        raise ValueError("缺少发布记录")
    raw = path.read_bytes()
    data = json.loads(raw)
    if (not isinstance(data, dict) or data.get("version") != version
            or not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", str(data.get("commit", "")))
            or not isinstance(data.get("sha256"), dict)):
        raise ValueError("发布记录缺失或版本不一致")
    expected = data["sha256"]
    if ({key.partition("/")[0] for key in expected} != FILES | FOLDERS
            or not FILES <= expected.keys() or FOLDERS & expected.keys()):
        raise ValueError("发布清单范围错误")
    verify_tree(root, {**expected, RECORD: hashlib.sha256(raw).hexdigest()})


def check_source(args, root, version):
    if (getattr(args, "command", None) == "doctor" or getattr(args, "registration", False)
            or getattr(args, "skills", False) or getattr(args, "audit_docs", False) or isolated(args)):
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

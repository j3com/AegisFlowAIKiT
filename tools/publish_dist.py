"""Export a committed AegisFlowAIKiT source tree to a versioned sibling directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.baseline import FILES, FOLDERS, NAME, RECORD, record, check_checkout


def git(root, *args, data=b""):
    result = subprocess.run(["git", *args], cwd=root, input=data, capture_output=True, timeout=60)
    if result.returncode:
        raise ValueError(f"git {args[0]} 失败，{result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def snapshot(root):
    if Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != root:
        raise ValueError("请从完整的套件 Git 仓库运行")
    commit = git(root, "rev-parse", "--verify", "HEAD").decode().strip()
    if git(root, "status", "--porcelain", "--untracked-files=all", "--", *sorted(FILES | FOLDERS)):
        raise ValueError("发布范围含未提交的修改，请先核对")
    entries = {}
    seen = set()
    for row in git(root, "ls-tree", "-rz", commit, "--", *sorted(FILES | FOLDERS)).split(b"\0"):
        if not row:
            continue
        meta, raw = row.split(b"\t", 1)
        mode, kind, oid = meta.split()
        name = raw.decode("utf-8")
        parts = name.split("/")
        if (mode not in (b"100644", b"100755") or kind != b"blob"
                or any(p in ("", ".", "..") or p.lower() == ".git" or p.endswith((" ", "."))
                       or ":" in p or "\\" in p for p in parts)
                or name.casefold() in seen or name.lower().endswith(".zip")):
            raise ValueError(f"发布范围含不支持的路径或类型，{name}")
        seen.add(name.casefold())
        entries[name] = (oid, mode == b"100755")
    if {name.split("/")[0] for name in entries} != FILES | FOLDERS:
        raise ValueError("提交缺少套件文件或目录")
    payload = git(root, "cat-file", "--batch", data=b"".join(v[0] + b"\n" for v in entries.values()))
    files = {}
    offset = 0
    for name, (oid, executable) in entries.items():
        end = payload.index(b"\n", offset)
        actual, kind, size = payload[offset:end].split()
        offset = end + 1
        data = payload[offset:offset + int(size)]
        offset += len(data) + 1
        if actual != oid or kind != b"blob" or len(data) != int(size):
            raise ValueError(f"Git 对象不完整，{name}")
        files[name] = (data, executable)
    version = files["VERSION"][0].decode("ascii").strip()
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
        raise ValueError("VERSION 须为 X.Y.Z")
    manifest = json.dumps(record(commit, version, files), sort_keys=True, ensure_ascii=False, indent=2)
    files[RECORD] = ((manifest + "\n").encode(), False)
    return commit, version, files


def check_path(path):
    if os.path.lexists(path):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"拒绝链接或重解析点，{path}")


def verify(folder, files):
    check_path(folder)
    if not folder.is_dir():
        raise ValueError(f"缺少发布目录，{folder}")
    allowed_dirs = {part.as_posix() for key in files for part in Path(key).parents}
    found = set()
    for current, dirs, names in os.walk(folder, onerror=raise_error):
        for name in dirs + names:
            check_path(Path(current) / name)
        for name in dirs:
            key = (Path(current) / name).relative_to(folder).as_posix()
            if key not in allowed_dirs:
                raise ValueError(f"出现额外目录，{key}")
        for name in names:
            path = Path(current) / name
            key = path.relative_to(folder).as_posix()
            if key not in files or not path.is_file():
                raise ValueError(f"出现额外文件，{key}")
            if hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(files[key][0]).digest():
                raise ValueError(f"文件摘要不一致，{key}")
            found.add(key)
    if found != set(files):
        raise ValueError(f"缺少发布文件，{sorted(set(files) - found)[0]}")


def raise_error(error):
    raise error


def run(root, action):
    commit, version, files = snapshot(root)
    dist = root.parent / "dist"
    target = dist / f"{NAME}-v{version}"
    check_path(dist)
    check_path(target)
    if action == "verify":
        verify(target, files)
    elif action == "publish":
        check_checkout(root, version)
        if git(root, "rev-parse", "HEAD").decode().strip() != commit:
            raise ValueError("发布提交发生变化，请重新核对")
        if os.path.lexists(target):
            raise ValueError(f"已存在，拒绝覆盖 {target}")
        dist.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dist, prefix=".publish-") as tmp:
            stage = Path(tmp) / target.name
            for name, (data, executable) in files.items():
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                if executable:
                    path.chmod(0o755)
            verify(stage, files)
            if os.path.lexists(target):
                raise ValueError(f"已存在，拒绝覆盖 {target}")
            stage.rename(target)
    print(f"{action}  {commit}  {len(files)} files  {target}")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="按 Git 提交和 VERSION 发布套件目录，默认仅预览")
    group = parser.add_mutually_exclusive_group()
    for option in ("dry-run", "publish", "verify"):
        group.add_argument("--" + option, dest="action", action="store_const", const=option)
    try:
        run(ROOT, parser.parse_args().action or "dry-run")
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"失败，{error}")

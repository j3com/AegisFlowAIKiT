"""Export a committed AegisFlowAIKiT source tree to a versioned directory under the project."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.baseline import FILES, FOLDERS, NAME, RECORD, record, check_checkout, check_name, check_path, verify_tree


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
        check_name(name)
        if mode not in (b"100644", b"100755") or kind != b"blob" or name.casefold() in seen:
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
    from templates.lifecycle import roadmap
    route = roadmap(root, version, files=files)
    required = {f"REQ-{n}" for n in range(1, 55)}
    if tuple(map(int, version.split("."))) >= (7, 2, 1):
        required.update({"REQ-55", "REQ-56", "REQ-57"})
    if tuple(map(int, version.split("."))) >= (7, 3, 0):
        required.update(f"REQ-{n}" for n in range(58, 65))
    if tuple(map(int, version.split("."))) >= (7, 3, 1):
        required.update(f"REQ-{n}" for n in range(65, 69))
    if tuple(map(int, version.split("."))) >= (7, 3, 2):
        required.update(f"REQ-{n}" for n in range(69, 73))
    if tuple(map(int, version.split("."))) >= (7, 3, 3):
        required.update({"REQ-73", "REQ-74"})
    if tuple(map(int, version.split("."))) >= (7, 3, 4):
        required.update(f"REQ-{n}" for n in range(75, 79))
    if tuple(map(int, version.split("."))) >= (7, 3, 5):
        required.update({"REQ-79", "REQ-80"})
    if tuple(map(int, version.split("."))) >= (7, 3, 6):
        required.update({"REQ-81", "REQ-82"})
    if tuple(map(int, version.split("."))) >= (7, 4, 0):
        required.update(f"REQ-{n}" for n in range(83, 89))
    if tuple(map(int, version.split("."))) >= (7, 4, 1):
        required.update(f"REQ-{n}" for n in range(89, 93))
    if tuple(map(int, version.split("."))) >= (7, 4, 2):
        required.update(f"REQ-{n}" for n in range(93, 100))
    if tuple(map(int, version.split("."))) >= (7, 5, 0):
        required.update(f"REQ-{n}" for n in range(100, 152))
    if tuple(map(int, version.split("."))) >= (7, 6, 0):
        required.update(f"REQ-{n}" for n in range(152, 157))
    if tuple(map(int, version.split("."))) >= (7, 7, 0):
        required.update(f"REQ-{n}" for n in range(157, 239))
    if tuple(map(int, version.split("."))) >= (7, 7, 1):
        required.update(f"REQ-{n}" for n in range(239, 245))
    if tuple(map(int, version.split("."))) >= (7, 8, 0):
        required.update(f"REQ-{n}" for n in range(245, 262))
    if tuple(map(int, version.split("."))) >= (7, 8, 1):
        required.update(f"REQ-{n}" for n in range(262, 266))
    if tuple(map(int, version.split("."))) >= (8, 0, 0):
        required.update(f"REQ-{n}" for n in range(266, 281))
    if tuple(map(int, version.split("."))) >= (8, 1, 0):
        required.update(f"REQ-{n}" for n in range(281, 291))
    if not required <= {row["requirement"] for row in route.values()}:
        raise ValueError("缺少已登记的基线路线")
    from templates.lifecycle import lessons
    if git(root, "status", "--porcelain", "--", "IMPROVEMENTS.json"):
        raise ValueError("改进记录未提交")
    lessons(root, route, version)
    manifest = json.dumps(record(commit, version, files), sort_keys=True, ensure_ascii=False, indent=2)
    files[RECORD] = ((manifest + "\n").encode(), False)
    return commit, version, files


def verify(folder, files):
    verify_tree(folder, {key: hashlib.sha256(value[0]).hexdigest() for key, value in files.items()})


def run(root, action):
    commit, version, files = snapshot(root)
    dist = root / "dist"
    target = dist / f"{NAME}-v{version}"
    check_path(dist)
    check_path(target)
    # Maintenance commits can archive a release without changing the approved source.
    pins = json.loads((root / "tools/candidate.json").read_text("utf8"))
    pinned = pins.get("published") if pins["version"] == version else None
    if action == "verify":
        if pinned:
            original = git(root, "log", "-1", "--first-parent", "--format=%H", "--", "VERSION").decode().strip()
            if original != pinned["commit"] or git(root, "diff", "--name-only", original, commit,
                                                   "--", *sorted(FILES | FOLDERS)):
                raise ValueError("发布源与原正式提交不一致")
            del files[RECORD]
            manifest = json.dumps(record(original, version, files), sort_keys=True, ensure_ascii=False, indent=2)
            data = (manifest + "\n").encode()
            if hashlib.sha256(data).hexdigest() != pinned["manifest"]:
                raise ValueError("原正式清单摘要不匹配")
            files[RECORD] = (data, False)
            commit = original
        verify(target, files)
    elif action == "publish":
        check_checkout(root, version)
        if git(root, "rev-parse", "HEAD").decode().strip() != commit:
            raise ValueError("发布提交发生变化，请重新核对")
        if pinned or os.path.lexists(target):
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

"""Check versioned releases against first-parent source commits without executing archived code."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from publish_dist import FILES, FOLDERS, NAME, RECORD, ROOT, check_name, check_path, git, record, verify


def tree(root, commit, *paths):
    entries = {}
    for row in git(root, "ls-tree", "-rz", commit, "--", *paths).split(b"\0"):
        if not row:
            continue
        meta, name = row.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        if mode not in {"100644", "100755"} or kind != "blob":
            raise ValueError(f"非普通文件 {name}")
        entries[name] = (mode, oid)
    return entries


def compare(root, folder, version, commit, archived):
    """Match both the committed Git objects and the checkout, including the original manifest."""
    source = tree(root, commit, *sorted(FILES | FOLDERS))
    check_path(folder)
    entries = {}
    for name, (mode, oid) in source.items():
        check_name(name)
        if archived.get(name) != (mode, oid):
            raise ValueError(f"{version} 历史文件或模式改变 {name}")
    expected = set(source)
    if version != "5.3.0":
        expected.add(RECORD)
    if set(archived) != expected:
        raise ValueError(f"{version} 归档文件集合错误")
    # Verify the original blob ID before using any checkout bytes to reconstruct a manifest.
    for name, (mode, oid) in archived.items():
        check_name(name)
        path = folder
        for part in Path(name).parts:
            path /= part
            check_path(path)
        data = path.read_bytes()
        digest = hashlib.sha1 if len(oid) == 40 else hashlib.sha256
        if digest(b"blob %d\0" % len(data) + data).hexdigest() != oid:
            raise ValueError(f"{version} 检出内容改变 {name}")
        entries[name] = (data, mode == "100755")
    if version != "5.3.0":
        raw, executable = entries.pop(RECORD)
        original = record(commit, version, entries)
        canonical = json.dumps(original, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        if executable or raw != canonical.encode():
            raise ValueError(f"{version} 清单与发布提交不一致")
        entries[RECORD] = (raw, False)
    verify(folder, entries)


def audit(root):
    if git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("历史核对需要完整 Git 历史")
    dist = root / "dist"
    check_path(dist)
    tracked = tree(root, "HEAD", "dist")
    if git(root, "diff", "--cached", "--name-only", "--", "dist"):
        raise ValueError("存在尚未提交的归档修改，请在提交后核对")
    groups = {}
    for path, entry in tracked.items():
        check_name(path)
        _, folder, name = path.split("/", 2)
        groups.setdefault(folder, {})[name] = entry
    history = git(root, "log", "--first-parent", "--format=%H", "HEAD", "--", "VERSION").decode().split()
    if not history:
        raise ValueError("缺少版本历史")
    releases = {}
    for commit in reversed(history):
        version = git(root, "show", commit + ":VERSION").decode("ascii").strip()
        if version == "5.2.4":  # predates the archived tree
            continue
        if version in releases:
            raise ValueError(f"版本复用 {version}")
        releases[version] = commit
    current = (root / "VERSION").read_text("ascii").strip()
    pins = json.loads((root / "tools/candidate.json").read_text("utf8"))
    if not releases or current != next(reversed(releases)) or pins["version"] != current:
        raise ValueError("当前版本与登记不一致")
    # Only a new source release may precede its own archive commit.
    if "published" not in pins:
        if git(root, "log", "-1", "--format=%H", "HEAD", "--", f"dist/{NAME}-v{current}"):
            raise ValueError("已归档的版本不能退回候选")
        releases.pop(current)
    elif pins["published"]["commit"] != releases[current]:
        raise ValueError("正式记录与源码提交不一致")
    if set(groups) != {f"{NAME}-v{v}" for v in releases}:
        raise ValueError("归档版本集合与正式历史不匹配")
    for version, commit in releases.items():
        name = f"{NAME}-v{version}"
        compare(root, dist / name, version, commit, groups[name])
    return len(releases), len(tracked)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        versions, count = audit(ROOT)
        print(f"Verified distributions={versions} files={count}")
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"归档核验失败，{error}")

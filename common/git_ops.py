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


def project_issue(path, oid, blob_id):
    """Check project text without rendering it or invoking project code."""
    if not path.is_file():
        return "工作区缺少常规文件"
    if path.stat().st_size > 16_777_216:
        return "超过生命周期读取上限"
    data = path.read_bytes()
    try:
        if b"\0" in data or not data.decode("utf-8-sig").strip():
            return "需要非空 UTF-8 文本"
    except UnicodeDecodeError:
        return "需要非空 UTF-8 文本"
    if oid is None:
        return "提交缺少常规文件"
    if oid == blob_id(data):
        return None
    # Permit a whole-file LF/CRLF conversion, never a partial rewrite.
    lf = data.replace(b"\r\n", b"\n")
    if b"\r" not in lf and data in (lf, lf.replace(b"\n", b"\r\n")):
        if oid in (blob_id(lf), blob_id(lf.replace(b"\n", b"\r\n"))):
            return None
    return "提交内容未同步"


def check_shared(root, expected, *, project_files=()):
    """Compare rendered files and selected project materials with this checkout and one committed tree, without Git filters."""
    import hashlib
    import os
    from common.file_ops import safe

    env = dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)

    def local(*args):
        try:
            return subprocess.check_output(["git", "--no-optional-locks", "--literal-pathspecs", *args],
                                           cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise ValueError("共享核对需要本地 Git 根目录及完整提交") from exc

    if not (root/".git").exists() or Path(local("rev-parse", "--show-toplevel").decode().strip()).resolve() != root:
        raise ValueError("请在 Git 根目录核对共享规则")
    head = local("rev-parse", "--verify", "HEAD").decode("ascii").strip()
    prefixes = sorted({n.partition("/")[0] for n in expected} | set(project_files))
    tree = local("ls-tree", "-rz", "--full-tree", head, "--", *prefixes)
    blobs = {}
    for entry in tree.split(b"\0"):
        if entry:
            meta, name = entry.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if mode in (b"100644", b"100755") and kind == b"blob":
                blobs[name] = oid.decode("ascii")

    def blob_id(data):
        # Git hashes the object type and byte length along with the payload.
        algorithm = "sha256" if len(head) == 64 else "sha1"
        return hashlib.new(algorithm, b"blob %d\0" % len(data) + data).hexdigest()

    issues = []
    if project_files:
        # Compare staged entries to the pinned tree, even when the working file
        # has already been edited back to its original contents.
        changed = local("-c", "core.fsmonitor=false", "diff-index", "--cached", "--no-renames",
                        "--no-ext-diff", "--no-textconv", "--name-only", "-z", head, "--", *project_files)
        staged = set(changed.split(b"\0"))
        for name in project_files:
            issue = project_issue(safe(root, name), blobs.get(name.encode()), blob_id)
            if issue:
                issues.append(issue+" "+name)
            if name.encode() in staged:
                issues.append("暂存区与提交不同 "+name)
    for name, raw in sorted(expected.items()):
        path = safe(root, name)
        lf = raw.replace(b"\r\n", b"\n")
        oid = blobs.get(name.encode())
        if not path.is_file() or path.read_bytes().replace(b"\r\n", b"\n") != lf:
            issues.append("工作区缺失或与预期不同 "+name)
        elif oid is None:
            issues.append("提交缺少常规文件 "+name)
        elif oid not in (blob_id(raw), blob_id(lf), blob_id(lf.replace(b"\n", b"\r\n"))):
            issues.append("提交内容未同步 "+name)
    if local("rev-parse", "--verify", "HEAD").decode("ascii").strip() != head:
        raise ValueError("核对期间 HEAD 改变，请重试")
    return head, issues

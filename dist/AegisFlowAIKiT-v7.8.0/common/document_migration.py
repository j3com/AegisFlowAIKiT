"""Opt-in v1 book registration. Never import project code or rewrite authored files."""
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

from common.documents import CATALOG, DEPLOY, PRIVATE, TEMPLATES, managed, registered_policy, settings, tools
from common.environment import VERSION
from common.file_ops import Plan, STATE, decode, digest, encode, serialize, unique_keys
from common.registration import expected_files

# The installed document validator normally runs beside the installed deploy tools.
# Migration uses only the incoming kit's trusted templates.
sys.path.insert(0, str(TEMPLATES/"deploy"))
try:
    from templates.documents import catalog as docs
    import delivery  # Resolve the validator dependency before removing the trusted lookup path.
    from kit_core import child, require
finally:
    sys.path.pop(0)

DELIVERY = "deploy/delivery.py"
BUILD = "deploy/config/build.example.json"
STORE = ".ai-kit/doc-migrations"
LIMIT = 16 * 1024 * 1024


def permissions(path):
    info = path.stat()
    mode = stat.S_IMODE(info.st_mode)
    if os.name == "nt":
        import ctypes
        # Compare owner, group and DACL. Never silently trade a custom ACL for inherited access.
        size = ctypes.c_ulong()
        security = ctypes.WinDLL("advapi32").GetFileSecurityW
        security(str(path), 7, None, 0, ctypes.byref(size))
        require(0 < size.value <= 1024*1024, "MIG_PERMISSION")
        buf = ctypes.create_string_buffer(size.value)
        require(security(str(path), 7, buf, size.value, ctypes.byref(size)), "MIG_PERMISSION")
        return [mode & 0o666, digest(buf.raw)]
    require(not mode & 0o7000 and hasattr(os, "listxattr") and not os.listxattr(path), "MIG_PERMISSION")
    return [mode, info.st_uid, info.st_gid]


def capture(root, name, limit=docs.MAX_SOURCE):
    path = child(root, name)
    if not path.exists():
        return None
    raw = docs.source_bytes(path, limit)
    return dict(data=encode(raw), access=permissions(path))


def describe(entry):
    if entry is None:
        return None
    return dict(sha256=digest(decode(entry["data"])), access=entry["access"])


def inventory(root):
    """Bound traversal, including empty directories. Archive and output are opaque."""
    found, seen = set(), set()
    groups = dict(managed=0, originals=0, history=0, derived=0, unknown=0)
    pending = ["deliverables"]
    while pending:
        parent = pending.pop()
        require(parent.count("/") < 16, "MIG_DEPTH")
        for item in child(root, parent).iterdir():
            name = parent + "/" + item.name
            key = docs.key(name)
            require(key not in seen and len(seen) < 4000, "MIG_COUNT")
            seen.add(key)
            path = child(root, name)
            if name == "deliverables/"+docs.ARCHIVE:
                require(path.is_dir(), "MIG_HISTORY")
                groups["history"] = 1
            elif path.is_dir():
                require(not item.name.startswith(".") and not key.startswith("deliverables/08_"), "MIG_PATH")
                pending.append(name)
            else:
                require(path.is_file() and path.stat().st_nlink == 1, "MIG_PATH")
                found.add(name)
    generated = child(root, ".ai-output/documents")
    if generated.exists():
        require(generated.is_dir(), "MIG_OUTPUT")
        groups["derived"] = 1
    return groups, found


def originals(root):
    require(child(root, STATE).is_file() and child(root, CATALOG).is_file()
            and child(root, "deliverables").is_dir(), "MIG_REGISTRATION")
    groups, found = inventory(root)
    require(not any(child(root, p).exists() for p in PRIVATE), "MIG_RESERVED")
    settings_file = BUILD if not child(root, "deploy/config/build.json").exists() else "deploy/config/build.json"
    config = capture(root, settings_file)
    product = docs.token(json.loads(decode(config["data"]), object_pairs_hook=unique_keys)["product"])
    entry = capture(root, CATALOG)
    raw = decode(entry["data"])
    profile = json.loads(raw, object_pairs_hook=unique_keys)["docsProfile"]
    policy = settings(profile)
    cat, checksum = docs.catalog(profile, product)
    require(checksum == digest(raw), "MIG_STALE")
    rows = cat["documents"]
    names = {name for row in rows for name in [row["source"], *row["assets"]]}
    groups["unknown"] = len(found - names)
    if names != found:
        raise ValueError(f"MIG_SCOPE 未分类 {len(found - names)}，缺少 {len(names - found)}")
    require(all(row["applicability"] != "na" for row in rows), "MIG_NA")
    require(sum(child(root, name).stat().st_size for name in names) <= 64*1024*1024, "MIG_SIZE")
    data = {CATALOG: entry}
    outputs, headings, bodies, _ = docs.sources(rows)
    for name in sorted(names):
        data[name] = capture(root, name)
        require(outputs[docs.safe_name(name)] == decode(data[name]["data"]), "MIG_STALE")
    groups["originals"] = len(data)
    refs = {}
    for audience in docs.AUDIENCES:
        visible = [r for r in rows if docs.visible(r, audience)]
        pages = {docs.safe_name(r["source"]): headings[docs.safe_name(r["source"])] for r in visible}
        require(pages, "MIG_EMPTY")
        for row in visible:
            name = docs.safe_name(row["source"])
            refs[row["id"]] = []
            docs.render(name, bodies[name], pages, {docs.safe_name(v) for v in row["assets"]}, refs[row["id"]])
    return data, dict(groups=groups, policy=policy, product=product, edition=cat["edition"],
                      config={settings_file: describe(config)}, references=refs)


def targets(root, policy, before):
    """Rebuild the allowlist from the kit. No path supplied by a backup can become a target."""
    profile = policy["profile"]
    desired = tools(profile)
    require(set(before) == set(desired) | {STATE}, "MIG_TOOLS")
    state = json.loads(decode(before[STATE]["data"]), object_pairs_hook=unique_keys)
    require(state["version"] == VERSION and isinstance(state["config"].get("project"), dict)
            and "documents" not in state["config"], "MIG_VERSION")
    files = state["files"]
    require(not any(r["owner"] == "documents" for r in files.values()), "MIG_OWNER")
    require(not (set(map(docs.key, files)) & {docs.key(k) for k in desired if before[k] is None}),
            "MIG_CONFLICT")
    after = {}
    for name, value in sorted(desired.items()):
        raw = value.encode()
        entry = before[name]
        if name in {"deploy/"+p for p in DEPLOY}:
            current = decode(entry["data"])
            expected = (TEMPLATES/name).read_text("utf8").rstrip().encode()+b"\n"
            require(managed(name, current, files.get(name)) and current.replace(b"\r\n", b"\n") == expected,
                    "MIG_OWNER")
            if name != DELIVERY:
                continue
            files[name]["sha"] = digest(raw)
        else:
            require(entry is None and name not in files, "MIG_CONFLICT")
            files[name] = dict(owner="documents", sha=digest(raw), original=None)
            after[name] = raw
    after[DELIVERY] = desired[DELIVERY].encode()
    state["config"]["documents"] = policy
    after[STATE] = serialize(state)
    require(len(after[STATE]) <= LIMIT and len(copy_bytes(before)) <= 32*1024*1024, "MIG_SIZE")
    return after


def snapshot(root, names):
    return {name: capture(root, name, LIMIT if name == STATE else docs.MAX_SOURCE) for name in names}


def prepare(root, backup=None):
    data, report = originals(root)
    folder = child(root, "scripts/documents")
    require(not folder.exists() or (folder.is_dir() and all(p.name == "main.py" for p in folder.iterdir())),
            "MIG_CONFLICT")
    names = sorted(tools(report["policy"]["profile"])) + [STATE]
    actual = snapshot(root, names)
    if backup is None:
        require(actual[STATE] is not None, "MIG_REGISTRATION")
        plan = Plan(root, None)
        require(not registered_policy(plan), "MIG_ENABLED")
        for path in plan.files:
            require("\\" not in path and Path(path).as_posix() == path, "MIG_ALIAS")
        before = actual
    else:
        payload = docs.source_bytes(child(backup, "tools.json"), 32*1024*1024)
        before = json.loads(payload, object_pairs_hook=unique_keys)["aegisMigrationV1"]
    report["backup_sha256"] = dict(tools=digest(copy_bytes(before)), originals=digest(copy_bytes(data)))
    after = targets(root, report["policy"], before)
    state = json.loads(decode(before[STATE]["data"]), object_pairs_hook=unique_keys)
    report["gates"] = {}
    for path, template in expected_files(state["config"]).items():
        entry = capture(root, path)
        require(path in state["files"] and entry is not None, "MIG_GATE")
        raw = decode(entry["data"])
        require(state["files"][path]["sha"] == digest(raw) and raw == template, "MIG_GATE")
        report["gates"][path] = describe(entry)
    check_access(before, data)
    report["groups"]["managed"] = sum(bool(v) for k, v in before.items() if k != STATE)
    report.update(schemaVersion=1, version=VERSION, project=digest(str(root).encode()),
                  originals={n: describe(item) for n, item in data.items()},
                  tools={n: describe(item) for n, item in before.items()},
                  targets={n: digest(raw) for n, raw in after.items()}, restore=list(reversed(after)))
    pin = digest(docs.stable(report))
    return pin, report, data, before, after, actual


def copy_bytes(records):
    return docs.MIGRATION_PREFIX + serialize(records) + b"}\n"


def save_copy(path, raw, access):
    with open(path, "xb", opener=private_file) as stream:
        require(permissions(path) == access, "MIG_PERMISSION")
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def private_file(path, flags):
    return os.open(path, flags, 0o600)


def private_access(before):
    if os.name == "nt":
        return [0o666, before[STATE]["access"][1]]
    return [0o600, os.getuid(), os.getgid()]


def verify_copies(folder, before, data):
    for name, records in (("tools.json", before), ("originals.json", data)):
        expected = copy_bytes(records)
        path = child(folder, name)
        require(permissions(path) == private_access(before)
                and docs.source_bytes(path, len(expected)) == expected, "MIG_BACKUP")


def check_access(before, data):
    access = private_access(before)
    for item in (*data.values(), *before.values()):
        if item is not None:
            require(item["access"][1] == access[1], "MIG_PERMISSION")
    for name in (STATE, DELIVERY):
        require(before[name]["access"][0] & stat.S_IWUSR, "MIG_PERMISSION")


def backup_pair(folder, before, data):
    access = private_access(before)
    folder.parent.mkdir(mode=0o700, exist_ok=True)
    # A failed second copy leaves only an incomplete scratch directory, never an approved pin.
    stage = Path(tempfile.mkdtemp(dir=folder.parent))
    save_copy(stage/"tools.json", copy_bytes(before), access)
    save_copy(stage/"originals.json", copy_bytes(data), access)
    verify_copies(stage, before, data)
    require(not folder.exists(), "MIG_BACKUP_EXISTS")
    stage.rename(folder)


def identity(path):
    info = path.stat()
    require(info.st_ino and info.st_nlink == 1, "MIG_IDENTITY")
    return [info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", 0)]


def receipt(folder, name):
    return child(folder, Path(name).name+".receipt")


def owned(folder, path, name):
    record = docs.source_bytes(receipt(folder, name), 1024)
    require(record == serialize(identity(path)), "MIG_IDENTITY")


def change(root, name, expected, target, folder, restore):
    path = child(root, name)
    require(snapshot(root, [name])[name] == expected, "MIG_STALE")
    if restore:
        owned(folder, path, name)
    if target is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(decode(target["data"]))
            handle.flush()
            os.fsync(handle.fileno())
        temp.chmod(target["access"][0])
        require(permissions(temp) == target["access"], "MIG_PERMISSION")
        require(snapshot(root, [name])[name] == expected, "MIG_STALE")
        if not restore:
            with receipt(folder, name).open("xb") as stream:
                stream.write(serialize(identity(temp)))
                stream.flush()
                os.fsync(stream.fileno())
        else:
            owned(folder, path, name)
        if expected is not None:
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def transition(root, action, pin, dry):
    restore = action == "restore"
    folder = child(root, STORE+"/"+pin) if restore else None
    key, report, data, before, after, actual = prepare(root, folder)
    if action == "plan":
        return dict(status="PLAN", sha256=key, message="原地登记计划 "+key, **report)
    require(key == pin, "MIG_STALE")
    folder = child(root, STORE+"/"+key)
    if restore:
        verify_copies(folder, before, data)
    else:
        require(not folder.exists(), "MIG_BACKUP_EXISTS")
    installed = before.copy()
    for name, raw in after.items():
        access = before[name]["access"] if before[name] else private_access(before)
        installed[name] = dict(data=encode(raw), access=access)
    completed = child(folder, "restored")
    for name, item in actual.items():
        if item != before[name]:
            require(restore and not completed.exists() and item == installed[name], "MIG_CONFLICT")
            owned(folder, child(root, name), name)
    order = report["restore"] if restore else list(after)
    expected = before if restore else installed
    if dry:
        return dict(status="PLAN", sha256=key, message="预览通过，未写入")
    if not restore:
        backup_pair(folder, before, data)
    verify_copies(folder, before, data)
    refreshed = prepare(root, folder)
    require(refreshed[0] == key and refreshed[-1] == actual, "MIG_STALE")
    del refreshed
    for name in order:
        if actual[name] != expected[name]:
            change(root, name, actual[name], expected[name], folder, restore)
    require(snapshot(root, before) == expected and prepare(root, folder)[0] == key, "MIG_VERIFY")
    verify_copies(folder, before, data)
    if restore and not completed.exists():
        completed.touch(exist_ok=False)
    return dict(status="PASS", sha256=key, message="已恢复并复验" if restore else "已原地登记并复验")


def execute(root, action, pin, dry):
    require(action in ("plan", "apply", "restore") and (
        pin is None if action == "plan" else re.fullmatch("[0-9a-f]{64}", pin or "")), "MIG_PIN")
    previous = docs.ROOT
    docs.ROOT = root
    try:
        if action == "plan" or dry:
            return transition(root, action, pin, dry)
        lock = child(root, ".ai-kit/doc-migration.lock")
        if os.name == "nt":
            handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_TEMPORARY | os.O_WRONLY)
            try:
                return transition(root, action, pin, dry)
            finally:
                os.close(handle)
        import fcntl
        handle = os.open(lock.parent, os.O_RDONLY)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return transition(root, action, pin, dry)
        finally:
            os.close(handle)
    finally:
        docs.ROOT = previous


def command(args):
    require(args.scope == "project" and not args.force and not args.backup
            and args.docs_audience == "restricted", "迁移仅允许项目范围和全受众核验，禁用强制与普通快照")
    try:
        return [execute(args.project_root, args.docs_migration, args.plan_sha256, args.dry_run)]
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, OverflowError) as exc:
        code = str(exc).split(" ", 1)[0] if isinstance(exc, ValueError) else ""
        if re.fullmatch(r"MIG_SCOPE 未分类 [0-9]+，缺少 [0-9]+", str(exc)):
            raise
        if not re.fullmatch(r"(?:DOC|MIG)_[A-Z_]{1,32}", code):
            code = "MIG_CHECK"
        raise ValueError(code+" 已停止，保留原件及备份，核对授权、登记和计划后再恢复") from None

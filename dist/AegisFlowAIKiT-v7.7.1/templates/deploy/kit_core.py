"""Shared release format. Python 3.10+ standard library only."""
import hashlib
import json
import ntpath
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / ".ai-output"
CONFIG = HERE / "config"
BUNDLED = HERE.name == "03_一键部署工具" and (ROOT / "01_安装程序").is_dir()
VERSION = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def moment():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def _reserved_for_windows(part):
    # Deliverables must remain portable even when built on a POSIX host.
    check = getattr(ntpath, "isreserved", None)
    if check is not None:
        return check(part)
    legacy = getattr(PureWindowsPath(part), "is_reserved", None)
    if legacy is None:
        raise ValueError("无法核验 Windows 保留名")
    return legacy()


def token(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}", value)
            and not value.endswith(".") and not _reserved_for_windows(value), "无效标识")
    return value


def checked_path(path):
    path = Path(os.path.abspath(path))
    for part in (path, *path.parents):
        if part.is_symlink() or (part.exists() and
                getattr(part.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"禁止使用链接或重解析点 {part}")
    return path


def child(root, rel):
    require(isinstance(rel, str) and rel and "\\" not in rel and ":" not in rel
            and not PurePosixPath(rel).is_absolute(), f"非法相对路径 {rel}")
    for part in rel.split("/"):
        require(part not in ("", ".", "..") and not part.endswith((".", " "))
                and part.lower() != ".git" and not _reserved_for_windows(part)
                and not re.search(r'[\x00-\x1f<>|"*?]', part), f"不安全的路径 {rel}")
    return checked_path(root / rel)


def files(root):
    root = checked_path(root)
    require(root.is_dir(), f"缺少目录 {root}")
    for path in sorted(root.iterdir()):
        checked_path(path)
        if path.is_dir():
            yield from files(path)
        else:
            require(path.is_file(), f"不支持的文件 {path}")
            yield path


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "回执 JSON 含重复字段")
        result[key] = value
    return result


def read_json(path, *, receipt=False):
    value = json.loads(checked_path(path).read_text(encoding="utf-8-sig"),
                       object_pairs_hook=unique_fields if receipt else None)
    require(isinstance(value, dict), f"需要 JSON 对象 {path.name}")
    return value


def write(path, text, *, replace=True):
    checked_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        temp.write_text(text, encoding="utf-8", newline="\n")
        if replace:
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)  # On Windows rename fails if the destination exists.
        else:
            os.link(temp, path)  # POSIX rename would replace an existing file.
    finally:
        temp.unlink(missing_ok=True)


def save(path, data, *, replace=True):
    write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n", replace=replace)


def config(name, explicit=None):
    if explicit:
        return read_json(Path(explicit))
    path = CONFIG / (name + ".json")
    return read_json(path if path.is_file() else CONFIG / (name + ".example.json"))


def execute(command, cwd=ROOT, timeout=120, stdin=None):
    require(isinstance(command, list) and command and all(isinstance(s, str) for s in command),
            "命令须为非空字符串数组")
    exe = command[0]
    if exe == "{python}":
        exe = sys.executable
    elif "/" in exe or "\\" in exe:
        if os.name == "nt" and exe in ("./gradlew", "./mvnw"):
            exe += ".bat" if exe == "./gradlew" else ".cmd"
        exe = str(cwd / exe)
    else:
        exe = shutil.which(exe)
    require(exe and Path(exe).is_file(), f"缺少工具 {command[0]}")
    return subprocess.run([exe, *command[1:]], cwd=cwd, capture_output=True, timeout=timeout,
                          input=stdin, encoding="utf-8", errors="replace", shell=False)


def run_command(command, **kw):
    result = execute(command, **kw)
    require(result.returncode == 0, f"{command[0]} 执行失败，退出码 {result.returncode}")
    return result.stdout.strip()


def payload_info(folder):
    result = {}
    seen = set()
    for path in files(folder):
        name = path.relative_to(folder).as_posix()
        child(folder, name)
        require(name.casefold() not in seen, f"发现重名文件 {name}")
        seen.add(name.casefold())
        result[name] = {"sha256": sha(path), "size": path.stat().st_size,
                        "executable": bool(path.stat().st_mode & stat.S_IXUSR)}
    require(result and any(info["size"] for info in result.values()), "没有有效产物")
    return result


def verify_release(directory):
    data = read_json(directory/"manifest.json")
    require(data["status"] == "PASS", "构建状态无效")
    require(data["format"] == 1 and re.fullmatch(VERSION, data["version"]), "版本或清单格式错误")
    token(data["product"])
    actual = payload_info(directory/"payload")
    require(actual.keys() == data["files"].keys(), "清单与文件列表不一致")
    for name, info in actual.items():
        expected = data["files"][name]
        require(info["sha256"] == expected["sha256"] and info["size"] == expected["size"],
                f"产物校验失败 {name}")
    return data


def release_dir(value):
    if value:
        return checked_path(Path(value))
    if BUNDLED:
        return ROOT/"01_安装程序"
    raise ValueError("请用 --release 指定已构建的版本目录")


def sums(folder):
    return "".join(f"{sha(p)}  {p.relative_to(folder).as_posix()}\n"
                   for p in files(folder) if p != folder/"SHA256SUMS.txt")


def main(action):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        result = action()
        code = 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        result = {"status": "FAIL", "reason": str(error) if not isinstance(error, subprocess.TimeoutExpired)
                  else "工具执行超时，请核对现场状态"}
        code = 1
    sys.stdout.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return code

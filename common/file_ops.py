"""Plan first, keep original bytes, snapshot before applying, restore only known outputs."""
import base64
import hashlib
import json
import os
import re
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from common.environment import VERSION

STATE = ".ai-kit/manifest.json"


def safe(root, rel):
    path = Path(rel)
    if not path.parts or path.anchor or ".." in path.parts or ":" in str(path):
        raise ValueError(f"无效路径 {rel}")
    target = root
    for part in path.parts:
        if part.casefold() == ".git" or part.endswith((" ", ".")):
            raise ValueError(f"受保护路径 {rel}")
        target /= part
        if target.is_symlink() or (target.exists() and
                getattr(target.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"拒绝通过链接写入 {target}")
    if not target.resolve().is_relative_to(root):
        raise ValueError(f"超出根目录 {target}")
    return target


def read(path):
    return path.read_bytes() if path.exists() else None


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def encode(data):
    return base64.b64encode(data).decode("ascii") if data is not None else None


def decode(data):
    return base64.b64decode(data, validate=True) if data is not None else None


def serialize(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def atomic(path, data, mode=None):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if mode is None and path.exists():
        mode = stat.S_IMODE(path.stat().st_mode)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
        except OSError:
            handle.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if mode is not None:
            temp.chmod(mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def unique_keys(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("登记或快照含重复字段")
    return value


def project_document(rel):
    parts = rel.casefold().replace("\\", "/").split("/")
    if any(p in ("", ".", "..") or p.endswith((" ", ".")) or ":" in p or
           re.search(r"~[0-9]+(?:[.]|$)", p) for p in parts):
        raise ValueError("登记或快照含不明确路径")
    return parts[0] == "deliverables" or "/".join(parts) in {
        "docs/engineering/delivery-docs.json", "docs/engineering/document-impact.json",
        "docs/engineering/doc-changes.json"}


class Plan:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.rows, self.pending, self.before = [], {}, {}
        self.initial = self.get(STATE)
        self.state = json.loads(self.initial, object_pairs_hook=unique_keys) if self.initial else {"files": {}, "config": {}}
        if not isinstance(self.state, dict) or not isinstance(self.state.get("files"), dict):
            raise ValueError("登记清单损坏")
        if not isinstance(self.state.get("config"), dict) or any(
            not isinstance(item, dict) or not {"sha", "owner", "original"} <= item.keys()
            for item in self.state["files"].values()
        ):
            raise ValueError("无效文件清单")
        names = self.state["files"]
        if any(project_document(name) for name in names):
            raise ValueError("登记包含项目自有资料，停止接管，请核对原件")
        if len({name.replace("\\", "/").casefold() for name in names}) != len(names):
            raise ValueError("登记含路径别名")
        self.files = names
        self.config = self.state["config"]

    def check_write_version(self):
        """Refuse implicit downgrades before changing files or taking a write snapshot."""
        if self.initial is None:
            return

        def parts(value):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:[.][0-9]+){1,2}", value):
                raise ValueError(f"{self.root} 清单版本或工具版本无效，请核对来源及快照")
            numbers = tuple(map(int, value.split(".")))
            return numbers if len(numbers) == 3 else (*numbers, 0)

        previous = self.state.get("version")
        if parts(previous) > parts(VERSION):
            raise ValueError(f"{self.root} 清单版本 {previous} 高于工具版本 {VERSION}，"
                             "请使用匹配或更高版本的工具。回退请核对原快照")

    def log(self, status, message):
        self.rows.append({"status": status, "message": f"{self.root} | {message}"})

    def get(self, rel):
        if rel not in self.before:
            self.before[rel] = read(safe(self.root, rel))
        return self.pending.get(rel, self.before[rel])

    def put(self, rel, text, owner, merge=False, legacy=False):
        old = self.get(rel)
        data = (text.rstrip() + "\n").encode("utf-8")
        item = self.files.get(rel)
        if old == data or (old and old.replace(b"\r\n", b"\n") == data and not rel.startswith(".githooks/")):
            return
        conflict = old is not None and (not item or digest(old) != item["sha"])
        if item and item.get("shared") and not merge:
            conflict = True
        if conflict and not (merge or legacy or self.args.force):
            self.log("WARN", f"保留已有或已修改文件 {rel}")
            return
        original = item["original"] if item else encode(old)
        if conflict and merge and item:
            original = encode(old)
        if conflict and self.args.force and not merge:
            original = encode(old)
        self.files[rel] = {"owner": owner, "sha": digest(data), "original": original}
        if merge and (conflict or (item and item.get("shared"))):
            self.files[rel]["shared"] = True
        self.pending[rel] = data

    def block(self, rel, start, end, content, owner):
        old = (self.get(rel) or b"").decode("utf-8")
        if old.count(start) != old.count(end) or old.count(start) > 1:
            raise ValueError(f"{rel} 标记不完整或重复")
        if start in old:
            left, right = old.index(start), old.index(end)
            if right < left:
                raise ValueError(f"{rel} 标记顺序异常")
            existing = old[left:right+len(end)]
            if existing.replace("\r\n", "\n") == content.strip():
                return
            original = self.before.get(rel)
            registered = (json.loads(self.initial)["files"].get(rel) if self.initial else None)
            if (not self.args.force and
                    (not registered or digest(original) != registered["sha"])):
                self.log("WARN", f"保留手改区块 {rel} {start}，请核对并手动合并")
                return
            text = old[:left] + content.strip() + old[right+len(end):]
        else:
            text = (old.rstrip() + "\n\n" if old else "") + content.strip()
        self.put(rel, text, owner, merge=True)

    def ignore(self, entry):
        old = (self.get(".gitignore") or b"").decode("utf-8")
        if entry not in old.splitlines():
            self.put(".gitignore", (old.rstrip() + "\n" if old else "") + entry, "shared", merge=True)

    def remove(self, owners=None, keep=()):
        for rel, item in list(self.files.items()):
            if (owners is not None and item["owner"] not in owners) or rel in keep:
                continue
            current = self.get(rel)
            if current is not None and digest(current) != item["sha"]:
                self.log("WARN", f"保留已编辑文件 {rel}")
                if owners is None and item["owner"] == "documents":
                    # An edited entry is now project-owned, even after reinitialization.
                    del self.files[rel]
                continue
            original = decode(item["original"])
            if current != original and current is not None:
                self.pending[rel] = original
            del self.files[rel]

    def restore(self, key):
        if not re.fullmatch(r"\d{8}T\d{12}Z", key):
            raise ValueError("快照 ID 格式错误")
        snapshot = json.loads(safe(self.root, f".ai-kit/backups/{key}.json").read_bytes(),
                              object_pairs_hook=unique_keys)
        if not isinstance(snapshot, dict) or any(not isinstance(item, dict) for item in snapshot.values()):
            raise ValueError("快照格式无效")
        for rel, entry in snapshot.items():
            owned = project_document(rel)
            if owned and (rel != Path(rel).as_posix() or
                          not (rel == "docs/engineering/delivery-docs.json" or
                               re.fullmatch(r"deliverables/0[1-7]_[^/]+/README[.]md", rel))):
                raise ValueError("快照含未授权项目文档路径")
            current = self.get(rel)
            target = decode(entry["data"])
            if current == target:
                continue
            if digest(current) != entry["after"] and owned:
                raise ValueError(f"项目文档已变化，保留手改，需单独复核 {rel}")
            if digest(current) != entry["after"] and not self.args.force:
                raise ValueError(f"快照之后文件已改变 {rel}，请核实后再用 --force 恢复")
            self.pending[rel] = target
        return self.apply(restore=True)

    def _log_changes(self, restore, previous):
        # A file can be assembled by several components. Report only its final change.
        for rel, data in self.pending.items():
            if restore:
                action = "恢复"
            elif self.before[rel] is None and data is not None and rel != STATE:
                action = "新增"
            elif rel != STATE and rel not in self.files:
                action = "恢复原件" if data is not None else "移除"
            else:
                action = "更新" if self.before[rel] is not None else "新增"
            message = f"{action} {rel}"
            if rel == STATE and not restore:
                version = previous if isinstance(previous, str) and re.fullmatch(r"\d+(?:\.\d+){1,2}", previous) else "未登记"
                change = f"{version} -> {VERSION}" if version != VERSION else VERSION
                message += f"（版本 {change}）"
            self.log("PLAN", message)

    def apply(self, restore=False, *, update_manifest=True):
        # Restore replays original bytes. A standalone backup has no manifest write.
        previous = self.state.get("version")
        if update_manifest and not restore:
            self.check_write_version()
            self.state["version"] = VERSION
            data = serialize(self.state)
            if data != self.initial and (self.initial or self.files or self.config):
                self.pending[STATE] = data
        self.pending = {k: v for k, v in self.pending.items() if self.before[k] != v}
        self._log_changes(restore, previous)
        if not self.pending and not self.args.backup:
            self.log("PASS", "无待写入变更")
            return self.rows
        names = set(self.pending)
        if self.args.backup:
            names.update(self.files)
            names.add(STATE)
            self.log("INFO", f"完整快照 {len(names)} 项，包含登记清单")
        if self.args.dry_run:
            self.log("PASS", "预览完成，未写入")
            return self.rows
        snapshot = {}
        for rel in sorted(names):
            current = read(safe(self.root, rel))
            if current != self.before.get(rel, current):
                raise ValueError(f"计划后文件变化，已取消 {rel}")
            snapshot[rel] = {"data": encode(current), "after": digest(self.pending.get(rel, current))}
        key = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        private = safe(self.root, ".ai-kit/.gitignore")
        if not private.exists():
            atomic(private, b"*\n")
        atomic(safe(self.root, f".ai-kit/backups/{key}.json"), serialize(snapshot))
        done = []
        try:
            for rel, data in self.pending.items():
                atomic(safe(self.root, rel), data, 0o755 if rel.startswith(".githooks/") else None)
                done.append(rel)
        except (OSError, ValueError):
            for rel in reversed(done):
                atomic(safe(self.root, rel), decode(snapshot[rel]["data"]))
            raise
        self.log("PASS", f"已应用 {len(done)} 项，快照 {key}")
        return self.rows

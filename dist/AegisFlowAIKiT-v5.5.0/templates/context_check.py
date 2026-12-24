"""Read-only checks for the project's Markdown task index and current handoff."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import stat
import sys
from urllib.parse import unquote

TASK = re.compile(r"(?<![\w-])([A-Z][A-Z0-9_]*-[A-Za-z0-9_.-]*\d[A-Za-z0-9_.-]*)(?![\w-])", re.ASCII)
LINK = re.compile(r"\[[^\]\n]*\]\(([^)]+)\)")
CLOSED = {"done", "closed", "completed", "已完成", "已归档", "已关闭", "已取消", "取消", "完成"}
BLOCKED = {"blocked", "阻塞", "已阻塞", "暂挂", "待解除"}


def local_path(root, source, value):
    name = unquote(value.split("#", 1)[0].split("?", 1)[0]).replace("\\", "/")
    if not name or name.startswith("/") or ":" in name or "\x00" in name:
        raise ValueError("unsafe path")
    path = source.parent
    for part in name.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if path == root:
                raise ValueError("outside project")
            path = path.parent
            continue
        if part.casefold() in (".git", ".ai-kit", ".env", ".ssh", ".aws") or part.endswith((" ", ".")):
            raise ValueError("private path")
        path /= part
        if path.is_symlink() or (path.exists() and
                getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("linked path")
    return path


def markdown(path):
    # Ignore code examples, including example handoff cards.
    lines = []
    fence = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        marker = line.lstrip()[:3]
        if fence is not None and marker == fence:
            fence = None
        elif marker in ("~~~", "```") and fence is None:
            fence = marker
        elif fence is None:
            lines.append(line)
    return "\n".join(lines)


def inspect(root):
    issues = []
    documents = {}
    tasks = {}
    read_details = {}

    def issue(code, source, task=None):
        row = dict(code=code, file=source.relative_to(root).as_posix())
        if task:
            row["task"] = task
        issues.append(row)

    def links(path, line, key=None):
        for target in LINK.findall(line):
            target = target.strip()
            if target.lower().startswith(("#", "https://", "http://", "mailto:")):
                continue
            try:
                ref = local_path(root, path, target)
            except ValueError:
                issue("unsafe_link", path, key)
                continue
            if not ref.exists():
                issue("missing_link", path, key)
            elif (key and ref.suffix.lower() == ".md" and ref.is_file()
                  and ref.is_relative_to(root/"docs/tasks")):
                read_details.setdefault(key, []).append(ref)

    index = root/"TASK_INDEX.md"
    current = root/"TASK_CONTEXT.md"
    status_column = 2  # Installed project index. The kit itself uses a compact table.
    for filename in ("AGENTS.md", "CONTEXT.md", "TASK_INDEX.md", "TASK_CONTEXT.md"):
        path = local_path(root, root/"entry", filename)
        if not path.is_file():
            issue("missing_document", path)
            continue
        text = markdown(path)
        documents[path] = text
        if not text.strip():
            issue("empty_document", path)
        for line in text.splitlines():
            key = None
            if path == index and line.strip().startswith("|"):
                cells = [x.strip() for x in line.strip().strip("|").split("|")]
                match = TASK.search(cells[0])
                if not match:
                    for col, label in enumerate(cells[1:], start=1):
                        if label.casefold() in ("状态", "status"):
                            status_column = col
                            break
                else:
                    key = match[1]
                    if key in tasks:
                        issue("duplicate_task", path, key)
                    state = cells[status_column].casefold() if status_column < len(cells) else ""
                    if not state:
                        issue("missing_status", path, key)
                    tasks[key] = (state, line)
            links(path, line, key)

    for key, (state, line) in tasks.items():
        details = {p: markdown(p) for p in sorted(set(read_details.get(key, [])))}
        if state in BLOCKED and not re.search(r"(?:解除条件|恢复条件|resume_when)\s*[:：]\s*\S",
                                              "\n".join([line, *details.values()]), re.I):
            issue("no_resume", index, key)
        for ref, detail in details.items():
            for item in detail.splitlines():
                links(ref, item)
            status = re.search(r"(?mi)^\s*(?:状态|status)\s*[:：]\s*([^\n]+)", detail)
            if status:
                actual = status[1].strip().casefold()
                if (state in CLOSED) != (actual in CLOSED) or (state in BLOCKED) != (actual in BLOCKED):
                    issue("status_mismatch", ref, key)
    focus = re.findall(r"(?m)^\s*[-*] \[ \][ \t]+(.+)$", documents.get(current, ""))
    if len(focus) != 1:
        issue("focus_count", current)
    for line in focus:
        match = TASK.search(line)
        if not match:
            if tasks:
                issue("missing_focus_id", current)
        elif match[1] not in tasks:
            issue("unknown_focus", current, match[1])
        elif tasks[match[1]][0] in CLOSED:
            issue("closed_focus", current, match[1])

    for path in (root/"CONTEXT.md", current):
        for key, value in re.findall(r"<!--\s*(project-version|authorization-until)\s*:\s*([^\n]*?)\s*-->",
                                     documents.get(path, "")):
            if key == "project-version":
                version = local_path(root, path, "VERSION")
                if not value or not version.is_file() or version.read_text(encoding="utf-8-sig").strip() != value:
                    issue("version_mismatch", path)
            else:
                try:
                    end = date.fromisoformat(value)
                    if end.isoformat() != value or end < date.today():
                        issue("expired_authorization", path)
                except ValueError:
                    issue("invalid_authorization_date", path)
    return dict(status="FAIL" if issues else "PASS", tasks=len(tasks), focus=len(focus), issues=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect(args.project_root.resolve(strict=True))
    except (OSError, ValueError, RuntimeError):
        result = dict(status="FAIL", issues=[{"code":"unreadable_or_unsafe_document"}])
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result["status"], "issues", len(result["issues"]))
        for row in result["issues"]:
            print(row["code"], row.get("file", ""), row.get("task", ""))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())

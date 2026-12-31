"""Read-only checks for the project's Markdown task index and current handoff."""
import argparse
import hashlib
import os
from datetime import date
import json
from pathlib import Path
import re
import stat
import sys
from urllib.parse import unquote

TASK = re.compile(r"(?<![\w-])([A-Z][A-Z0-9_]*-[A-Za-z0-9_.-]*\d[A-Za-z0-9_.-]*)(?![\w-])", re.ASCII)
LINK = re.compile(r"\[[^\]\n]*\]\(([^)]+)\)")
READING_SCOPE = 1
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
        if part.casefold() in (".git", ".svn", ".ai-kit", ".env", ".ssh", ".aws") or part.endswith((" ", ".")):
            raise ValueError("private path")
        path /= part
        if path.is_symlink() or (path.exists() and
                getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("linked path")
    return path


def markdown(path):
    return outside_fences(path.read_text(encoding="utf-8-sig"))


def index_cells(line):
    """Split a leading-pipe Markdown row without shifting status on escaped pipes."""
    cells = []
    start = 1
    escaped = False
    line = line.strip()
    for pos, char in enumerate(line[1:], 1):
        if char == "|" and not escaped:
            cells.append(line[start:pos].strip())
            start = pos + 1
        escaped = char == "\\" and not escaped
    if start < len(line):
        cells.append(line[start:].strip())
    return cells or [""]


def outside_fences(text):
    # Ignore code examples, including example handoff cards.
    lines = []
    fence = None
    for line in text.splitlines():
        stripped = line.lstrip()
        if fence is not None:
            marker = stripped.rstrip()
            if len(marker) >= len(fence) and not marker.strip(fence[0]):
                fence = None
            continue
        opening = re.match(r"`{3,}|~{3,}", stripped)
        if opening:
            fence = opening[0]
        else:
            lines.append(line)
    return "\n".join(lines)


PHASES = ("source", "candidate", "released")
MARKER = re.compile(r"<!--\s*(handoff-phase|project-version|release-evidence|release-commit)\b")


def declarations(text, path, permitted, issue):
    fields = {}
    for line in text.splitlines():
        if not MARKER.search(line):
            continue
        match = re.fullmatch(r"\s*<!--\s*([\w-]+)\s*:\s*([^<>]*?)\s*-->\s*", line)
        if not match:
            issue("invalid_marker", path)
            continue
        key, value = match.groups()
        if key not in permitted:
            issue("misplaced_marker", path)
        elif key in fields:
            issue("duplicate_marker", path)
        else:
            fields[key] = value.strip()
    return fields


def _reserved_on_host(part):
    # Evidence is local to this host. POSIX permits names such as CON.md.
    if os.name != "nt":
        return False
    check = getattr(os.path, "isreserved", None)
    if check is not None:
        return check(part)
    legacy = getattr(Path(part), "is_reserved", None)
    if legacy is None:
        raise ValueError("reserved name check unavailable")
    return legacy()


def evidence_file(root, source, name):
    # No URL decoding, query fragments, hidden directories or alternate data streams.
    if not re.fullmatch(r"docs/verification/(?:[\w-]+/)*[\w-][\w.-]*\.md", name):
        raise ValueError("unsafe evidence")
    if name.rsplit("/", 1)[-1].casefold() == "template.md" or any(
            _reserved_on_host(part) for part in name.split("/")):
        raise ValueError("unsafe evidence")
    return local_path(root, source, name)


def verify_handoff(root, documents, issue, strict, expected_phase, expected_version,
                    expected_commit, expected_digest):
    context = root/"CONTEXT.md"
    current = root/"TASK_CONTEXT.md"
    fields = declarations(documents.get(context, ""), context,
                          {"project-version", "handoff-phase", "release-evidence"}, issue)
    declarations(documents.get(current, ""), current, {"project-version"}, issue)
    phase = fields.get("handoff-phase")
    version = fields.get("project-version")
    if phase is None:
        if strict:
            issue("missing_phase", context)
    elif phase not in PHASES:
        issue("invalid_phase", context)
    if ((expected_phase is not None and phase != expected_phase)
            or ((expected_commit is not None or expected_digest is not None) and phase != "released")):
        issue("phase_mismatch", context)
    if (phase in ("candidate", "released") or expected_version is not None) and not version:
        issue("missing_version", context)
    if expected_version is not None and (not expected_version or version != expected_version):
        issue("version_mismatch", context)

    name = fields.get("release-evidence")
    if phase != "released":
        if name is not None:
            issue("unexpected_evidence", context)
        return phase if phase in PHASES else None
    if not name:
        issue("missing_evidence", context)
        return phase
    try:
        path = evidence_file(root, context, name)
    except ValueError:
        issue("unsafe_evidence", context)
        return phase
    if not path.is_file():
        issue("missing_evidence", context)
        return phase
    raw = path.read_bytes()
    if expected_digest is not None and hashlib.sha256(raw).hexdigest() != expected_digest:
        issue("evidence_mismatch", context)
    text = outside_fences(raw.decode("utf-8-sig"))
    report = declarations(text, path, {"project-version", "release-commit"}, issue)
    if not version or report.get("project-version") != version:
        issue("version_mismatch", path)
    commit = report.get("release-commit", "")
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit) or not commit.strip("0"):
        issue("invalid_commit", path)
    elif expected_commit is not None and commit != expected_commit:
        issue("commit_mismatch", path)
    if not any(line.strip() and not line.lstrip().startswith(("#", "<!--")) for line in text.splitlines()):
        issue("empty_evidence", path)
    return phase


def inspect(root, *, strict=False, expect_phase=None, expect_version=None,
            expect_commit=None, expect_evidence_sha256=None, planned=None, reading=False):
    # The installer passes its in-memory writes when previewing an upgrade.
    planned = {} if planned is None else planned

    def exists(path):
        name = path.relative_to(root).as_posix()
        return planned[name] is not None if name in planned else path.exists()

    def document(path):
        name = path.relative_to(root).as_posix()
        if name in planned:
            return outside_fences(planned[name].decode("utf-8-sig"))
        return markdown(path)

    strict = strict or reading or any(value is not None for value in
                                      (expect_phase, expect_version, expect_commit, expect_evidence_sha256))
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
            if not exists(ref):
                issue("missing_link", path, key)
            elif key and ref.suffix.lower() == ".md" and ref.is_relative_to(root/"docs/tasks"):
                if ref.relative_to(root).as_posix() in planned:
                    read_details.setdefault(key, []).append(ref)
                elif not ref.is_file():
                    issue("missing_link", path, key)
                elif reading and ref.stat().st_size > 16_777_216:
                    issue("missing_or_large_file", path, key)
                else:
                    read_details.setdefault(key, []).append(ref)

    index = root/"TASK_INDEX.md"
    current = root/"TASK_CONTEXT.md"
    status_column = 2  # Installed project index. The kit itself uses a compact table.
    for filename in ("AGENTS.md", "CONTEXT.md", "TASK_INDEX.md", "TASK_CONTEXT.md"):
        path = local_path(root, root/"entry", filename)
        if not exists(path) or (filename not in planned and not path.is_file()):
            issue("missing_document", path)
            continue
        text = document(path)
        documents[path] = text
        if not text.strip():
            issue("empty_document", path)
        for line in text.splitlines():
            key = None
            if path == index and line.strip().startswith("|"):
                cells = index_cells(line)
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
        details = {p: document(p) for p in sorted(set(read_details.get(key, [])))}
        if state in BLOCKED and not re.search(r"(?:解除条件|恢复条件|(?<!\w)resume_when)[ \t]*[:：][ \t]*[^\s|]",
                                              "\n".join([line, *details.values()]), re.I):
            issue("no_resume", index, key)
        for ref, detail in details.items():
            for item in detail.splitlines():
                links(ref, item)
            for value in re.findall(r"(?mi)^[ \t]*(?:状态|status)[ \t]*[:：](.*)$", detail):
                actual = value.strip().casefold()
                if not actual:
                    issue("missing_status", ref, key)
                elif (state in CLOSED) != (actual in CLOSED) or (state in BLOCKED) != (actual in BLOCKED):
                    issue("status_mismatch", ref, key)
    focus = re.findall(r"(?m)^\s*[-*] \[ \][ \t]+(.+)$", documents.get(current, ""))
    if len(focus) != 1:
        issue("focus_count", current)
    completed = set()
    for entry in re.findall(r"(?m)^[ \t]*[-*] \[[xX]\][ \t]+(.+)$", documents.get(current, "")):
        # Only the leading ID identifies a completed task. Prose may cite other tasks.
        done = TASK.match(entry.lstrip("[`* "))
        if done:
            completed.add(done[1])
    active = None
    for line in focus:
        match = TASK.match(line.lstrip("[`* ")) if strict else TASK.search(line)
        if not match:
            if strict or tasks:
                issue("missing_focus_id", current)
        elif match[1] not in tasks:
            issue("unknown_focus", current, match[1])
        elif tasks[match[1]][0] in CLOSED:
            issue("closed_focus", current, match[1])
        else:
            active = match[1]

        if match and match[1] in completed:
            issue("completed_focus", current, match[1])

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
    phase = verify_handoff(root, documents, issue, strict, expect_phase, expect_version,
                            expect_commit, expect_evidence_sha256)
    result = dict(status="FAIL" if issues else "PASS", tasks=len(tasks), focus=len(focus),
                  phase=phase, strict=strict, issues=issues)
    if reading:
        # Only the active index row contributes reading obligations. Do not follow nested links.
        result["task_ids"] = sorted(tasks)
        result["blocked"] = active is not None and tasks[active][0] in BLOCKED
        result["cards"] = sorted({p.resolve().relative_to(root.resolve()).as_posix()
                                  for p in read_details.get(active, [])})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="Require a declared phase and indexed task")
    parser.add_argument("--expect-phase", choices=PHASES, help="Require the expected phase (implies strict)")
    parser.add_argument("--expect-version", help="Compare project version with an independent value")
    parser.add_argument("--expect-commit", help="Require released evidence for this full commit ID")
    parser.add_argument("--expect-evidence-sha256", help="Pin the original report bytes (SHA-256)")
    args = parser.parse_args()
    try:
        result = inspect(args.project_root.resolve(strict=True), strict=args.strict,
                         expect_phase=args.expect_phase, expect_version=args.expect_version,
                         expect_commit=args.expect_commit, expect_evidence_sha256=args.expect_evidence_sha256)
    except (OSError, ValueError, RuntimeError):
        result = dict(status="FAIL", issues=[{"code":"unreadable_or_unsafe_document"}])
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result["status"], "issues", len(result["issues"]), "phase", result.get("phase") or "undeclared")
        for row in result["issues"]:
            print(row["code"], row.get("file", ""), row.get("task", ""))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())

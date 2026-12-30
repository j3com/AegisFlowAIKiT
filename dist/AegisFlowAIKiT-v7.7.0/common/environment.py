"""Shared CLI and encoding policy, Python 3.10+."""
import argparse
import json
import os
from pathlib import Path
import sys

KIT = Path(__file__).resolve().parents[1]
try:
    VERSION = (KIT / "VERSION").read_text(encoding="utf-8").strip()
except (OSError, UnicodeError):
    VERSION = ""


def options(description, scope=None):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--codex-home", type=Path, default=os.getenv("CODEX_HOME") or Path.home()/".codex")
    if scope:
        parser.add_argument("--scope", choices=["project", "global", "both"], default=scope)
    parser.add_argument("--dry-run", action="store_true", help="只预览，不写文件")
    parser.add_argument("--backup", action="store_true", help="对全部登记文件建立快照")
    parser.add_argument("--force", action="store_true", help="备份后覆盖同名冲突文件")
    parser.add_argument("--json", action="store_true")
    return parser


def run(parser, action):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = parser.parse_args()
    try:
        for key in ("project_root", "codex_home"):
            if hasattr(args, key):
                setattr(args, key, getattr(args, key).expanduser().resolve())
        if not VERSION:
            raise ValueError("VERSION 缺失或无法读取，请使用已验证的 dist/AegisFlowAIKiT-vX.Y.Z")
        from common.baseline import check_source
        check_source(args, KIT, VERSION)
        rows = action(args)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        rows = [{"status": "FAIL", "message": str(exc)}]
    if args.json:
        sys.stdout.write(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    else:
        for row in rows:
            sys.stdout.write(f"[{row['status']}] {row['message']}\n")
    failed = {"FAIL", "WARN"} if getattr(args, "strict", False) else {"FAIL"}
    return int(any(row["status"] in failed for row in rows))


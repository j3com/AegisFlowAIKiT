"""Compile, verify or archive an explicit product document set."""
import sys
sys.dont_write_bytecode = True
import argparse
import os
from pathlib import Path

import json
import stat

DEPLOY = Path(__file__).absolute().parents[2]/"deploy"
CORE = ("kit_core.py", "delivery.py", "verify_package.py", "quality_gate.py", "risk.py", "document_set.py")


def available(path):
    try:
        for part in (path, *path.parents):
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return False
        info = path.stat()
        return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size > 0
    except OSError:
        return False


def preflight(action):
    # Check before importing deploy code so a missing kit_core can still be diagnosed.
    required = CORE + (("document_audit.py",) if action in ("audit", "tools") else ())
    missing = [name for name in required if not available(DEPLOY/name)]
    if missing or action == "tools":
        if action == "tools":
            parser = argparse.ArgumentParser(description="只读清点文档入口依赖", allow_abbrev=False)
            parser.add_argument("action", choices=["tools"])
            parser.add_argument("--json", action="store_true")
            parser.add_argument("--dry-run", action="store_true")
            parser.parse_args()
        result = dict(status="FAIL" if missing else "PASS", required=required, missing=missing,
                      optional={"browser": "NOT_REQUESTED"}, executed=False, field_acceptance="NOT_ASSERTED")
        if missing:
            result.update(code="DOC_TOOL_REQUIRED", reason="必需工具不可用，请从受信套件核对登记")
        print(json.dumps(result))
        raise SystemExit(3 if missing else 0)


def launch(home, args):
    if not args.launch:
        return "NOT_REQUESTED"
    if args.dry_run:
        return "SKIPPED_PREVIEW"
    if os.getenv("CI"):
        return "SKIPPED_CI"
    if not (os.name == "nt" or sys.platform == "darwin" or os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
        return "SKIPPED_HEADLESS"
    try:
        import webbrowser
    except ImportError:
        return "SKIPPED_UNAVAILABLE"
    try:
        return "OPENED" if webbrowser.open(home.as_uri(), new=2) else "SKIPPED_UNAVAILABLE"
    except (OSError, webbrowser.Error):
        return "SKIPPED_UNAVAILABLE"


if __name__ == "__main__":
    preflight(sys.argv[1] if len(sys.argv) > 1 else None)

sys.path.insert(0, str(DEPLOY))
from kit_core import main, release_dir, require


def review(action, delivery, docs):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=[action])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("-NoPause", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--audience", required=True, choices=docs.AUDIENCES)
    if action == "audit":
        parser.add_argument("--changes")
    else:
        parser.add_argument("--release", required=True)
        parser.add_argument("--type", required=True, choices=delivery.FORMAL)
        parser.add_argument("--launch", action="store_true")
    for option in ("--audience", "--type", "--release", "--changes"):
        if sum(arg.split("=", 1)[0] == option for arg in sys.argv[1:]) > 1:
            parser.error("重复输入 " + option)
    args = parser.parse_args()
    if action == "audit":
        try:
            from document_audit import audit
            return audit(delivery.DOCS_PROFILE, args.audience, args.changes)
        except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
            # Do not echo raw map fields, excluded IDs, absolute paths or JSON error values.
            code = str(exc).split(" ", 1)[0] if isinstance(exc, ValueError) else ""
            if code not in {"DOC_PATH", "DOC_REGISTRATION", "DOC_MAP", "DOC_RULE", "DOC_CHANGES",
                            "DOC_CHAPTER", "DOC_DRAFT", "DOC_LINK", "DOC_CONTENT", "DOC_ASSET",
                            "DOC_SECRET", "DOC_INPUT", "DOC_EMPTY", "DOC_IMAGE", "DOC_SCHEMA"}:
                code = "DOC_AUDIT"
            raise ValueError(code + " 请核对登记、受众、分册与变更映射") from None
    try:
        _, folder = docs.prepare(delivery.DOCS_PROFILE, release_dir(args.release),
                                 args.audience, args.type)
        home = docs.child(folder, "README.html")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
        raise ValueError("DOC_HOME 请核实授权与原件，先用相同参数 build、check") from None
    status = launch(home, args)
    return dict(status="PLAN" if args.dry_run else "PASS", home=str(home),
                opened=status == "OPENED", launch_status=status, field_acceptance="NOT_ASSERTED")


def run():
    try:
        import delivery
        import document_set as docs
    except ImportError as exc:
        raise ValueError("缺少交付工具，请执行增强登记检查") from exc
    require(delivery.DOCS_PROFILE in ("light", "standard", "strict"), "请先核对文档工具登记")
    if sys.argv[1:2] in (["audit"], ["open"]):
        return review(sys.argv[1], delivery, docs)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=["build", "check", "archive"])
    parser.add_argument("--release", required=True)
    parser.add_argument("--type", required=True, choices=delivery.FORMAL)
    parser.add_argument("--audience", required=True, choices=docs.AUDIENCES)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("-NoPause", action="store_true")
    args, extra = parser.parse_known_args()
    if args.action == "archive":
        require(not any(a.startswith("--verify") for a in extra), "请从独立核验入口执行")
        return delivery.package(["--release", args.release, "--type", args.type, "--audience", args.audience,
                                 *(["--dry-run"] if args.dry_run else []), *extra])
    require(not extra, "不支持额外参数")
    projection, folder = docs.prepare(delivery.DOCS_PROFILE, release_dir(args.release), args.audience,
                                      args.type, build=args.action == "build", dry=args.dry_run)
    return dict(status="PLAN" if args.dry_run else "PASS", folder=str(folder), files=len(projection["files"]),
                build_sha256=docs.sha_bytes(docs.stable(projection)), field_acceptance="NOT_ASSERTED")


if __name__ == "__main__":
    result = {}

    def execute():
        result.update(run())
        return result

    raise SystemExit(main(execute) or int(result.get("status") == "REVIEW"))

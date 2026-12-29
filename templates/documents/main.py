"""Compile, verify or archive an explicit product document set."""
import sys
sys.dont_write_bytecode = True
import argparse
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"deploy"))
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
    opened = False
    if args.launch and not args.dry_run and not os.getenv("CI") and (
            os.name == "nt" or sys.platform == "darwin" or os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
        import webbrowser
        opened = webbrowser.open(home.as_uri(), new=2)
    return dict(status="PLAN" if args.dry_run else "PASS", home=str(home),
                opened=opened, field_acceptance="NOT_ASSERTED")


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

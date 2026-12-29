"""Compile, verify or archive an explicit product document set."""
import sys
sys.dont_write_bytecode = True
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"deploy"))
from kit_core import main, release_dir, require


def run():
    try:
        import delivery
        import document_set as docs
    except ImportError as exc:
        raise ValueError("缺少交付工具，请执行增强登记检查") from exc
    require(delivery.DOCS_PROFILE in ("light", "standard", "strict"), "请先核对文档工具登记")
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
    raise SystemExit(main(run))

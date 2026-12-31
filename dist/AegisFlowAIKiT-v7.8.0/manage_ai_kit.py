from common.environment import VERSION, options, run
from common.governance import installed
from common.kit import component, distribute, project, scoped_plans, warn_global_default, warn_handoff
from common.git_ops import git


def main(args):
    if args.docs_profile and (not args.upgrade or args.scope != "project"):
        raise ValueError("--docs-profile 仅支持项目升级")
    if args.require_updates and not args.registration:
        raise ValueError("--require-updates 只能用于 --registration")
    if args.require_docs and not args.registration:
        raise ValueError("--require-docs 只能用于 --registration")
    if args.require_signoff and not args.registration:
        raise ValueError("--require-signoff 只能用于 --registration")
    if args.require_evolution and not args.registration:
        raise ValueError("--require-evolution 只能用于 --registration")
    if args.docs_migration:
        from common.document_migration import command
        return command(args)
    if args.docs_audience is not None or args.plan_sha256 is not None:
        raise ValueError("迁移参数仅限 --docs-migration")
    if args.audit_docs:
        if args.scope != "project" or args.force or args.backup:
            raise ValueError("--audit-docs 仅支持项目只读盘点")
        from common.documents import inventory
        return inventory(scoped_plans(args, writing=False)[0][1])
    if args.registration:
        from common.registration import registration
        return registration(args)
    rows = []
    for scope, plan in scoped_plans(args, writing=args.upgrade or args.uninstall):
        root = plan.root
        if args.skills:
            catalog = installed(root/(".agents/skills" if scope == "project" else "skills"))
            for name, paths in catalog.items():
                plan.log("WARN" if len(paths) > 1 else "INFO", name + " " + ", ".join(map(str, paths)))
            if not catalog:
                plan.log("INFO", "未发现可识别技能")
            rows.extend(plan.rows)
            continue
        if args.restore:
            rows.extend(plan.restore(args.restore))
            continue
        if not plan.initial:
            raise ValueError(f"{root} 无登记记录。v4.1 请先按原配置运行 v{VERSION} 安装器")
        if args.upgrade:
            if scope == "global":
                warn_global_default(plan)
            if args.docs_profile and "project" not in plan.config:
                raise ValueError("文档能力需要完整项目登记")
            assets = project(plan, **plan.config["project"]) if "project" in plan.config else None
            for name in sorted(plan.config.get("components", [])):
                component(plan, scope, name)
            if plan.config.get("targets"):
                distribute(plan, plan.config["targets"])
            if scope == "project" and assets is not None:
                warn_handoff(plan, assets)
        elif args.uninstall:
            if ".githooks/pre-commit" in plan.files and (root / ".git").exists():
                result = git(root, "config", "--local", "--get", "core.hooksPath", allowed=(0, 1))
                if result == ".githooks":
                    raise ValueError("请先在项目根目录运行 python scripts/install-git-hooks.py --uninstall")
            plan.remove()
            plan.config.clear()
        rows.extend(plan.apply(update_manifest=args.upgrade or args.uninstall))
    return rows


if __name__ == "__main__":
    parser = options("按清单维护已安装的 AI Kit", "project")
    parser.add_argument("--docs-profile", choices=("light", "standard", "strict"))
    parser.add_argument("--require-updates", action="store_true", help="核对项目级稳定版助手")
    parser.add_argument("--require-docs", action="store_true", help="核对产品文档和交付工具登记")
    parser.add_argument("--require-signoff", action="store_true", help="登记检查同时核对签收脚本")
    parser.add_argument("--require-evolution", action="store_true", help="登记检查同时核对项目改进及技术来源脚本")
    parser.add_argument("--docs-audience", choices=["restricted"], help="确认已获全受众资料核验授权")
    parser.add_argument("--plan-sha256", help="独立保留的迁移计划摘要")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--docs-migration", choices=["plan", "apply", "restore"], help="项目分册原地登记与恢复")
    group.add_argument("--registration", action="store_true", help="只读核对项目登记与关键门禁模板")
    group.add_argument("--audit-docs", action="store_true", help="只读盘点文档工具、同名冲突和项目自有目录")
    group.add_argument("--skills", action="store_true")
    group.add_argument("--upgrade", action="store_true")
    group.add_argument("--uninstall", action="store_true")
    group.add_argument("--restore", metavar="ID")
    import sys
    if any(v.startswith("--") and "--docs-migration".startswith(v.split("=", 1)[0]) for v in sys.argv):
        parser.allow_abbrev = False
    args = parser.parse_args()
    if args.docs_migration:
        for option in ("--project-root", "--docs-migration", "--docs-audience", "--scope", "--plan-sha256"):
            count = sum(arg.split("=", 1)[0] == option for arg in sys.argv[1:])
            if count > 1 or (option == "--project-root" and not count):
                parser.error("迁移需指定唯一项目根及明确参数")
        from common.baseline import check_path
        source = args.project_root.expanduser().absolute()
        try:
            for part in (source, *source.parents):
                check_path(part)
        except (ValueError, OSError):
            parser.error("迁移根目录不允许链接")
    if not any((args.docs_migration, args.registration, args.audit_docs, args.skills, args.upgrade, args.uninstall, args.restore, args.backup)):
        parser.error("请选择 --registration、--audit-docs、--skills、--backup、--restore ID、--upgrade 或 --uninstall")
    raise SystemExit(run(parser, main))

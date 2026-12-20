from common.environment import options, run
from common.file_ops import Plan
from common.kit import DEFAULTS, TARGETS, distribute


def main(args):
    if args.clean and args.skill_mode is not None:
        raise ValueError("--clean 不能与 --skill-mode 同用")
    plan = Plan(args.project_root, args)
    selected = args.targets or (["all"] if args.clean else ["default"])
    targets = set()
    for item in selected:
        targets.update(TARGETS if item == "all" else DEFAULTS if item == "default" else [item])
    if args.check_shared:
        if args.clean or args.force or args.backup or args.skill_mode == "default":
            raise ValueError("--check-shared 仅核对按需输出，不能清理、强制写入或备份")
        from common.git_ops import check_shared
        expected = distribute(plan, sorted(targets), skill_mode="on-demand", check_shared=True)
        head, issues = check_shared(plan.root, expected)
        for issue in issues:
            plan.log("FAIL", issue)
        failed = issues or any(row["status"] == "WARN" for row in plan.rows)
        plan.log("FAIL" if failed else "PASS", f"按需共享核对 {head}，共 {len(expected)} 个路径")
        return plan.rows
    if not args.clean:
        plan.ignore(".ai-kit/")
    elif not plan.initial:
        plan.log("WARN", "没有登记清单，不执行清理")
        return plan.rows
    distribute(plan, sorted(targets), args.clean, skill_mode=args.skill_mode)
    return plan.apply()


if __name__ == "__main__":
    parser = options("分发项目规则，保留用户文件")
    parser.add_argument("--targets", nargs="+", choices=(*TARGETS, "default", "all"))
    parser.add_argument("--skill-mode", choices=("default", "on-demand"),
                        help="按目标保存技能展开方式。省略时沿用原选择，新目标使用 default")
    parser.add_argument("--check-shared", action="store_true",
                        help="只读核对按需入口和技能文件是否与本地 Git HEAD 一致")
    parser.add_argument("--clean", action="store_true")
    raise SystemExit(run(parser, main))


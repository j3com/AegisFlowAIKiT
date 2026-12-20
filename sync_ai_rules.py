from common.environment import options, run
from common.file_ops import Plan
from common.kit import DEFAULTS, TARGETS, distribute


PROJECT_MATERIALS = (
    "AGENTS.md", "CONTEXT.md", "TASK_INDEX.md", "TASK_CONTEXT.md",
    "ARCHITECTURE.md", "ROADMAP.md", "LIFECYCLE.md",
    "scripts/context_check.py", "scripts/lifecycle.py", "scripts/portfolio.py",
)


def main(args):
    if args.check_project:
        if args.check_shared or args.targets or args.skill_mode or args.clean or args.force or args.backup:
            raise ValueError("--check-project 独立检查完整项目资料，不能组合共享、同步或写入选项")
        # A fresh checkout has no private registration. Do not construct a Plan.
        from common.git_ops import check_shared
        head, issues = check_shared(args.project_root, {}, project_files=PROJECT_MATERIALS)
        rows = [{"status": "FAIL", "message": issue} for issue in issues]
        message = f"完整项目资料核对 {head}，共 {len(PROJECT_MATERIALS)} 个路径"
        if issues:
            message += "。请核对上述项目相对路径、忽略规则和本地提交，保留手改，勿共享私有清单"
        rows.append({"status": "FAIL" if issues else "PASS", "message": message})
        return rows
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
    parser.add_argument("--check-project", action="store_true",
                        help="只读核对完整项目的治理资料与本地 Git HEAD，不执行项目脚本")
    parser.add_argument("--check-shared", action="store_true",
                        help="只读核对按需入口和技能文件是否与本地 Git HEAD 一致")
    parser.add_argument("--clean", action="store_true")
    raise SystemExit(run(parser, main))


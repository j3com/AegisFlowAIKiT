from common.environment import options, run
from common.file_ops import Plan
from common.kit import DEFAULTS, TARGETS, distribute


def main(args):
    plan = Plan(args.project_root, args)
    selected = args.targets or (["all"] if args.clean else ["default"])
    targets = set()
    for item in selected:
        targets.update(TARGETS if item == "all" else DEFAULTS if item == "default" else [item])
    if not args.clean:
        plan.ignore(".ai-kit/")
    elif not plan.initial:
        plan.log("WARN", "没有登记清单，不执行清理")
        return plan.rows
    distribute(plan, sorted(targets), args.clean)
    return plan.apply()


if __name__ == "__main__":
    parser = options("分发项目规则，保留用户文件")
    parser.add_argument("--targets", nargs="+", choices=(*TARGETS, "default", "all"))
    parser.add_argument("--clean", action="store_true")
    raise SystemExit(run(parser, main))


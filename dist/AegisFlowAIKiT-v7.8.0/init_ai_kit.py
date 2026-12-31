from common.environment import VERSION, options, run
from common.file_ops import Plan
from common.governance import MODES, UI
from common.kit import project, component
from common.profiles import ROLES
from templates.ui import STACKS, THEMES


def select(label, values, default):
    keys = list(values)
    value = input(f"{label} {', '.join(keys)} [{default}] ").strip()
    if not value:
        return default
    if value.isdigit() and 1 <= int(value) <= len(keys):
        return keys[int(value)-1]
    if value not in keys:
        raise ValueError(f"不支持 {value}")
    return value


def main(args):
    plan = Plan(args.project_root, args)
    previous = plan.config.get("project", {})
    stack = args.stack or previous.get("stack") or ("general" if args.json else select("技术栈", STACKS, "web"))
    theme = args.theme or previous.get("theme")
    if not theme and stack in ("web", "android") and not args.json:
        theme = select("主题", THEMES, "zinc")
    project(plan, stack, theme or "zinc", args.profile or previous.get("profile"),
            args.package or previous.get("package", "com.example.app"),
            args.governance or previous.get("governance", "standard"),
            args.ui_profile or previous.get("ui_profile", "auto"),
            args.skill_policy or previous.get("skill_policy", "reuse"),
            args.role or previous.get("roles", []), args.web_ui or previous.get("web_ui", "auto"))
    for name in sorted(set(plan.config.get("components", [])) | ({"handover", "ui-verify"} if args.all else set())):
        component(plan, "project", name)
    return plan.apply()


if __name__ == "__main__":
    parser = options(f"AI Kit {VERSION} 项目初始化")
    parser.add_argument("--stack", choices=STACKS)
    parser.add_argument("--docs-profile", choices=MODES, help="显式启用产品文档，不迁移已有资料")
    parser.add_argument("--governance", choices=MODES)
    parser.add_argument("--ui-profile", choices=UI)
    parser.add_argument("--skill-policy", choices=["reuse", "local"])
    parser.add_argument("--role", action="append", choices=ROLES, help="设备角色，可重复指定")
    parser.add_argument("--web-ui", choices=["auto", "react", "vue"])
    parser.add_argument("--profile", choices=STACKS)
    parser.add_argument("--theme", choices=THEMES)
    parser.add_argument("--package", "--package-name")
    parser.add_argument("--all", action="store_true", help="同时安装交接与验收技能")
    raise SystemExit(run(parser, main))

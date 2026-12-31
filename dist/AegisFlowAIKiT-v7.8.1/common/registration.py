"""Read-only comparison of project records, disk content and current gate templates."""
import json
from pathlib import Path
import re

from common.file_ops import Plan, STATE, digest, safe
from common.governance import MODES
from common.shipping import governance_declaration
from common.kit import EVOLUTION_HELPERS, gate_assets, template
from common.profiles import compose
from templates.ui import STACKS


LABELS = {"match": "一致", "eol": "仅换行差异", "missing": "文件缺失",
          "changed": "内容变化", "different": "未同步或有定制",
          "unregistered": "未登记", "unchecked": "未比对模板"}


def expected_files(config):
    settings = config.get("project")
    if not isinstance(settings, dict):
        raise ValueError("缺少项目配置，无法推断门禁模板")
    stack, profile = settings.get("stack"), settings.get("profile")
    if stack not in tuple(STACKS) or profile not in (*STACKS, None):
        raise ValueError("项目技术栈无效")
    mode = settings.get("governance", "standard")
    if mode not in tuple(MODES):
        raise ValueError("项目治理模式无效")
    roles = settings.get("roles", [])
    if (not isinstance(roles, list) or not all(isinstance(role, str) for role in roles)
            or len(set(roles)) != len(roles)):
        raise ValueError("项目角色配置无效")
    keys, _ = compose(stack, profile, roles)
    assets = gate_assets(stack, keys)
    declaration = governance_declaration(stack, mode, profile, roles)
    assets["deploy/config/governance.json"] = json.dumps(declaration, indent=2)
    for name in ("quality_gate.py", "risk.py", "test_counts.py", "kit_core.py"):
        assets["deploy/" + name] = template("deploy/" + name)
    return {name: (text.rstrip() + "\n").encode() for name, text in assets.items()}


def component_files(plan):
    names = plan.config.get("components")
    if (set(plan.config) != {"components"} or not isinstance(names, list) or not names
            or any(name not in ("handover", "ui-verify") for name in names)
            or len(set(names)) != len(names)):
        raise ValueError("缺少有效的项目或独立组件配置")
    assets = {f".agents/skills/{name}/SKILL.md": template(f"skills/{name}.md") for name in names}
    if "ui-verify" in names:
        for script in ("android_audit.py", "ui_audit.mjs"):
            assets["scripts/" + script] = template(script)
    # Never reinterpret a project with a lost project configuration as a standalone install.
    if plan.files.keys() - assets.keys() - {"AGENTS.md", ".gitignore"}:
        raise ValueError("独立组件以外还有其他登记文件，请核对缺失的项目配置")
    expected = {key: (text.rstrip() + "\n").encode() for key, text in assets.items()}
    blocks = [template(name + "-rule.md").strip().encode() for name in names]
    return expected, blocks


def compare_blocks(raw, blocks):
    if raw is None:
        return "missing"
    text = raw.replace(b"\r\n", b"\n")
    for block in blocks:
        lines = block.splitlines()
        if text.count(lines[0]) != 1 or text.count(lines[-1]) != 1 or block not in text:
            return "different"
    return "match"


def compare(raw, target):
    if raw is None:
        return "missing"
    if digest(raw) == target:
        return "match"
    if b"\r\n" in raw and digest(raw.replace(b"\r\n", b"\n")) == target:
        return "eol"
    return "changed"


def registration(args):
    if args.scope != "project" or args.backup or args.force:
        raise ValueError("--registration 仅支持项目只读检查，不能与 --backup 或 --force 合用")
    root = args.project_root
    manifest = safe(root, STATE)
    if not manifest.exists():
        return [{"status": "FAIL", "registration": "absent", "registered": 0,
                 "message": "无本机登记清单，无法确定项目配置。请向维护者核对来源与版本"}]
    if not manifest.is_file() or not manifest.stat().st_size:
        raise ValueError("登记清单不是有效文件")
    plan = Plan(root, args)
    blocks = []
    docs = {}
    if getattr(args, "require_updates", False):
        if "project" not in plan.config:
            raise ValueError("--require-updates 需要完整项目登记")
    if getattr(args, "require_docs", False):
        from common.documents import registered_policy, tools, CATALOG, validate_catalog, managed
        policy = registered_policy(plan)
        if not policy or not plan.get(CATALOG):
            raise ValueError("未启用产品文档或登记不完整")
        profile = policy["profile"]
        validate_catalog(plan.get(CATALOG), profile)
        docs.update({k: v.encode() for k, v in tools(profile).items()})
    if "project" in plan.config:
        expected = expected_files(plan.config)
        expected.update(docs)
        if getattr(args, "require_updates", False):
            expected["scripts/kit_updates.py"] = (template("kit_updates.py").rstrip() + "\n").encode()
        if args.require_signoff:
            name = "deploy/acceptance.py"
            expected[name] = (template(name).rstrip() + "\n").encode()
        if args.require_evolution:
            for helper in EVOLUTION_HELPERS:
                expected["scripts/" + helper] = (template(helper).rstrip() + "\n").encode()
    else:
        if args.require_signoff:
            raise ValueError("--require-signoff 需要完整项目登记，不能用于独立组件")
        if args.require_evolution:
            raise ValueError("--require-evolution 需要完整项目登记，不能用于独立组件")
        expected, blocks = component_files(plan)
    for name, item in plan.files.items():
        path = Path(name)
        if (not path.parts or path.as_posix() != name or "\\" in name
                or path.parts[0].casefold() == ".ai-kit" or name.lower().endswith(".zip")
                or not name.isprintable() or not isinstance(item["sha"], str)
                or not re.fullmatch("[0-9a-f]{64}", item["sha"])):
            raise ValueError("登记路径或摘要无效")

    required = set(expected)
    if blocks:
        required.add("AGENTS.md")
    covered = len(plan.files.keys() & required)
    state = "covered" if covered == len(required) else "partial"
    if not plan.files:
        state = "empty"
    details = []
    for name in sorted(plan.files.keys() | required):
        path = safe(root, name)
        if path.exists() and not path.is_file():
            raise ValueError(f"登记目标不是常规文件 {name}")
        raw = path.read_bytes() if path.exists() else None
        record = (compare(raw, plan.files[name]["sha"]) if name in plan.files else "unregistered")
        if blocks and name == "AGENTS.md":
            current = compare_blocks(raw, blocks)
        else:
            current = compare(raw, digest(expected[name])) if name in expected else "unchecked"
        if current == "changed":
            current = "different"
        invalid_owner = name in docs and not managed(name, raw, plan.files.get(name))
        if name == "scripts/kit_updates.py" and name in required:
            item = plan.files.get(name, {})
            invalid_owner = (item.get("owner") != "project" or item.get("shared") or
                             item.get("original") is not None or record not in ("match", "eol"))
        if not invalid_owner and record == "match" and current in ("match", "unchecked"):
            continue
        if invalid_owner:
            status = "FAIL"
        elif current == "unchecked":
            status = "INFO" if record == "eol" else "WARN"
        elif record == "unregistered" or current in ("missing", "different"):
            status = "FAIL"
        elif current == "eol" and name.startswith(".githooks/"):
            status = "FAIL"
        else:
            status = "WARN" if record == "changed" else "INFO"
        message = f"{name} | 登记比对 {LABELS[record]}，当前模板 {LABELS[current]}"
        if invalid_owner:
            message += "，工具缺失、所有权或原始摘要不一致"
        if current == "eol" and name.startswith(".githooks/"):
            message += "，钩子要求 LF"
        details.append(dict(status=status, message=message, path=name, record=record, template=current))

    level = next((s for s in ("FAIL", "WARN") if any(r["status"] == s for r in details)), "PASS")
    if blocks:
        components = sorted(plan.config["components"])
        level = "FAIL" if level == "FAIL" else "WARN"
        message = (f"仅组件 {'、'.join(components)}，登记覆盖 {covered}/{len(required)}。"
                   "未检查完整项目门禁，请勿据此判定项目已接入")
        return [dict(status=level, message=message, registration="components_only",
                     components=components, registered=len(plan.files), covered=covered,
                     required=len(required)), *details]
    label = {"empty": "空登记", "partial": "关键项登记不全", "covered": "关键项已登记"}[state]
    message = f"{label}，登记文件 {len(plan.files)}，关键项 {covered}/{len(expected)}。只读检查"
    if level != "PASS":
        message += "，请核对差异及维护者提交，勿强制接管"
    return [dict(status=level, message=message, registration=state, registered=len(plan.files),
                 covered=covered, required=len(expected)), *details]

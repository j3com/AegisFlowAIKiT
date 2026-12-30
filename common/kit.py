"""Assemble project and global assets without executing project code."""
import json
import os
import re
from common.environment import KIT, VERSION
from common.file_ops import Plan, digest, safe
from templates import ui, sync
from common.shipping import scaffold
from common.profiles import compose, enrich, examples
from common.governance import ADDITIONS, MODES, UI, seed, discover, document_skills, DOCUMENT_SKILLS

TEMPLATES = KIT / "templates"
EXTRA = ("roadmap", "project-audit", "task-plan", "regression-check", "release-check",
         "release-build", "deploy", "deploy-verify", "delivery", *ADDITIONS)
TARGETS = ("claude", "cursor", "trae", "windsurf", "copilot")
DEFAULTS = TARGETS[:3]
EVOLUTION_HELPERS = ("evolution.py", "frontier.py")


def template(name):
    return (TEMPLATES / name).read_text(encoding="utf-8")


def asset(plan, rel, content, owner):
    # Only migrate exact, known stock v4.1 files. Preserve modified variants.
    known = LEGACY.get(rel, ())
    old = plan.get(rel)
    legacy = bool(old and digest(old.replace(b"\r\n", b"\n")) in known)
    plan.put(rel, content, owner, legacy=legacy)


LEGACY = json.loads(template("legacy-hashes.json"))


def skill(plan, scope, name, content=None, owner="baseline"):
    prefix = ".agents/" if scope == "project" else ""
    asset(plan, f"{prefix}skills/{name}/SKILL.md", content or template(f"skills/{name}.md"), owner)


def docset(stack, profile, theme):
    tech = ui.STACKS[stack]
    return {
        "README.md": f"""# 项目工程说明

技术栈 {tech}，附加规范 {profile or '无'}，主题 {theme if stack in ('android','web') else '不适用'}。
先读 AGENTS.md，运行 python -B scripts/lifecycle.py brief，核对 ROADMAP.md、TASK_INDEX.md 和 TASK_CONTEXT.md。
在 Git 根目录用 python scripts/install-git-hooks.py 启用本地检查。
运行 python scripts/verify.py，核对 VERIFICATION_CHEATSHEET.md 和 CI 环境。""",
        "ARCHITECTURE.md": f"""# 系统架构

{tech}

界面与接口负责解析和展示，领域层负责业务规则和状态机，外部服务通过适配器实现。
领域层不依赖界面或具体驱动。按实际仓库补充模块、入口与依赖方向。
重要决策归档在 docs/decisions/，接口约定见 docs/protocols/。""",
        "CONTEXT.md": "# 项目上下文\n\n<!-- handoff-phase: source -->\n\n## 当前目标\n建立可验证的工程基线。\n\n## 已确认决策与约束\n\n## 入口与依赖",
        "TASK_CONTEXT.md": "# 当前任务\n\n## 进行中\n- [ ] TASK-1 核实项目构建与测试命令\n\n## 已验证与未验证\n\n## 阻塞及下一步",
        "TASK_INDEX.md": "# 任务索引\n\n|编号|目标|状态|详情与证据|\n|---|---|---|---|\n|TASK-1|核实项目构建与测试命令|待执行|[验证说明](VERIFICATION_CHEATSHEET.md)|\n",
        "ROADMAP.md": template("roadmap.md"),
        "LIFECYCLE.md": template("LIFECYCLE.md"),
        "CHANGELOG.md": "# Changelog\n",
        "VERIFICATION_CHEATSHEET.md": f"""# {tech} 验证

运行 `python scripts/verify.py`。找不到检查命令时请补充实际构建和测试命令。
Web 需安装锁定的依赖，Android 请核对 JDK、SDK 与 Gradle 变体，ROS 2 先加载工作环境，嵌入式需项目工具链。
CI 使用项目实际的依赖管理器、版本与构建参数，按需调整 .github/workflows/ci-quality-gate.yml。
对代码、测试、构建、部署、真机、现场性能分别记录证据，未执行的项目标明原因。""",
        "docs/tasks/TEMPLATE.md": "# 任务编号与目标\n\n## 范围和依赖\n\n## 验收条件\n\n## 变更与证据\n\n## 风险和下一步",
        "docs/protocols/README.md": "# 接口契约\n\n记录协议版本、字段单位、错误码、兼容性与示例，使用脱敏数据。",
        "docs/decisions/TEMPLATE.md": "# 决策编号\n\n## 背景\n\n## 备选方案\n\n## 决策依据\n\n## 影响与回退",
        "docs/verification/TEMPLATE.md": "# 验证记录\n\n版本、时间、环境、命令、设备、证据链接\n\n" +
            "\n".join(f"- {name}，未执行" for name in ("代码检查", "测试", "构建", "部署", "真机", "现场性能")),
        "docs/archive/README.md": "# 历史任务\n\n按任务编号归档已完成详情，保留 TASK_INDEX.md 中的有效链接。",
    }


def gate_assets(stack, keys):
    return {
        ".githooks/commit-msg": template("hook.sh"),
        ".githooks/pre-commit": template("hook.sh"),
        ".githooks/check.py": template("check.py"),
        "scripts/install-git-hooks.py": template("install-git-hooks.py"),
        "scripts/lifecycle.py": template("lifecycle.py"),
        "scripts/portfolio.py": template("portfolio.py"),
        "scripts/ci_check.py": template("ci_check.py"),
        "scripts/context_check.py": template("context_check.py"),
        "scripts/verify.py": template("verify.py").replace("__STACK__", stack),
        ".github/workflows/ci-quality-gate.yml": template("workflows/ci-quality-gate.yml").replace("__PROFILE__", " + ".join(keys or [stack])),
    }


def project(plan, stack, theme, profile, package, governance="standard", ui_profile="auto", skill_policy="reuse",
            roles=None, web_ui="auto"):
    if stack not in ui.STACKS or theme not in ui.THEMES or profile not in (*ui.STACKS, None):
        raise ValueError("配置中的技术栈或主题无效")
    if not re.fullmatch(r"[a-zA-Z][\w]*(?:\.[a-zA-Z][\w]*)+", package, re.ASCII):
        raise ValueError("Android 包名格式无效")
    if governance not in MODES or ui_profile not in UI or skill_policy not in ("reuse", "local"):
        raise ValueError("治理或 UI 配置无效")
    plan.ignore(".ai-kit/")
    attrs = (plan.get(".gitattributes") or b"").decode("utf-8")
    if ".githooks/" not in attrs:
        plan.put(".gitattributes", (attrs.rstrip() + "\n" if attrs else "") + ".githooks/* text eol=lf", "shared", merge=True)
    roles = sorted(set(roles or []))
    if web_ui not in ("auto", "react", "vue"):
        raise ValueError("未知 Web 框架")
    if roles and "robot" not in (stack, profile):
        if not profile:
            profile = "robot"
        else:
            raise ValueError("设备角色需要 robot 主栈或附加规范")
    keys, sections = compose(stack, profile, roles)
    vue = stack == "web" and web_ui == "vue"
    if stack == "web" and web_ui == "auto":
        for path in ("package.json", "apps/web/package.json", "frontend/package.json"):
            raw = plan.get(path)
            if raw:
                pkg = json.loads(raw.decode("utf-8-sig"))
                deps = set(pkg.get("dependencies", {})) | set(pkg.get("devDependencies", {}))
                if deps & {"vue", "nuxt"}:
                    vue = True
                    break
    from common.documents import configure
    configure(plan)
    scaffold(plan, stack, governance, profile, roles)
    plan.config["project"] = dict(stack=stack, theme=theme, profile=profile, package=package, governance=governance, ui_profile=ui_profile, skill_policy=skill_policy, roles=roles, web_ui=web_ui)
    rules = ui.generate_agents_md(stack, theme, vue)
    if vue:
        tech = "Vue / Nuxt Web"
    else:
        tech = ui.STACKS[stack]
    for name in dict.fromkeys((stack, profile)):
        if name:
            rules += "\n" + template(f"stacks/{name}.md")
    rules += """
## 流程
开工按 $strict-engineering 查 kit_updates.py。
运行 python -B scripts/lifecycle.py brief 及 evolve，用 $roadmap 核对 ROADMAP.md 与反馈，按需展开，保留强制检查。
验收查 check 和 status。遇 advice 先报首项、依据和两种选择，用户选定后再改，复测并独立审核。
$task-plan 拆解，跨模块用 $change-impact，$project-audit 查完整性，$regression-check 查回归。结束更新索引、证据与未验证范围，交接前用 $context-check 查状态和下一步。

发版前用 $release-check。构建交付读 deploy/README_DEPLOY.md。$release-build 核版本和摘要，$deploy 计划或实施，$deploy-verify 查安装与服务，$delivery 归档审核后的交付物。部署前确认环境、授权、恢复及数据保留。真实动作、数据库迁移、外部发布分别核实。
"""
    rules += f"\n## 项目治理与界面场景\n治理强度 {governance}，界面类型 {ui_profile}。{UI[ui_profile]}\n"
    if document_skills(plan):
        rules += ("\n产品文档按需调用 $doc-plan 规划、$doc-maintain 追踪变更、$doc-check 核验。"
                  "从项目根运行 python -B scripts/documents/main.py audit --audience customer 盘点客户资料。"
                  "先核对受众授权，未映射项需人工复核。\n")
    rules += template("conduct.md")
    rules += "\n按任务查阅 docs/engineering/WORKFLOW.md 与 docs/engineering/PROFILE.md。"
    rules += sections.get("编码约束", "")
    seed(plan, governance)
    old = plan.get("AGENTS.md") or b""
    base = old.replace(b"\r\n", b"\n").rstrip()
    # Recognize the original optional rules only at the end of stock v4.1 files.
    for _ in range(2):
        for key in ("ui-verify", "handover"):
            marker = template("legacy-" + key + ".md").encode().strip()
            if base.endswith(marker):
                base = base[:-len(marker)].rstrip()
    if digest(base + b"\n") in LEGACY["AGENTS.md"]:
        for key in ("ui-verify", "handover"):
            if template("legacy-" + key + ".md").encode().strip() in old.replace(b"\r\n", b"\n"):
                names = plan.config.setdefault("components", [])
                if key not in names:
                    names.append(key)
        plan.put("AGENTS.md", rules, "project", legacy=True)
    else:
        asset(plan, "AGENTS.md", rules, "project")
    docs = docset(stack, profile, theme)
    from templates.lifecycle import HEADER
    original = plan.get("ROADMAP.md")
    if original is not None and HEADER.encode() not in original:
        plan.log("WARN", "保留既有 ROADMAP.md，请独立备份并参照 LIFECYCLE.md 迁移，合并前运行 lifecycle.py check")
    if vue:
        docs = {p: text.replace(ui.STACKS[stack], tech) for p, text in docs.items()}
    strict = enrich(plan, docs, sections, template("skills/strict-engineering.md"))
    skill(plan, "project", "strict-engineering", strict, "project")
    reused = discover(plan, "project", skill_policy)
    for name in EXTRA:
        if name not in reused:
            skill(plan, "project", name, owner="project")
    for name in document_skills(plan):
        if name in reused:
            continue
        rel = f".agents/skills/{name}/SKILL.md"
        data, item = plan.get(rel), plan.files.get(rel)
        if ((data is not None and not item) or (item and
                (item["owner"] != "documents" or item.get("shared") or
                 (data is not None and digest(data) != item["sha"])))):
            plan.log("WARN", f"保留项目自有或已修改的文档技能 {name}，请人工核对")
            continue
        skill(plan, "project", name, owner="documents")
    for rel, text in docs.items():
        item = plan.files.get(rel, {})
        if plan.get(rel) is None or (item.get("owner") == "seed" and digest(plan.get(rel)) == item["sha"]):
            plan.put(rel, text, "seed")
    assets = gate_assets(stack, keys)
    if stack in ("web", "android"):
        designer = template("vue.md") if vue else ui.generate_ui_designer_skill(stack, theme)
        skill(plan, "project", "ui-designer", designer, "project")
    if stack == "web" and not vue:
        assets.update(ui.generate_web_blocks())
        assets["styles/theme-preset.css"] = ui.generate_web_theme_css(theme)
        assets["blocks/StatusBlock.tsx"] = template("StatusBlock.tsx")
    if stack == "android":
        assets.update(ui.generate_android_theme_files(theme))
        assets.update(ui.generate_android_blocks())
        assets["blocks/StatusScreen.kt"] = template("StatusScreen.kt")
    if stack == "embedded" or profile == "embedded":
        assets["scripts/firmware_budget.py"] = template("firmware_budget.py")
        assets["scripts/firmware.example.json"] = template("firmware.example.json")
    for helper in EVOLUTION_HELPERS:
        assets["scripts/" + helper] = template(helper)
    assets["scripts/kit_updates.py"] = template("kit_updates.py")
    assets.update(examples(keys))
    for rel, text in assets.items():
        asset(plan, rel, text.replace("__PACKAGE__", package), "project")
    return assets


def component(plan, scope, name):
    if name == "baseline":
        text = template("global.md").replace("<!-- CONDUCT -->", template("conduct.md").strip())
        reused = discover(plan, scope, "local")
        for key in ("strict-engineering", "ui-designer", *EXTRA):
            if key not in reused:
                skill(plan, scope, key)
    elif name in ("handover", "ui-verify"):
        text = template(name + "-rule.md")
        skill(plan, scope, name, owner=name)
        if scope == "project" and name == "ui-verify":
            for f in ("ui_audit.mjs", "android_audit.py"):
                asset(plan, "scripts/" + f, template(f), name)
            plan.ignore(".ui-audit/")
    else:
        raise ValueError("未知组件")
    lines = text.strip().splitlines()
    plan.block("AGENTS.md", lines[0], lines[-1], text, "rules")
    components = plan.config.setdefault("components", [])
    if name not in components:
        components.append(name)


def warn_handoff(plan, assets):
    """Check the proposed project state with the trusted kit, never the project's Python."""
    from templates import context_check

    for rel in ("scripts/lifecycle.py", "scripts/portfolio.py", "scripts/context_check.py", ".github/workflows/ci-quality-gate.yml"):
        expected = (assets[rel].rstrip() + "\n").encode("utf-8")
        if rel not in plan.files:
            plan.log("WARN", f"{rel} 未登记，未纳入项目快照，请独立备份并核对 --strict 交接步骤")
        elif (plan.get(rel) or b"").replace(b"\r\n", b"\n") != expected:
            plan.log("WARN", f"{rel} 与当前模板不同，请核对脚本和工作流是否配套支持 --strict")

    for rel in ("scripts/lifecycle.py", "scripts/verify.py"):
        expected = (assets[rel].rstrip() + "\n").encode("utf-8")
        if rel not in plan.files or (plan.get(rel) or b"").replace(b"\r\n", b"\n") != expected:
            plan.log("WARN", f"{rel} 保留原件，请独立备份并核对 --registration，核实版本前不自动执行任务自评")
    rel = "scripts/kit_updates.py"
    if rel not in plan.files or (plan.get(rel) or b"").replace(b"\r\n", b"\n") != (assets[rel].rstrip()+"\n").encode():
        plan.log("WARN", "保留旧更新助手，先独立备份并用 --registration --require-updates 核对，禁止自动执行")
    for helper in EVOLUTION_HELPERS:
        rel = "scripts/" + helper
        expected = (assets[rel].rstrip() + "\n").encode("utf-8")
        if rel not in plan.files or (plan.get(rel) or b"").replace(b"\r\n", b"\n") != expected:
            plan.log("WARN", f"{rel} 未登记或与模板不同，请保留原件并独立备份。运行 --registration --require-evolution 核实后再启用")
    for rel in ("deploy/acceptance.py", "deploy/quality_gate.py"):
        expected = (template(rel).rstrip() + "\n").encode("utf-8")
        if rel not in plan.files or (plan.get(rel) or b"").replace(b"\r\n", b"\n") != expected:
            plan.log("WARN", f"{rel} 未登记或与模板不同，请独立备份。严格签收前运行 --registration --require-signoff")
    try:
        report = context_check.inspect(plan.root, strict=True, planned=plan.pending)
        codes = sorted({row["code"] for row in report["issues"]})
    except (OSError, ValueError, RuntimeError):
        codes = ["unreadable_or_unsafe_document"]
    if codes:
        plan.log("WARN", "交接预检 " + ", ".join(codes)
                 + "。请核对 CONTEXT.md、TASK_INDEX.md、TASK_CONTEXT.md，合并前运行 "
                 "python -B scripts/context_check.py --strict --json")


def warn_global_default(plan):
    """Compare the user-owned baseline declaration without following its path."""
    text = (plan.get("AGENTS.md") or b"").decode("utf-8-sig")
    sections = re.split(r"(?m)^##[ \t]+后续项目的工程治理基线[ \t]*\r?$", text)
    if len(sections) == 1:
        return
    body = re.split(r"(?m)^#{1,2}[ \t]+", sections[1], maxsplit=1)[0]
    matches = re.findall(
        r"默认采用\s*AI Kit\s*v(\d+\.\d+(?:\.\d+)?)\s*[，,]\s*套件目录为\s*`([^`\r\n]+)`", body)
    if len(sections) != 2 or len(matches) != 1:
        plan.log("WARN", "无法唯一识别 AGENTS.md 中的默认套件，请核对版本和目录")
        return
    version, directory = matches[0]
    # Compare lexically, without accessing an untrusted local path or network share.
    actual = os.path.normcase(os.path.normpath(directory))
    if version not in (VERSION, VERSION.removesuffix(".0")) or actual != os.path.normcase(str(KIT)):
        plan.log("WARN", f"AGENTS.md 中的默认套件与本次工具 v{VERSION}（{KIT}）不一致，"
                         "保留用户段落，请单独核对默认版本和目录")


def roots(args):
    if args.scope in ("both", "global"):
        yield "global", args.codex_home
    if args.scope in ("both", "project"):
        yield "project", args.project_root


def scoped_plans(args, *, writing):
    plans = [(scope, Plan(root, args)) for scope, root in roots(args)]
    # Check both targets before the first scope can write.
    if writing and len(plans) > 1:
        for _, plan in plans:
            plan.check_write_version()
    return plans


def install(args, name):
    rows = []
    for scope, plan in scoped_plans(args, writing=True):
        if scope == "project" and name == "baseline":
            raise ValueError("全局基线仅支持 --scope global，项目请运行 init_ai_kit.py")
        if scope == "project":
            plan.ignore(".ai-kit/")
        component(plan, scope, name)
        rows.extend(plan.apply())
    return rows


def distribute(plan, targets, clean=False, *, skill_mode=None, check_shared=False):
    if not set(targets).issubset(TARGETS):
        raise ValueError("不支持的同步目标")
    saved = plan.config.get("on_demand_targets", [])
    if not isinstance(saved, list) or not all(t in TARGETS for t in saved):
        raise ValueError("无效的按需同步目标")
    if skill_mode not in (None, "default", "on-demand"):
        raise ValueError("无效的技能同步模式")
    enabled = set(saved)
    if clean or skill_mode == "default":
        enabled.difference_update(targets)
    elif skill_mode == "on-demand":
        enabled.update(targets)
    if enabled:
        plan.config["on_demand_targets"] = sorted(enabled)
    else:
        plan.config.pop("on_demand_targets", None)
    if clean:
        plan.remove({"sync-" + t for t in targets})
        plan.config["targets"] = sorted(set(plan.config.get("targets", [])) - set(targets))
        return
    agents = plan.get("AGENTS.md")
    if not agents:
        raise ValueError("请先初始化 AGENTS.md")
    skills = []
    sources = {}
    folder = safe(plan.root, ".agents/skills")
    paths = {p.relative_to(plan.root).as_posix() for p in folder.glob("*/SKILL.md")}
    paths.update(p for p in plan.pending if p.startswith(".agents/skills/") and plan.pending[p])
    for rel in sorted(paths):
        path = safe(plan.root, rel)
        skill = sync.parse_skill_md(path, plan.get(rel).decode("utf-8-sig"))
        skills.append(skill)
        name, _, body = skill
        if body:
            sources[name] = rel
        else:
            plan.log("WARN", f"技能 {name} 的正文为空，请核对项目技能")
    names = [name.casefold().replace("-", "_") for name, _, _ in skills]
    if "project" in plan.config or check_shared:
        required = set(EXTRA) | {"strict-engineering"} | set(document_skills(plan))
        optional = {"ui-designer", "ui-verify", "handover"}
        mentioned = set(re.findall(r"\$([a-z][a-z0-9_-]*)", agents.decode("utf-8-sig")))
        required.update(optional & mentioned)
        if check_shared:
            from common.documents import CATALOG
            required.update(mentioned.intersection(DOCUMENT_SKILLS))
            if safe(plan.root, CATALOG).is_file() and safe(plan.root, "scripts/documents/main.py").is_file():
                required.update(DOCUMENT_SKILLS)
        missing = sorted(required - sources.keys())
        if missing:
            plan.log("WARN", "以下技能仅在用户环境可用或缺失，未分发 " + ", ".join(missing)
                     + "。跨机使用请预览 init_ai_kit.py --skill-policy local 并重新同步")
    elif "roadmap" not in sources and enabled.intersection(targets):
        plan.log("WARN", "缺少本地 roadmap 技能")
    if len(set(names)) != len(names):
        raise ValueError("存在重复或规范化后冲突的技能名称")
    expected = {"AGENTS.md": agents}
    if check_shared and {"windsurf", "copilot"}.intersection(targets):
        expected.update({rel:plan.get(rel) for rel in sources.values()})
    for target in targets:
        owner = "sync-" + target
        outputs = {}

        def emit(path, content):
            outputs[path.relative_to(plan.root).as_posix()] = content

        text = agents.decode("utf-8-sig")
        if target in enabled:
            text = text.rstrip() + "\n" + sync.skill_guide(target, sources)
        params = (emit, plan.root, text)
        if target == "claude":
            sync.sync_claude(*params, skills, on_demand=target in enabled)
        elif target == "windsurf" and target in enabled:
            sync.sync_windsurf(*params, [])
        elif target == "copilot":
            sync.sync_copilot(*params)
        else:
            getattr(sync, "sync_" + target)(*params, skills)
        if check_shared:
            expected.update({rel:(content.rstrip() + "\n").encode() for rel, content in outputs.items()})
        else:
            for rel, content in outputs.items():
                plan.put(rel, content, owner)
            plan.remove({owner}, keep=outputs)
    if check_shared:
        return expected
    plan.config["targets"] = sorted(set(plan.config.get("targets", [])) | set(targets))

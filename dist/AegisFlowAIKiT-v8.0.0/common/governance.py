"""v5 profiles, project documentation and discovery of compatible skills."""
import re
from common.file_ops import safe

ADDITIONS = ("requirements", "architecture-review", "code-review", "security-review",
             "test-plan", "performance-check", "incident-review", "operations",
             "contract-check", "hardware-validation", "media-performance",
             "change-impact", "context-check")
MODES = ("light", "standard", "strict")
UI = {
    "auto": "优先遵循现有产品设计系统、可访问性和真实使用场景。",
    "admin": "后台管理重视数据密度、搜索、筛选、批量处理和键盘导航。",
    "consumer": "消费应用关注品牌、触达成本、首次使用引导及错误恢复。",
    "industrial-control": "工业控制突出告警等级、操作反馈、权限与异常降级，状态不可只靠颜色表达。",
    "robot-remote": "机器人遥控优先横屏、双手操作、链路延迟与状态时效。分开显示请求、应答和回读。",
    "dashboard": "监控大屏关注远距识别、趋势、告警、刷新时间和缺测数据。",
    "chat": "对话界面关注长文本、阅读位置、流式中断、重试和复制反馈。",
}
DOCS = {
    "requirements": ("需求与范围", "REQ 编号、来源与目标", "非目标与约束", "场景、异常与逐条验收标准（同一需求多项时分别登记 AC 编号）", "变更记录与关联任务"),
    "testing": ("测试计划", "TEST、REQ 与 AC 编号，按发布版本在 deploy/config/trace.json 登记实际通过 ID 或人工审核", "环境、基线与数据", "正向、边界、失败与恢复", "命令与预期结果"),
    "risks": ("风险与技术债", "风险等级和影响面", "缓解、负责人及期限", "残余风险与复查"),
    "architecture": ("架构评审", "上下游与依赖方向", "接口、存储、兼容性", "备选方案、成本与 ADR"),
    "security": ("安全与隐私", "资产分级和信任边界", "权限、凭据、日志脱敏和数据保留期", "依赖清单与风险处置"),
    "performance": ("性能基线", "环境、负载、样本数量与预热", "基线值、实测值、单位和阈值", "异常样本与结论"),
    "releases": ("发布记录", "版本、提交与 VERIFY 编号", "清单摘要、构建工具和依赖版本", "风险、兼容期限和回退条件"),
    "deployment": ("部署实施", "目标、授权与变更窗口", "数据备份与恢复演练", "健康检查、失败停止条件与 DEPLOY 编号"),
    "acceptance": ("客户验收", "版本、清单摘要与设备", "逐需求核对证据", "签收、遗留风险与复验时间"),
    "operations": ("运维与退役", "服务目标、指标、告警与责任人", "备份周期、恢复时间和数据丢失目标", "提交、清单摘要、证据引用、访问权限、留存期限和恢复抽查记录", "退役通知、迁移、访问撤销和归档"),
    "incidents": ("事故复盘", "影响、时间线与止损", "证据、根因与复现", "纠正任务、关闭责任人、恢复演练引用与回归 ID"),
}


def seed(plan, mode):
    for index, (folder, sections) in enumerate(DOCS.items()):
        if mode == "light" and index > 1:
            break
        if mode == "standard" and folder in ("operations", "incidents"):
            continue
        path = f"docs/{folder}/TEMPLATE.md"
        if plan.get(path) is None:
            plan.put(path, "# " + sections[0] + "\n\n" + "\n\n".join("## " + s for s in sections[1:]), "seed")


def installed(folder):
    result = {}
    if not folder.is_dir():
        return result
    for path in sorted(folder.glob("*/SKILL.md")):
        try:
            content = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            continue
        parts = content.split("---", 2)
        if len(parts) != 3 or parts[0].strip():
            continue
        match = re.search(r"""(?m)^name:\s*["']?([a-z0-9_-]+)["']?\s*$""", parts[1])
        if match and re.search(r"(?m)^description:[ \t]*\S", parts[1]):
            result.setdefault(match[1], []).append(path)
    return result


DOCUMENT_SKILLS = ("doc-plan", "doc-maintain", "doc-check")


def document_skills(plan, scope="project"):
    if scope == "project" and "documents" in plan.config:
        return DOCUMENT_SKILLS
    return ()


def discover(plan, scope, policy):
    global_dir = plan.args.codex_home if hasattr(plan.args, "codex_home") else None
    local = plan.root/(".agents/skills" if scope == "project" else "skills")
    current = installed(local)
    external = installed(global_dir/"skills") if scope == "project" and global_dir and policy == "reuse" else {}
    reused = set()
    for name in (*ADDITIONS, *document_skills(plan, scope)):
        same = current.get(name, [])
        expected = local/name/"SKILL.md"
        if same and (len(same) > 1 or expected not in same):
            plan.log("WARN", f"已有同名技能 {name}，保留原路径并跳过安装")
            reused.add(name)
        elif not expected.exists() and name in external and expected.relative_to(plan.root).as_posix() not in plan.files:
            if name in DOCUMENT_SKILLS:
                candidates = external[name]
                parts = candidates[0].read_text("utf-8-sig").split("---", 2)
                if len(candidates) != 1 or len(parts) != 3 or not parts[2].strip():
                    plan.log("WARN", f"共享技能 {name} 重名或正文为空，需人工核对或显式使用 local")
                    reused.add(name)
                    continue
            plan.log("INFO", f"复用用户级技能 {name}，第三方行为请核对其说明")
            reused.add(name)
    return reused

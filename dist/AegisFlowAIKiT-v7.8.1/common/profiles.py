"""Compose project-specific guidance from short, versioned sections."""
from common.environment import KIT
import json
import re

ROOT = KIT/"templates"
ROLES = {
    "android-remote": "遥控器重点核对配对、控制权、状态时效、前后台和视频恢复。区分本机显示与远端回读。",
    "android-robot": "主控重点核对外设适配、任务进度持久化、开机状态和硬件资源竞争。",
    "robot-edge": "边缘计算记录推理模型、输入尺寸、设备与驱动版本，比较并发解码、推理队列、温度和降级行为。",
    "robot-platform": "管理平台核对设备归属、跨租户授权、任务幂等、历史保留、离线补传和审计。",
    "robot-simulation": "仿真记录场景版本、种子、仿真时钟和注入的异常，验证回放可重复性，单列实物差异。",
}


def compose(stack, profile, roles):
    if any(role not in ROLES for role in roles):
        raise ValueError("未知设备角色")
    keys = []
    stacks = {stack, profile}
    if "web" in stacks:
        keys.append("web-fullstack")
    if "android" in stacks:
        keys.append("android-general")
    if "robot" in stacks and "android" in stacks:
        keys.append("android-robot")
    if "backend" in stacks:
        keys.append("backend")
    if "embedded" in stacks:
        keys.append("embedded")
    sections = {}
    for key in keys:
        raw = (ROOT/"profiles"/(key+".md")).read_text(encoding="utf-8")
        title, *parts = re.split(r"(?m)^## (.+)\n", raw)
        for label, body in zip(parts[::2], parts[1::2]):
            sections[label] = sections.get(label, "") + "\n\n### " + title.strip("# \n") + "\n\n" + body.strip()
    if roles:
        sections["编码约束"] = sections.get("编码约束", "") + "\n\n### 设备职责\n\n" + "\n".join(
            f"- {role} · {ROLES[role]}" for role in roles)
    return keys, sections


def enrich(plan, docs, sections, strict):
    workflow = (ROOT/"workflows/development.md").read_text(encoding="utf-8")
    plan.put("docs/engineering/WORKFLOW.md", workflow, "project")
    guide = "# 专项开发与验收\n\n按当前任务选用相关章节。命令中的占位符需按实际模块替换。"
    for title, body in sections.items():
        guide += f"\n\n## {title}" + body
    if not sections:
        guide += "\n\n按项目契约选择输入边界、异常和恢复用例。先列出已有测试命令。"
    plan.put("docs/engineering/PROFILE.md", guide, "project")
    mapping = {"ARCHITECTURE.md": "架构", "CONTEXT.md": "诊断", "TASK_CONTEXT.md": "最小链路",
               "VERIFICATION_CHEATSHEET.md": "单点验证", "docs/verification/TEMPLATE.md": "验收"}
    for path, key in mapping.items():
        if key in sections:
            docs[path] += "\n\n## " + key + sections[key]
    docs["VERIFICATION_CHEATSHEET.md"] += "\n\n在项目根目录运行 `python scripts/verify.py --list`，按 docs/engineering/WORKFLOW.md 选择 V0 至 V5。"
    docs["README.md"] += "\n\n先阅读 docs/engineering/PROFILE.md，使用 `python deploy/quality_gate.py --stage staging --ready` 核对接入缺项。"
    topics = [line[4:] for line in sections.get("最小链路", "").splitlines() if line.startswith("### ")]
    return (strict.rstrip() + "\n\n## 当前项目的最小链路\n\n"
            + "、".join(topics or ["通用工程"]) + "请按 docs/engineering/PROFILE.md 中的最小链路和编码约束逐项验证。")


def examples(keys):
    features = []
    commands = {name: ["{python}", "-B", "tests/check_" + name + ".py"]
                for name in ("integration", "compatibility", "recovery", "security",
                             "performance", "review", "authorization", "simulation")}
    if "web-fullstack" in keys:
        commands["visual"] = ["node", "scripts/ui_audit.mjs", "http://localhost:3000", "--steps", "tests/ui.json"]
    if "android-general" in keys:
        commands["visual"] = ["./gradlew", ":app:verifyPaparazziDebug"]
    if "android-robot" in keys:
        commands["simulation"] = ["./gradlew", ":core:protocol:test", "--tests", "*ReplayTest"]
    if "backend" in keys:
        features += ["go-race", "python-static", "rust-strict", "sanitizers"]
    if "embedded" in keys:
        features += ["cppcheck", "sanitizers"]
    examples = {
        "scripts/verification.example.json": {"features": sorted(set(features)), "extra": {}},
        "deploy/config/checks.example.json": {"commands": commands},
    }
    return {path: json.dumps(content, ensure_ascii=False, indent=2) for path, content in examples.items()}

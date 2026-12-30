"""Opt-in installation. The publication catalog and authored sources belong to the project."""
import json
from pathlib import Path

from common.file_ops import digest, safe

CATALOG = "docs/engineering/delivery-docs.json"
PRIVATE = ("docs/engineering/document-impact.json", "docs/engineering/doc-changes.json")
BOOKS = (
    ("需求与产品设计", "产品负责人", "目标、约束、业务规则、异常与验收指标"),
    ("系统架构与详细设计", "架构负责人", "边界、组件、数据流、权限与恢复"),
    ("用户使用手册", "培训负责人", "岗位前提、操作步骤、预期、异常处理与练习"),
    ("开发人员文档", "研发负责人", "构建、接口、数据字典、兼容与测试"),
    ("部署与运维", "运维负责人", "安装、配置、升级、验证、备份与回退"),
    ("测试与验收", "测试负责人", "环境、用例、实测、未测、风险与现场签收"),
    ("版本发布", "发布负责人", "构建、变动、影响、已知问题与限制"),
)
DEPLOY = ("delivery.py", "verify_package.py", "kit_core.py", "quality_gate.py")
TEMPLATES = Path(__file__).resolve().parents[1]/"templates"


def settings(profile):
    if profile not in ("light", "standard", "strict"):
        raise ValueError("文档规格无效")
    return dict(schemaVersion=1, profile=profile, catalog=CATALOG)


def tools(profile):
    paths = {"scripts/documents/main.py": "documents/main.py",
             "deploy/document_set.py": "documents/catalog.py",
             "deploy/document_audit.py": "documents/audit.py"}
    paths.update({"deploy/"+k: "deploy/"+k for k in DEPLOY})
    result = {p: (TEMPLATES/src).read_text("utf8").rstrip()+"\n" for p, src in paths.items()}
    delivery = "deploy/delivery.py"
    result[delivery] = result[delivery].replace("DOCS_PROFILE = None", f"DOCS_PROFILE = {profile!r}")
    for filename, action in (("Build-Docs", "build"), ("Check-Docs", "check"), ("Build-Delivery", "archive"),
                             ("Audit-Docs", "audit"), ("Open-Docs", "open")):
        result[filename+".cmd"] = ('@echo off\nsetlocal\n'
            f'python -B -X utf8 "%~dp0scripts\\documents\\main.py" {action} %*\n'
            'set "result=%errorlevel%"\n'
            'if "%~1"=="" pause\nexit /b %result%\n')
    owners = {name: tool_owner(name) for name in result}
    result["deploy/document_audit.py"] = result["deploy/document_audit.py"].replace(
        "TOOL_OWNERS = {}", "TOOL_OWNERS = " + repr(owners))
    return result


def validate_catalog(raw, profile):
    def unique(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError("文档目录重复字段")
        return value

    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if (not isinstance(data, dict) or type(data.get("schemaVersion")) is not int
            or data["schemaVersion"] != 1 or data.get("docsProfile") != profile
            or not isinstance(data.get("documents"), list) or not data["documents"]):
        raise ValueError("文档规格与登记不匹配或版本不支持")


def occupied(root, rel):
    # A successful restore removes new files but can leave the empty seed directories.
    path = safe(root, rel)
    if not path.exists():
        return False
    if rel in (CATALOG, *PRIVATE) or not path.is_dir():
        return True
    if rel == "scripts/documents":
        return any(path.iterdir())
    known = {f"{i:02}_{title}" for i, (title, _, _) in enumerate(BOOKS, 1)} | {"01_快速入门"}
    for item in path.iterdir():
        if item.name not in known:
            return True
        section = safe(root, rel+"/"+item.name)
        if not section.is_dir() or any(section.iterdir()):
            return True
    return False


def tool_owner(name):
    return "shipping" if name in {"deploy/"+f for f in DEPLOY} else "documents"


def managed(name, raw, record):
    expected_owner = tool_owner(name)
    return (record is not None and record["owner"] == expected_owner and not record.get("shared")
            and raw is not None and digest(raw) == record["sha"])


def registered_policy(plan):
    if "documents" not in plan.config:
        if any(item["owner"] == "documents" for item in plan.files.values()):
            raise ValueError("文档配置丢失，停止以防降级")
        return None
    data = plan.config["documents"]
    if ("project" not in plan.config or not isinstance(data, dict)
            or type(data.get("schemaVersion")) is not int or data != settings(data.get("profile"))):
        raise ValueError("文档登记损坏")
    return data


def reserved_inputs(plan):
    # The earlier candidate did not own or read these paths.
    if "deploy/document_audit.py" not in plan.files:
        return [name for name in PRIVATE if occupied(plan.root, name)]
    return []


def inventory(plan):
    """Inspect known names only. Do not import anything from the target."""
    if not plan.root.is_dir():
        raise ValueError("项目目录不存在")
    config = registered_policy(plan)
    profile = config["profile"] if config else "standard"
    conflicts, missing = reserved_inputs(plan), []
    for name in tools(profile):
        path = safe(plan.root, name)
        if not path.exists():
            if config or name in plan.files:
                missing.append(name)
        elif (not path.is_file() or path.stat().st_nlink != 1 or name not in plan.files
              or not managed(name, plan.get(name), plan.files[name])):
            conflicts.append(name)
    if not config:
        conflicts.extend(name for name in (CATALOG, "scripts/documents", "deliverables")
                         if occupied(plan.root, name))
    elif not safe(plan.root, CATALOG).is_file():
        missing.append(CATALOG)
    else:
        validate_catalog(plan.get(CATALOG), profile)
    state = "absent" if plan.initial is None else "enabled" if config else "disabled"
    return [dict(status="WARN" if conflicts or missing else "INFO", registration=state,
                 conflicts=conflicts, missing=missing, executed=False,
                 message=f"文档盘点 {state}，保留冲突 {', '.join(conflicts) or '无'}，缺项 {', '.join(missing) or '无'}")]


def configure(plan):
    requested = getattr(plan.args, "docs_profile", None)
    old = registered_policy(plan)
    if not old and not requested:
        return
    if reserved_inputs(plan):
        raise ValueError("保留已有文档影响映射或变更单，请先独立盘点")
    if old:
        if requested and requested != old["profile"]:
            raise ValueError("变更既有文档规格需要单独迁移")
        requested = old["profile"]
    else:
        for name in (CATALOG, "scripts/documents", "deliverables"):
            if occupied(plan.root, name):
                raise ValueError(f"保留已有 {name}，请先盘点并独立备份")
    plan.config["documents"] = settings(requested)
    for rel, value in tools(requested).items():
        raw = plan.get(rel)
        record = plan.files.get(rel)
        if (raw is not None or record is not None) and not managed(rel, raw, record):
            raise ValueError(f"保留未登记或手改的 {rel}，文档接入停止，请独立复核")
        if rel not in {"deploy/"+name for name in DEPLOY}:
            plan.put(rel, value, "documents")
    if old:
        if not plan.get(CATALOG):
            raise ValueError("项目文档目录缺失，保留现状，请从独立备份恢复")
        validate_catalog(plan.get(CATALOG), requested)


# Guidance follows the existing seven volumes. Seeds are project-owned after the first write.
GUIDANCE = {
    "web": ("业务操作员", (
        "列出岗位、交易状态和越权时的结果", "画出页面、服务和会话边界",
        "说明表单提交、重复点击与超时后如何核对交易", "记录接口错误码、权限校验与缓存失效",
        "写清静态资源和接口的发布顺序及缓存回退", "记录浏览器版本、视口、键盘操作与越权反例",
        "列出受支持浏览器和升级后需重登的条件")),
    "backend": ("接口调用方", (
        "明确请求方、数据归属和重试约束", "说明服务依赖、事务边界与降级路径",
        "用脱敏请求说明成功、超时和重复请求的处理", "记录接口契约、幂等键与版本兼容",
        "核对数据库备份、迁移顺序和旧客户端回退条件", "记录幂等、并发、鉴权和数据恢复用例",
        "列出弃用接口、迁移窗口与最低客户端版本")),
    "android": ("移动端用户", (
        "列出系统版本、权限用途与拒绝后的可用功能", "说明前后台切换、进程重建与本地数据边界",
        "说明首次授权、撤销权限和离线恢复步骤", "记录生命周期、接口和存储迁移",
        "核对包名、签名一致性、保留数据升级与回退", "分列模拟器和真机的机型、系统与权限结果",
        "说明最低系统版本、包版本和不可逆迁移")),
    "robot": ("设备操作员", (
        "明确控制权、人员安全与禁用条件", "标注控制链、应答源、时钟与失效保护",
        "写明操作前置条件、失联提示与安全停止", "记录指令序号、超时、状态时效与重连规则",
        "核对控制端与固件配套，注明安全停机和回退条件", "分别记录命令发送、应答、状态读回、物理结果和现场签收",
        "列出软硬件配套版本与仿真未覆盖的限制")),
    "embedded": ("现场维护员", (
        "列出板卡版本、供电条件与安全状态", "说明引导区、分区与掉电保护",
        "说明指示灯、升级状态和异常时的停止条件", "记录引脚、总线协议、时序与资源预算",
        "核对固件标识、备份、恢复模式与回滚条件", "分别记录断电恢复、板上读回和外部测量证据",
        "列出板型、引导程序、固件和配置兼容范围")),
}


def guidance(stack, profile, roles, volume, light):
    from common.profiles import ROLES
    readers, lines = [], []
    for key in dict.fromkeys((stack, profile)):
        if key not in GUIDANCE:
            continue
        reader, prompts = GUIDANCE[key]
        if light or volume == 3:
            readers.append(reader)
        selected = (prompts[2], prompts[4], prompts[5]) if light else (prompts[volume-1],)
        lines.extend(f"[待编写] {text}。" for text in selected)
    if light or volume == 6:
        lines.extend("[待编写] "+ROLES[role] for role in roles)
    return readers, "".join("\n"+line+"\n" for line in lines)


def initialize(plan, product, stack="general", profile=None, roles=()):
    policy = plan.config.get("documents")
    if not policy:
        return
    for rel, text in tools(policy["profile"]).items():
        if rel not in plan.files or plan.get(rel).replace(b"\r\n", b"\n") != text.encode():
            raise ValueError(f"文档工具未同步 {rel}")
    if plan.get(CATALOG) is not None:
        return
    # Include first writes in the transaction and its recovery snapshot only.
    # No files[] ownership means no subsequent seed refresh or uninstall.
    docs = []
    light = policy["profile"] == "light"
    books = [("快速入门", "项目负责人", "准备、运行、操作、限制、版本与验证")] if light else BOOKS
    for i, (title, owner, topics) in enumerate(books, 1):
        source = f"deliverables/{i:02}_{title}/README.md"
        if plan.get(source) is not None:
            raise ValueError(f"项目正文已存在 {source}")
        readers, hints = guidance(stack, profile, roles, i, light)
        plan.pending[source] = f"# {title}\n\n[待编写] {topics}\n{hints}".encode()
        public = light or i not in (2, 4)
        docs.append(dict(id=f"DOC-{i:02}", title=title, ownerRole=owner, readers=[owner, *readers],
                         source=source, assets=[], classification="customer" if public else "internal",
                         requirements=[], tests=[], chapters=[], applicability="required"))
    data = dict(schemaVersion=1, docsProfile=policy["profile"], product=product, edition="1.0", documents=docs)
    plan.pending[CATALOG] = (json.dumps(data, indent=2, ensure_ascii=False)+"\n").encode()

# 项目登记状态诊断

维护者可以在升级前后分别运行 `--registration`，查看本机清单登记了哪些关键路径，以及文件内容是否与这份套件生成的模板一致。该选项从 v5.3.0 开始提供，v5.2.4 不支持。可用 `python -B manage_ai_kit.py --help` 确认当前目录支持该选项。

从套件根目录运行以下 PowerShell 命令。路径应指向获准检查的本地项目。

```powershell
$Project = (Resolve-Path -LiteralPath (Read-Host "项目根目录") -ErrorAction Stop).Path
python -B -X utf8 ./manage_ai_kit.py --registration --project-root "$Project" --json
$LASTEXITCODE
```

省略 `--json` 可阅读文字结果。命令只检查项目，不运行项目脚本，不备份、修改或接管文件。支持 `--dry-run`，拒绝 `--backup`、`--force` 及全局或双作用域。其他管理操作需单独执行。恢复请完整拼写 `--restore`，旧版可识别的 `--r` 和 `--re` 现在有歧义。

## v7.6.0 签收检查

在可信套件目录将 Project 指向已登记的项目绝对路径。此命令只读，默认 15 项没有单独比对签收脚本。

```powershell
python -B -X utf8 ./manage_ai_kit.py --registration --require-signoff --project-root "$Project" --json
$LASTEXITCODE
```

核对退出码 0、首行状态 PASS 及 covered 和 required 同为 16。合用 --require-evolution 时应为 18。独立组件不支持。覆盖数不能代替状态。失败或 WARN 时独立备份、核对旧脚本和手改，勿强制接管。登记不核实站点时间或人员授权，启用方法见[签收迁移](README_AI_KIT.md#v760-站点签收迁移)。

## v7.5.0 项目改进检查

启用 evolve 或 frontier 前，在可信套件根目录执行以下只读检查。先确认 Project 是目标绝对路径。默认的 15 项不证明两个助手已就绪。

```powershell
python -B -X utf8 ./manage_ai_kit.py --registration --require-evolution --project-root "$Project" --json
$LASTEXITCODE
```

新范围固定为 17 项。在常规 15 项上增加 scripts/evolution.py 和 scripts/frontier.py。核对退出码 0、汇总 PASS、registration 为 covered 且 covered 与 required 均为 17。下方默认脚本示例用于 15 项，启用新范围时请在调用和判断中同时切换，不能接受任一范围混用。若有 WARN 或 FAIL 先核实原件。跨任务查询还依赖常规范围内的 scripts/context_check.py。报 handoff_upgrade_required 时核对同批检查器及所有保留的手改。旧工具无法识别开关时停止并升级工具。仅组件安装不具备此能力。

组合栈应另核对共享的 deploy/config/governance.json。初始化和升级会从项目配置写入可选的 profile 和 roles。早期候选缺少这些字段时，先预览同版本升级，保留原始声明和手改。团队检出可读取已审核的声明，但不能代替安装端登记。17 项通过也不保证质量策略有效，另核对 evolve 的 policy_source 及开发门禁。

保留同名定制脚本。升级预览中的警告不能代替登记检查。未登记文件需独立备份，按升级说明在隔离副本合并，重新核对并完成回归后再运行助手。脚本与模板一致也须登记。此选项不联网、不运行项目代码、不修改文件。

## v7.0.0 诊断范围

完整项目从 13 项改为 15 项，新增 scripts/lifecycle.py 和 scripts/portfolio.py。所有者应按配套工具核实预期范围。旧版固定要求 13 项的脚本会拒绝新版结果，新版示例也拒绝 13 项结果。不要放宽为只比较 covered 与 required 相等。单独组件的 2、4、5 项范围不变。

升级预览会提示未登记的检查器或工作流需独立备份。即使文件内容与模板相同，只要未登记，诊断仍报告 partial。已登记且模板不同会在 covered 状态下返回 FAIL。升级提示是 WARN，不会替维护者确认兼容性或执行项目脚本。详见[迁移步骤](README_AI_KIT.md#六升级恢复和卸载)。

## 先看退出码和状态

|退出码|汇总 status|处理方式|
|---|---|---|
|0|PASS|本次登记检查通过。仍需执行项目自己的验证。|
|0|WARN|核对非关键项差异、本地记录变化或仅组件安装。|
|1|FAIL|核实登记、文件内容或配置错误，保留原件。|
|2|无|命令行语法错误或当前工具不支持该开关。查看标准错误，不能假设标准输出有 JSON。|

正常的 JSON 输出是一个 UTF-8 数组。第一个对象是汇总，后续对象仅列出差异。所有对象都有字符串字段 `status` 和 `message`。读取或配置错误可能只有这两个字段。不要用提示文字作程序判断。

|汇总 registration|含义|
|---|---|
|absent|缺少本机清单，registered 为 0，不返回 covered 或 required。团队新检出目录常见这种情况。|
|empty|已有项目配置，登记文件数为零。|
|partial|登记文件数大于零，关键路径未全部登记。|
|covered|所选范围内的关键路径均有登记。模板有差异时仍会返回 FAIL。|
|components_only|仅检查独立组件。components 是组件名数组。完整匹配也只返回 WARN，缺项或模板变化会返回 FAIL。|

`registered` 是整体登记路径数。`covered` 是已登记的关键路径数，`required` 是检查范围内的关键路径总数。三个计数均为整数。完整项目的 15 个关键路径包括以下文件。

- `.githooks/` 下的 commit-msg、pre-commit、check.py
- `scripts/` 下的 install-git-hooks.py、ci_check.py、context_check.py、verify.py、lifecycle.py、portfolio.py
- `.github/workflows/ci-quality-gate.yml`
- `deploy/` 下的 config/governance.json、quality_gate.py、risk.py、test_counts.py、kit_core.py

单独安装 handover 时核对 2 个路径，ui-verify 为 4 个，两者组合为 5 个。只对照对应技能、脚本和 AGENTS.md 中的组件规则块。整份 AGENTS.md 仍与登记摘要比对，用户段落的差异可单独复核。

## 读懂差异

每条差异包含项目相对路径 `path`、登记比对 `record` 和当前模板比对 `template`。两种比对都可能出现 match（一致）、eol（磁盘 CRLF 转 LF 后一致）或 missing（文件缺失）。另外，record 可以是 unregistered（未登记）、changed（文件有变化），template 可以是 unchecked（只比对登记）或 different（当前模板与文件不同）。关键项缺登记、缺文件、模板不同或钩子非 LF 会阻断。普通 CRLF 变化仅提示。非关键项仅检查已登记文件，变化或缺失时告警。

例如，工作流的 record 是 match，template 是 different，表明本机文件仍符合登记，但与当前工具输出不同。先核对项目定制和来源提交，再决定是否升级。不要单凭文件摘要判断修改人或改动原因。

## 自动化读取示例

下方 Python 函数只接受完整项目的明确通过结果，允许附带普通换行提示。输入为进程退出码和 UTF-8 标准输出。示例锁定当前 15 项范围，遇到未知状态、缺字段、其他检查范围或异常输出时返回 False，提示人工核对。可忽略额外字段。仅安装组件的项目按组件需求单独评估。

```python
import json

def project_registration_ok(exit_code, stdout):
    if exit_code != 0:
        return False
    try:
        rows = json.loads(stdout)
    except (ValueError, TypeError):
        return False
    if not isinstance(rows, list) or not rows:
        return False
    if not all(isinstance(row, dict) and isinstance(row.get("message"), str)
               for row in rows):
        return False
    summary = rows[0]
    if summary.get("status") != "PASS" or summary.get("registration") != "covered":
        return False
    counts = [summary.get(k) for k in ("registered", "covered", "required")]
    if not all(type(count) is int for count in counts):
        return False
    registered, covered, required = counts
    if not (registered >= covered == required == 15):
        return False
    return all(row.get("status") == "INFO" and row.get("record") in ("match", "eol")
               and row.get("template") in ("match", "eol", "unchecked")
               and isinstance(row.get("path"), str) and row["path"] != ""
               for row in rows[1:])
```

## 升级与回退

团队成员通常通过 Git 接收维护者审阅过的工程文件。请保管好本机的 .ai-kit/，不要上传、导入他人清单或改写摘要。重复初始化可能只登记配置。维护者在保有原清单的工作目录按[使用手册](README_AI_KIT.md)预览，逐项核对 PLAN、WARN 和实际文件差异。诊断不验证清单来源、实际测试或远端 CI，不宜设为所有成员的强制检查。停止调用这个只读入口即可退出诊断。

## v7.7.0 文档检查

从受信套件运行 `python -B -X utf8 manage_ai_kit.py --project-root ./sample --registration --require-docs --json`。按项目原有登记追加 10 项，检查五个 CMD、主入口、分册及盘点工具、交付与接收脚本，并复核共用门禁和核心工具。基础项目应为 25/25，叠加 --require-evolution 和 --require-signoff 应为 28/28。要求总状态 PASS，不能只看数量。

启用文档后，工具必须由预期模块独占登记且原始字节与登记匹配。仅换行漂移也须先复核，避免诊断通过后升级又被阻断。项目正文、冻结目录、项目声明、章节映射和变更单不得写入套件 files。三项辅助技能允许按需复用，不计入 CI 必备工具。旧项目先用 --audit-docs --json 只读盘点。若发现误登记，暂停升级和卸载，保全登记及资料原件并由项目维护者复核。卸载会保留已手改的自管入口并解除其文档工具登记。

该检查核对私有登记、当前模板、磁盘内容和声明头。完整分册与受众检查另用 [build 及 check](README_AI_KIT.md#v770-产品交付文档)。未启用、旧版不支持或工具不匹配时停止。私有登记不随交付分发，接收端独立检查外部摘要。

已有合规 v1 分册见[原地登记与恢复](README_AI_KIT.md#5-已有合规分册的原地登记)。受信套件的 --docs-migration plan 要求已登记、未启用且版本一致。--audit-docs 的 INFO 只说明已盘点，不证明资料完备。普通升级、卸载和 --restore 不自动执行此迁移或还原项目正文。迁移独立保存工具与项目原件两份备份，专用恢复需原批准摘要。

v7.7.0 起可选 --registration --require-updates，完整项目单项为 16/16，可与 --require-docs 联用。仅接受由项目安装器登记、原始为空、内容与当前模板一致的助手。只读检查不启用联网。未确认来源、存在手改或缺少登记时保留原件，参阅[稳定版提醒与下载](README_AI_KIT.md#稳定版提醒与下载)。

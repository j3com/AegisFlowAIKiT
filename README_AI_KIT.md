# AI Kit 8.1.0 · AI 全生命周期软件工程治理套件

本套件为新项目提供工程治理规则、检查脚本和交付工具。已有项目先核对项目规则并预览变更。

这套 Python 命令为已有仓库安装工程规则、技能、示例组件、检查脚本和 CI。它不会创建完整的 React、Gradle 或 ROS 工程。请保留整个 v8.1.0 文件夹，七个入口共用 common、templates 和 VERSION。建议使用 Python 3.10+、Git 2.30+。核心命令仅使用 Python 标准库。Windows 使用 python 或 py -3。

## 从这里开始

| 你要做什么 | 从哪里开始 | 如何判断下一步 |
| --- | --- | --- |
| 第一次接入 | [预览通用项目](README.md#快速体验)或[选择技术栈](#一快速接入) | 确认目标目录、已有规则和冲突，再写入。 |
| 接手团队仓库 | [核对已提交资料](#在新检出中核对完整项目资料) | 新检出缺少私有清单很常见，先问清仓库采用的接入方式。 |
| 继续开发 | [完成第一个任务](#完成第一个任务) · [路线与反馈](templates/LIFECYCLE.md) | 交接和索引指向同一任务，保留验收依据。 |
| 测试与协作 | [专项配置](专项验证配置.md) · [CI 与体检](#三门禁ci-和环境体检) · [多工具同步](#五多工具同步) | 核对实际执行的用例和每个平台的结果。 |
| 升级或回退 | [登记诊断](REGISTRATION.md) · [版本差异](版本说明.md#版本能力演进) · [备份与恢复](#六升级恢复和卸载) | 阅读跨越的版本变化，保留升级快照并在副本试恢复。 |
| 发布与实施 | [本地发版](#七本地发版) · [正式交付](#八正式构建实施与交付) | 分别核对审批、构建、安装、服务和业务验收记录。 |

**先分清两个目录。** 套件目录包含 `init_ai_kit.py` 和 `manage_ai_kit.py`。目标项目是要接入规范的代码库。两者分开放置，不把项目放进发布目录。下文 PowerShell 示例使用 `$Kit` 和 `$Project` 表示这两个绝对路径。Linux 或 macOS 可在套件根目录使用[首页命令](README.md#快速体验)，按本机环境将 `python` 替换为 `python3`。

### 完成第一个任务

在已接入且可信的**目标项目根目录**运行。空目录体验时，测试入口列表可能为 `[]`，须在有实际测试的项目中继续验证。初次安装先打开 `AGENTS.md`、`CONTEXT.md`、`TASK_INDEX.md` 和 `TASK_CONTEXT.md`，核实当前任务。新项目可从核实测试入口开始。

```sh
python -B -X utf8 scripts/context_check.py --strict --json
python -B -X utf8 scripts/lifecycle.py brief --budget 1200
python -B -X utf8 scripts/lifecycle.py status --require-contracts
python -B -X utf8 scripts/verify.py --list
```

可将下面这段话交给已获准读取项目的 AI 助手。

> 请依据项目规则，读取当前任务和关联验收条件。先列出实际测试入口、缺失依赖和风险，再给出最小验证方案。只做只读检查，不安装依赖、不连接设备、不部署。最后说明哪些结果有证据、哪些还需验证。

1. **开始前**，检查严格交接是否通过、当前任务是否唯一。摘要截断或材料缺失时展开原文。预算单位是字符，不能直接换算成模型用量。
2. **开发时**，核对项目自己的 `ROADMAP.md`，登记需求、任务及用例。审阅发现的命令后再按[测试配置](专项验证配置.md)执行。`--list` 仅列举入口。生产变更须按[多份审批原件示例](templates/LIFECYCLE.md#多份审批原件)对照独立清单，人工确认材料与授权。
3. **结束时**，在 `docs/verification/` 记录实际结果，更新索引和交接，仅留一个下一步，再跑严格检查。复发问题按[反馈流程](templates/LIFECYCLE.md#把失败转成下一次的防错提示)登记复现、补回归并独立评审。

### 常见问题

| 现象 | 处理 |
| --- | --- |
| 套件基线检查失败 | 核实来源。Git 检出要求 main 与本地 origin/main 一致且交付文件无改动。正式目录要求完整清单及原件。保留手改，换用可信完整副本。 |
| 登记为 absent、partial 或 WARN | 先查[状态表](REGISTRATION.md#先看退出码和状态)。新检出与旧脚本未登记的处理不同，勿复制他人的私有清单。 |
| 严格交接失败 | 按[v6 交接约定](#v6-交接约定)核实阶段、任务编号与索引。缺少发布证据时不能声明已发布。 |
| 没发现测试或必测项未执行 | 在目标项目检查工作目录、模块、依赖和测试选择条件。用真实结果验证，保留失败记录。 |
| 恢复提示快照后文件有改动 | 先另存后续改动，核实作用域和快照号，在副本比对差异。不要直接强制覆盖。 |

## 一、快速接入

在 PowerShell 设置两个变量。$Kit 指向本套件，$Project 指向要接入的项目根目录。把示例项目路径和 Android 包名换成实际值。路径可以包含中文和空格。

```powershell
$Kit = (Resolve-Path -LiteralPath (Read-Host "请输入套件根目录")).Path
$Project = (Resolve-Path -LiteralPath (Read-Host "请输入目标项目目录")).Path
python "$Kit\init_ai_kit.py" --project-root "$Project" --stack android --profile robot --governance strict --ui-profile robot-remote --package org.example.patrol --theme teal --all --backup --dry-run
```

核对计划后仅去掉 `--dry-run` 再执行，记录快照 ID。安装后用 [--registration](REGISTRATION.md) 复核，再按[首个任务](#完成第一个任务)检查交接与测试入口。

`--all` 同时启用交接和 UI 验收。Web 和 Android 项目最多生成 26 个本地技能，其他栈不生成项目级 UI 设计技能。默认 --skill-policy reuse 在需求、评审、测试、运维、影响分析与交接等专项技能中复用用户同名技能。团队仓库如需随项目分发，选择 --skill-policy local 并检查已有同名冲突。缺少技术栈时交互选择，JSON 模式缺省 general。主题默认 zinc，交互模式可按提示选择。已登记项目再次运行沿用配置。`--profile` 可叠加另一种技术栈的规范。切换主栈不会删除旧栈的示例文件。

| 主栈 | 主要规则 |
|---|---|
| general | 边界校验、依赖、工具退出码 |
| web | 请求状态、可访问性、性能与响应式布局 |
| android | MVVM、生命周期、权限、Gradle 和屏幕适配 |
| robot | 指令互斥、时序、失联、仿真与现场验收 |
| backend | 契约、鉴权、幂等、事务和迁移 |
| embedded | 内存、实时性、中断、看门狗与升级恢复 |

`--ui-profile` 默认为 auto，沿用项目设计系统。可选 admin（后台）、consumer（消费应用）、industrial-control（工业控制）、robot-remote（机器人遥控）、dashboard（监控大屏）和 chat（对话）。该参数影响项目规则与验收重点，主题由 `--theme` 单独选择。

`--governance light` 适合小型工具，standard 为默认模式，strict 增加运维、复盘和性能要求。修改已接入项目的模式时用 `init_ai_kit.py` 指定新参数，核对已有 `deploy/config/quality.json`。如已启用多工具同步，请再次运行 `sync_ai_rules.py` 更新对应目标。

其他技术栈只选一条预览，确认目标和差异后再去掉 `--dry-run`。

```powershell
python "$Kit\init_ai_kit.py" --project-root "$Project" --stack web --theme claude --all --backup --dry-run
python "$Kit\init_ai_kit.py" --project-root "$Project" --stack backend --backup --dry-run
python "$Kit\init_ai_kit.py" --project-root "$Project" --stack embedded --profile robot --backup --dry-run
```

升级后请先核对 deploy/config/quality.example.json，按项目需要另存为 quality.json。v4.3 生成的旧制品缺少门禁记录，不能直接升级为生产制品。需要按 v5 流程重新构建。生产站点请提前规划 v4.3 历史备份的恢复办法。升级不自动改写现场配置、迁移历史部署或补签收。

## 专业开发与验证

跨版本升级请阅读 [版本说明](版本说明.md)，配置多模块、专项工具和预检请看 [专项验证配置](专项验证配置.md)。支持 Web 全栈、Android、Android 机器人、后端和嵌入式组合。项目级规则和严格工程技能使用当前配置生成。自定义文档保留，新增的 docs/engineering/PROFILE.md 和 WORKFLOW.md 可独立使用。

升级已有项目时保留原治理模式。须在当前项目重新确认风险、测试入口和 CI 环境，不能由脚本版本推断质量门禁已通过。默认 standard，机器人、工业控制与正式交付可使用 strict。已有质量配置优先于新示例。

## 全生命周期治理

[工程治理与放行手册](templates/deploy/GOVERNANCE.md) 说明风险分级、阶段、审批、证据格式、交付类型和签收。平台配置请看 [部署实施手册](templates/deploy/README_DEPLOY.md)。

- 默认 standard 治理模式，另有 light 和 strict。文档可按项目复杂度生成，生产放行条件独立于模式。
- 依据 L0 至 L4 选择检查。构建默认生产阶段，现场安装默认保护，归档旧制品仅限开发。正式交付必须关联同一清单的部署证据。
- 按 REQ、ADR、TASK、TEST、提交、VERIFY、版本、DEPLOY 和 ACCEPT 查询交付依据。批准和签收需要真实责任人；本地 JSON 记录不能替代企业身份、受保护 CI 或签名系统。
- 支持识别和复用同名技能。`python manage_ai_kit.py --skills --scope both` 可以列出项目和用户技能。

## 二、全局配置与技能

全局安装可选。默认目录为 CODEX_HOME，未设置时使用 ~/.codex。`--codex-home` 可指定隔离目录。先预览目标和冲突，再按需安装。

```powershell
python "$Kit\install_global_codex.py" --dry-run
python "$Kit\install_handover_skill.py" --scope global --dry-run
python "$Kit\install_ui_verify_skill.py" --scope global --dry-run
```

以上预览互相独立，确认组件和范围后逐条去掉 `--dry-run` 执行。后两个安装器也支持 `--scope project --project-root "$Project"`。沿用 v4.1 对这两个安装器的默认值 both，同时处理全局和当前项目。全局安装 UI 技能只写操作说明，项目脚本通过项目安装器或 `init_ai_kit.py --all` 生成。

| 技能 | 操作与交付 |
|---|---|
| $change-impact | 核对变更路径与需求、测试、人工项和未映射范围 |
| $context-check | 检查交接焦点、任务状态、阻塞条件和本地链接 |
| $strict-engineering | 核对边界、增补测试并交付验证结果 |
| $ui-designer | 使用项目主题、组件和布局约束 |
| $ui-verify | 执行渲染、交互和视觉检查 |
| $handover | 维护当前任务、项目决策和下轮提示 |
| $project-audit | 检查工程完整度与风险 |
| $contract-check | 验证接口、消息、字段及新旧客户端兼容性 |
| $hardware-validation | 分层记录仿真、硬件与现场证据 |
| $media-performance | 验证多媒体延迟、资源回收与长时性能 |
| $requirements | 澄清边界和验收条件 |
| $architecture-review | 评审架构、接口兼容和演进成本 |
| $code-review | 独立检查缺陷和回归 |
| $security-review | 检查权限、隐私和软件供应链 |
| $test-plan | 按风险设计测试矩阵 |
| $performance-check | 核对性能基线与预算 |
| $incident-review | 梳理根因、复盘和纠正措施 |
| $operations | 运维目标、备份、恢复和退役 |
| $task-plan | 将任务编号与范围、依赖、验收命令关联 |
| $regression-check | 验证改动及受影响功能 |
| $release-check | 整理发版条件与证据 |
| $release-build | 正式构建、签名复核和归档 |
| $deploy | 生成实施配置，按授权安装、升级和恢复 |
| $deploy-verify | 核对运行状态、文件版本和业务检查 |
| $delivery | 按白名单组织交付材料和离线 ZIP |

技能是代理读取的工作说明。实际调用和工具授权取决于客户端。项目规范在 AGENTS.md，项目事实在 CONTEXT.md，当前进度在 TASK_CONTEXT.md，任务索引在 TASK_INDEX.md。任务详情、接口、架构决策、验证记录和归档分别写入 docs/tasks、protocols、decisions、verification、archive。交接将测试、构建、安装、真机和性能分开记录。请勿写入密钥和真实凭证。

## 三、门禁、CI 和环境体检

生成的 GitHub 工作流用 scripts/ci_check.py --github-event --export-risk 读取平台事件文件。分支更新检查推送前后文件和新增非合并提交，创建分支检查新树和全部可达非合并标题。旧仓库需要提前核对历史。PR 保留三点差异。标签只核对目标提交并继续常规门禁。删除引用不检出。缺少必要端点、历史不完整或检出不匹配会阻断。普通无参检查不验证提交范围。

使用早期 v5.2.4 模板的项目也须[预览升级](版本说明.md)，配套核对 .github/workflows/ci-quality-gate.yml、scripts/ci_check.py 和 .githooks/check.py。

### GitHub PR 必需检查

- 原有 `verify` 检查 push 和 PR。新作业 `pr-required` 只在 PR 运行，用独立的 `ai-kit-pr-verify` 汇总同一次运行的 verify。只有上游明确成功时汇总步骤才通过。每个 PR 运行多一个短作业，不重复构建或安装依赖。
- 选必需检查时，核对实际仓库、GitHub Actions 来源和**完整名称** `ai-kit-pr-verify`。push 跳过的作业可能显示名称表达式原文，不能用子串搜索代替精确匹配。不要绑定 `ai-kit-non-pr`。项目升级不会更改仓库规则。
- 先让目标项目实际产生新检查，再由管理员配置必需项。只要求 PR 检查无法强制 push 通过。需要两项都成功的团队应保留原约束，单独验证 push 要求。当前不支持合并队列事件 `merge_group`。取消、重跑和缺失检查需在目标仓库核实。

在已初始化 Git 的项目根目录执行以下操作。审阅钩子内容后再启用，已有其他挂钩时安装器会保留原设置。

```powershell
Set-Location -LiteralPath $Project
python scripts/install-git-hooks.py
python scripts/verify.py --list
python deploy/quality_gate.py --stage staging --ready
python scripts/verify.py
python "$Kit\doctor_release.py" doctor --strict --json
```

- 钩子通过 sh 选择可用的 Python 3.10+，读取 Git 暂存区中的完整变更文件。提交标题示例 `feat(ui): add device panel`。Python 使用 AST 和注释标记，其他语言做词法过滤，保留 CLI、测试及诊断路径的合理输出。语言检测存在误判和漏判，按项目规范调整 .githooks/check.py。
- scripts/verify.py 识别 npm scripts、Gradle Wrapper、Go、Rust、pytest、CMake 和 colcon。没有可执行检查时返回失败。生成的 GitHub Actions 是起点，请根据锁文件、JDK、SDK、测试变体、ROS 或交叉编译环境核对安装步骤。现有工作流受保护。
- doctor 检查工具、技能、项目文档、实际挂钩文件、依赖目录和 Git 状态。FAIL 返回 1，WARN 默认返回 0，严格模式下 WARN 也返回 1。`--json` 输出 UTF-8 记录数组。体检不替代构建、设备验收或性能测试。

### 选择体检模式

从已核实的套件目录运行 `python -B -X utf8 doctor_release.py doctor --mode kit --strict`。面向已接入项目时增加 `--project-root` 和目标路径。项目与技能的检查均不执行被检查项目中的业务脚本。

| --mode | 核对范围 |
|---|---|
| all | 默认综合检查，沿用用户级技能复用及原环境告警 |
| kit | 当前工具的入口、技能模板、交付范围变更或离线目录清单。候选干净不代表已获准发布 |
| project | 自包含项目、本地技能、钩子、工具、门禁及已有追溯登记。缺少本地技能时不从用户目录补足 |
| global | 用户规则、用户技能与 Codex CLI，可配合 --codex-home 核对隔离目录 |
| ci | 项目文件、Git、工具及集成配置。无需全局技能、本地钩子和 Codex CLI |
| release | 项目和集成配置，允许复用技能。要求 build.json、非空命令数组、项目内产物模式、已提交的追溯登记与一致版本，并检查 Android 预设包名和证书 SHA-256 格式。仍须独立执行正式构建、签名和审批 |

从已接入且可信的项目根目录执行以下只读检查。详细配置见[治理手册](templates/deploy/GOVERNANCE.md)。

```powershell
python -B deploy/quality_gate.py --stage staging --impact
python -B scripts/context_check.py --json
```

旧项目须核实升级预览中新增的 scripts/context_check.py 与两项技能，按本机登记和原模板逐项合并。用户级和项目级升级相互独立。未升级的门禁不认识新的路径配置，禁止将新策略交给旧工具放行。

## 四、主题和真实界面验收

12 套主题可选 zinc、slate、claude、blue、indigo、violet、teal、emerald、green、amber、orange、rose。普通文本的主色与前景组合按 4.5:1 下限校正，其他颜色组合仍需在目标页面验证。

React Web 示例放在 blocks/，依赖项目提供 React、shadcn/ui、Tailwind CSS、lucide-react 及 @/ 导入别名。按项目约定引入 styles/theme-preset.css。变量为 HSL 通道值，Tailwind 4 在 @theme inline 中用 hsl(var(--primary)) 等映射。Android 要把 theme-preset 和 blocks 中的 Kotlin 文件接入实际源码集，核对 Material 3、Compose 图标、预览及包名。示例按钮和数据需要接入真实业务。

Web 验收需要项目可解析 playwright 和 Chromium。缺依赖时先确认项目允许，再运行 `npm install -D playwright` 和 `npx playwright install chromium`。启动本地服务，按实际地址运行。

```powershell
node scripts/ui_audit.mjs http://localhost:3000/
node scripts/ui_audit.mjs http://localhost:3000/ --steps steps.json --out .ui-audit/reference
node scripts/ui_audit.mjs http://localhost:3000/ --steps steps.json --baseline .ui-audit/reference --out .ui-audit/current
```

`steps.json` 示例，选择器按实际页面修改。只在受控测试环境触发写操作。

```json
[
  {"action":"fill","selector":"#displayName","value":"demo"},
  {"action":"click","selector":"button[type=submit]"},
  {"action":"visible","selector":"[role=status]"},
  {"action":"text","selector":"[role=status]","value":"已保存"}
]
```

每次检查 1440×900、768×1024、390×844，分别应用系统配色偏好和根元素 dark 类。报告写入输出目录的 audit-report.json。无步骤时交互标为 not-run。基线逐字节比较 PNG，固定浏览器、字体与数据，动态页面可能误报。通过 --chromium 指定浏览器可执行文件。若应用有独立的主题开关，需确认切换确实生效。请核对六张图及报告，不要将截图、测试数据和日志提交到仓库。

Android 先用 adb devices -l 确认授权设备。默认只拉起已安装的 Activity。仅在获准安装时传 --apk，脚本会执行 adb install -r。

```powershell
python scripts/android_audit.py --serial SERIAL --activity org.example.patrol/.MainActivity --label landscape-dark
```

每次在 .ui-audit 下保存独立的拉起记录、截图、AndroidRuntime 日志和报告，不清空设备日志。需要设备支持 logcat -T。请人工切换并恢复深浅色、横竖屏，检查截图是否为目标页面。日志也可能包含同期其他应用的错误。

## 五、多工具同步

按目标选择同步或清理，分别预览。审核冲突后仅执行选定操作，去掉 `--dry-run` 并保留 `--backup`。

```powershell
python "$Kit\sync_ai_rules.py" --project-root "$Project" --targets all --backup --dry-run
python "$Kit\sync_ai_rules.py" --project-root "$Project" --clean --targets cursor --backup --dry-run
```

默认 Claude Code、Cursor、Trae，all 增加 Windsurf 和 Copilot。Copilot 接收主规则。源文件为 AGENTS.md 和 .agents/skills/*/SKILL.md。技能名请使用 ASCII 字母、数字、短横线或下划线，描述使用单行。清理只处理清单中未手改的目标文件，不递归删除目录。未登记的旧版同步文件默认保留。使用 --force 前务必核对预览。

### 按目标选择技能读取方式

默认保持原格式。希望缩短 Windsurf 入口或 Claude 的命令列表时，先确认工具可读取项目内的技能文件，再针对相应目标预览。下例只改变这两种工具。

```powershell
python "$Kit\sync_ai_rules.py" --project-root "$Project" --targets windsurf claude --skill-mode on-demand --backup --dry-run
python "$Kit\sync_ai_rules.py" --project-root "$Project" --targets windsurf --skill-mode default --backup --dry-run
```

|目标|on-demand 的技能来源|
|---|---|
|Claude Code|保留 .claude/commands/ 下各命令，主文件改为短列表和路线入口|
|Cursor、Trae|保留原分文件，在主规则追加路线位置和命名约定|
|Windsurf、Copilot|从 .agents/skills/ 的实际项目目录读取，主文件提供名称和路径，Windsurf 不再嵌入全部正文|

两种模式都保留完整项目规则。按需模式要求先读适用规范和相关技能，强制检查照常执行。Cursor、Trae 和 Copilot 的入口会变长，收益是能直接定位路线技能。实际加载方式取决于客户端。若工具无法访问目标文件或需要离线单文件，使用默认模式。不要把同步文件长度当作会话费用。

选择保存在本机 .ai-kit/manifest.json 的 config.on_demand_targets 中，后续同步和升级按目标沿用。省略 --skill-mode 时新目标使用原格式。用 --skill-mode default 切回原格式，去掉示例最后一行的 --dry-run 后才写入。--clean 只清除指定目标的同步登记和未手改派生文件，不能与 --skill-mode 同用。还原整次操作见下节的快照恢复。

同步只使用项目技能。缺少 roadmap、正文为空或仅在用户环境复用时查看 WARN，核实 .agents/skills 和对应工具的实际文件，再按需用 --skill-policy local 预览补齐。名称归一化后冲突会阻止写入。手改文件保留并告警，清单中的模式仅代表所选方式，实际内容须另行核对。Windsurf 和 Copilot 按需索引引用自定义目录时，目录名仅可包含文字、数字、下划线、点、空格或短横线。

### 在本地提交后检查团队共享范围

采用按需模式的项目可在维护者工作副本只读核对相应目标。只选已启用按需模式的工具。省略 --targets 时与同步一样选择 Claude Code、Cursor 和 Trae。

```powershell
python "$Kit\sync_ai_rules.py" --project-root "$Project" --targets windsurf claude --check-shared
```

命令在可信 Git 根目录用本机技能重新计算期望输出，对照工作区和同一个本地 HEAD。检查 AGENTS.md、对应主入口及技能文件。Claude、Cursor、Trae 需要各自派生的技能文件，Windsurf 和 Copilot 需要项目内的 .agents/skills 文件。维护者须有完整项目技能。仅暂存、文件被忽略而未入库、缺少必要技能、保留手改导致内容不同或核对期间 HEAD 改变时返回非零。允许 LF 与 CRLF 差异。

检查不会自动添加文件、更新忽略规则、写入项目、连接远端或启动客户端。缺项先查项目忽略策略和技能来源。确认可共享后再决定是否纳入版本控制。不能共享时保留默认方式或另行安排本地接入。个人技能、密钥、私有登记清单和备份不得上传。核对通过只证明本地提交中的选定文件符合预期，不能证明远端、客户端自动发现或实际模型开销。使用其他版本控制工具时单独核对其提交清单。

### 在新检出中核对完整项目资料

团队约定采用完整 v7 治理资料时，从可信套件目录运行下列命令。维护者和接收方都可以对照同一个本地提交，不需要在项目安装套件、共享 .ai-kit 清单或配置某种 AI 工具。

```powershell
python -B "$Kit\sync_ai_rules.py" --project-root "$Project" --check-project --json
```

- 核对七份根文档 AGENTS.md、CONTEXT.md、TASK_INDEX.md、TASK_CONTEXT.md、ARCHITECTURE.md、ROADMAP.md、LIFECYCLE.md，以及 scripts/ 下的 context_check.py、lifecycle.py、portfolio.py。
- 要求工作区和本地 Git HEAD 都有对应常规文件，且这十份文件的暂存区条目与 HEAD 相同。无关文件的暂存状态不影响本检查。工作区资料须为非空 UTF-8 文本，每份不超过 16 MiB，允许 UTF-8 BOM。比较允许整份 LF 与 CRLF 转换，局部换行改动会被拒绝。缺项、仅暂存的新内容、未提交手改或无有效提交时返回非零。按提示核对相对路径、忽略规则和本地提交，先保全手改，再由维护者决定如何修复。
- 命令只读，独立使用。不读取私有登记、不运行项目脚本、不连接远端。不会验证文档语义、脚本来源、技能可用性或项目是否验收。按需工具引用另用 --check-shared。已确认可信的项目再按 LIFECYCLE.md 运行交接和路线检查。
- 旧项目或部分接入项目继续按实际范围核验，无需补空文档。旧版工具无此选项，先用 --help 核对。省略该选项即可继续原流程。

若团队另行审核 IMPROVEMENTS.json，使用 [反馈摘要核对](templates/LIFECYCLE.md#团队交接时核对改进记录) 防止改进记录漏交或被替换。--check-project 只覆盖上述十份资料。两项核对均不会上传资料。

## 六、升级、恢复和卸载

先看[按版本迁移](#按版本迁移)和[项目登记状态诊断](REGISTRATION.md)。维护者可在升级前后核对登记和当前模板。正式 v5.2.4 没有这个选项，请先看管理器 --help。团队新检出目录通常缺少私有清单，不要用该诊断替代项目测试。

- 预览和执行均按最终待写入内容列出 PLAN，每个根目录内同一路径最多一条。没有文件变更时仍需查看 WARN 和 INFO。显式要求备份时，即使没有 PLAN，执行也可以生成快照。
- 管理器单独执行 `--backup` 按当前登记建立完整快照，保留原清单版本、格式和文件字节。预览中的 INFO 显示快照项数。`--upgrade --backup` 则在升级时扩展快照范围。恢复升级请使用**本次升级输出的快照 ID**，单独备份记录的 after 摘要对应备份时的状态。
- 预计写入登记清单时，PLAN 列出 `.ai-kit/manifest.json` 及版本。全局升级检查 AGENTS.md 中“后续项目的工程治理基线”一节，默认版本或目录不一致、声明不明确时报告 WARN，保持用户段落不变。请核对所有告警。清单版本仅表示管理器登记版本，无法证明全部手改已合并或新会话已切换。
- 全局与项目独立维护。使用 `--scope both` 会按顺序处理两个根，分别建立快照。记录两个 ID，按 `--scope global` 和 `--scope project` 分别恢复。

- 接入 v4.1 时用原有技术栈、主题、作用域重新运行对应的 v8.1.0 安装器。仅自动识别已知的原版文件与受管标记区块。自定义文档保留。由套件创建且未修改的初始文档可随版本更新。自定义 AGENTS.md 如有保留提示，请将所需项目规范手动合并。升级后检查旧 CI 和 Git 挂钩。
- 安装和同步按根目录保存 .ai-kit/manifest.json 以及 .ai-kit/backups/时间戳.json。快照含原文件内容，可恢复原件。请限制本机访问，勿上传或导入来源不明的清单。每次实际变更自动备份涉及的文件，--backup 额外保存全部登记文件。预览不写入目标。--force 可覆盖同名冲突文件，不能绕过路径检查。
- 管理器默认项目作用域。全局维护传 --scope global，并沿用相同的 --codex-home。恢复使用输出的快照 ID，不带 .json。快照后又被修改的文件默认拒绝恢复，确认后可配合 --force。恢复与卸载均保留快照目录，不清理其他用户文件、依赖或 Git 历史。

```powershell
python "$Kit\manage_ai_kit.py" --scope project --project-root "$Project" --registration
python "$Kit\manage_ai_kit.py" --scope project --project-root "$Project" --upgrade --backup --dry-run
```

先保全未登记文件和手改。确认计划后，仅移除升级命令的 `--dry-run` 并执行。保存输出中的快照 ID，再运行登记诊断和项目测试。以下命令仅用于需要回退时在隔离副本预览。副本应包含本次升级后的文件和私有快照。

```powershell
$Copy = (Resolve-Path -LiteralPath (Read-Host "隔离项目副本目录") -ErrorAction Stop).Path
$Snapshot = Read-Host "本次升级输出的快照 ID"
python "$Kit\manage_ai_kit.py" --scope project --project-root "$Copy" --restore "$Snapshot" --dry-run
```

核准差异后去掉 `--dry-run` 在副本恢复，与升级前的备份逐文件比较。真实回退需核对最新改动与授权。

卸载前若启用了本套件门禁，在项目根目录执行 `python scripts/install-git-hooks.py --uninstall`，再运行管理器。已有其他 Git 配置不应移除。

```powershell
python "$Kit\manage_ai_kit.py" --project-root "$Project" --uninstall --dry-run
```

确认保留项和备份后，去掉 `--dry-run` 执行卸载。

## 七、本地发版

从已有提交的 Git 项目运行。目标版本需高于现有版本，支持 X.Y.Z。日志按上一个已合入的最高版本标签汇总提交。同步 VERSION、CHANGELOG.md 以及已有的 package.json 和 npm 锁文件。Android versionCode、签名、上传和部署由项目发布流程负责。

```powershell
python "$Kit\doctor_release.py" release --project-root "$Project" --bump patch --tag --dry-run
```

预览不会创建提交和标签。核准版本并获打标授权后才能去掉 `--dry-run`。有追溯登记时先核对目标版本。登记与目标版本不同会阻止 --tag 及其预览。可不带 --tag 生成版本变更，人工同步 trace.json，提交后重新集成、审批并依项目流程打标。

指定版本可用 --version 1.2.3 替换 --bump patch。仅 --dry-run 是预览。无 --tag 时直接修改文件，交由你审阅提交。带 --tag 时要求干净工作区，只在本地提交和打标签，不推送。已接入 v5 项目会对更新版本后的提交运行集成门禁，失败时尝试回退。未接入的目录沿用版本记录工具，仅代表本地元数据操作。暂存区有其他变更、版本重复、解析失败或 Git 出错时返回非零。发版中断后先查看 git status、git log -1、git tag --points-at HEAD 和文件差异。不要同时运行其他修改 Git 状态的工具。

## 八、正式构建、实施与交付

先在已初始化且工作区干净的项目根目录执行计划检查。下面演示已配置好测试、构建和审核的 patrol 项目。--prepare 只生成待审表，完成独立审核后再继续。

```powershell
python deploy/quality_gate.py --stage development
python deploy/quality_gate.py --stage staging --ready
python deploy/quality_gate.py --stage staging --version 1.2.3 --run
python deploy/quality_gate.py --version 1.2.3 --prepare
```

审核人核对集成报告和原始证据，填写待审表，再输入受控渠道确认的编号与摘要。

```powershell
$StageId = Read-Host "集成记录 id"
$StageHash = Read-Host "集成记录 staging_sha256"
python deploy/quality_gate.py --version 1.2.3 --finalize --staging-id $StageId --staging-sha256 $StageHash
```

放行方独立核对定稿结果，再运行生产门禁并预览构建。

```powershell
$Approval = Read-Host "审批定稿 approval_sha256"
python deploy/quality_gate.py --version 1.2.3 --run --approval-sha256 $Approval
python deploy/release_build.py --version 1.2.3 --dry-run
```

确认门禁通过、构建范围及授权后，才执行正式构建。核实实际输出目录后再预览部署。

```powershell
python deploy/release_build.py --version 1.2.3 --approval-sha256 $Approval
$Release = '.ai-output/releases/patrol-1.2.3'
python deploy/deploy.py --env test --release "$Release" --dry-run
```

上述 test 环境须在 deploy/config/deploy.json 内明确配置 stage 为 staging，事先配置服务健康检查。只有掌握部署授权时才执行以下操作。将报告路径替换为本次成功记录。

```powershell
python deploy/deploy.py --env test --release "$Release" --apply --confirm test
python deploy/health_check.py --env test --release "$Release"
python deploy/delivery.py --type customer --release "$Release" --report .ai-output/reports/实际时间戳.json --dry-run
```

正式交付需要手册、验收证据和版本记录。离线包还需要依赖和脱敏示例。预览确认后去掉 --dry-run。生产安装需要独立确认的清单摘要；生产验收后可用 acceptance.py 关联客户签收。详见 [放行手册](templates/deploy/GOVERNANCE.md)。

## 九、验证套件自身

需要排除归档场景时，按下述说明开启浏览器和原生钩子后运行 `python -B -X utf8 tests/run_without_archives.py`，该入口对跳过也返回非零。Node 计数回归使用 Node 22 和 npm 的离线模式。

在 v8.1.0 目录执行 `python -B -X utf8 -m unittest discover -s tests -v`。默认跳过需本机进程的两项集成测试。按需设置以下环境变量后运行全套测试，所有测试仓库和项目位于临时目录。浏览器测试要求 Node 能解析 playwright，必要时设置 NODE_PATH 和 AI_KIT_CHROMIUM。

```powershell
$env:AI_KIT_HOOK_TEST='1'
$env:AI_KIT_BROWSER_TEST='1'
python -B -X utf8 -m unittest discover -s tests -v
```

## 按版本迁移

## 稳定版提醒与下载

项目安装本版后，支持读取项目规则的编码助手在任务开始时检查。没有后台进程或定时推送。已接入旧版的项目需先按[升级与恢复](#六升级恢复和卸载)预览、备份、获准后升级。保留自定义 AGENTS.md 或 strict-engineering 技能时，人工合并任务启动规则和技能中的授权步骤，避免重复检查。未安装也可从受信新版套件运行 `python -I -B templates/kit_updates.py --project-root PROJECT status` 及下列动作，目标须已有完整项目登记。

1. 先从与项目配套的受信套件运行 `python -B manage_ai_kit.py --project-root PROJECT --registration --require-updates`。确认 PASS，单独检查为 16/16。异常时保留同名文件，停止使用项目脚本。以下操作在项目根目录进行。
2. 运行 `python -I -B scripts/kit_updates.py status`。首次返回 opt-in，不访问网络。只在用户同意本项目检查后，将 status 换成 enable，再运行 status。明确拒绝或随时停用用 disable，保留已经下载的文件。设置 AI_KIT_OFFLINE=1 暂停，CI 和 GitHub Actions 自动跳过。禁止联网时不启动检查。
3. 已启用后六小时内复用成功结果。要立即核对，用 check。只匿名访问 api.github.com 和 raw.githubusercontent.com 的 [官方仓库](https://github.com/j3com/AegisFlowAIKiT)，不带项目路径、源码或凭据。固定 main 提交核对正式登记、发布报告及清单。候选未归档、超时或校验失败时报告 unverified，继续原编码任务，稍后重试。依照系统 HTTPS 代理设置，可使用不带凭据的本机回环 HTTP CONNECT 隧道，仍验证 GitHub 原主机证书。其他代理配置不支持，遵循组织网络策略。校验依赖官方仓库和 HTTPS 的可信性，不能替代独立签名。
4. available 时在**当前任务窗口**展示当前版、目标版、来源、固定提交、清单 SHA-256 和写入范围。例如“项目 v7.5.0，官方稳定版 v7.6.0。是否只下载该版本到本项目私有缓存？”同时展示实际提交与摘要。只有用户明确同意后，助手立即执行 `python -I -B scripts/kit_updates.py fetch --approve X.Y.Z --ticket TICKET`，填入刚展示的版本号与本次返回的票据。未回复、拒绝、上次同意检查或其他窗口的回复均不授权下载。票据限本地项目、本次检查、30 分钟内一次使用，重新检查会替换。票据用于防串单，聊天授权由当前助手核实。目标变化、过期或中断要重新检查和询问。
5. downloaded 或 verified 表示归档原件和清单已核对。缓存为 `.ai-kit/updates/AegisFlowAIKiT-vX.Y.Z`。再次 status 时，完整副本返回 cached，无需重复下载。不得提交缓存或执行下载内容。手改冲突、异常状态或遗留 .busy 时，确认无并发进程，独立备份并移走冲突目录，再从 opt-in 开始。卸载、快照恢复不会代管下载缓存。后续项目升级、全局切换分别核对备份、恢复条件和授权。

## v8.1.0 迭代范围核对

在可信 Git 工作树可显式运行 [cycle --check-git](templates/LIFECYCLE.md#可选的-git-范围核对)。先核对完整路径，再决定是否复读。漏列时停止并补齐清单，删除和改名转人工核对。多条反馈先看 comparison_start。复读复用末次指纹核对，减少一次可选资料读取。完整测试仍须执行。

从 v8.0.0 升级沿用下节的备份、预览与登记流程。在副本确认 scripts/lifecycle.py 与 scripts/portfolio.py 同版且帮助列出 --check-git。保留手改，登记异常先停。升级后重建开工快照。旧版、SVN 和手工清单继续用原命令，不能据此认定 Git 范围核对通过。回退时在副本恢复原快照与手改，重验旧版登记和完整门禁。

## v8.0.0 项目迭代

使用 [cycle 操作示例](templates/LIFECYCLE.md#项目迭代)把任务自评、项目风险和复验结合起来。新项目由路线技能在开工、修订后和验收时按实际变更调用。它在当前任务窗口给出建议，不启动后台服务。第一次读全，低风险且同一会话证据不变时才推迟可选材料。用户决定方案，人工确认真实证据及审核人。

旧项目保留 v7 的 brief、advise、evolve、read-plan 和 check。先独立备份手改、反馈、回执和任务卡，在可信 v8 目录执行下列预览。将 PROJECT 换成实际项目的绝对路径。

~~~sh
python -B manage_ai_kit.py --scope project --project-root PROJECT --upgrade --backup --dry-run
python -B manage_ai_kit.py --scope project --project-root PROJECT --registration --require-evolution --json
~~~

首条核对实际影响，经允许后才移除 --dry-run。记录升级快照，再执行第二条确认增强登记完整。检查脚本、LIFECYCLE.md 及 roadmap 技能是否保留手改。部分升级、登记失败、旧工具不识别 cycle 或已有任务缺运行依据时，暂停新流程，按原版完整阅读和验证。禁止将历史成功记录补写成新证据。回退先保护后续改动，在副本按[恢复步骤](#六升级恢复和卸载)还原快照，复核旧版登记、任务和资料。项目升级与全局切换分别授权。

## v7.8.1 更新提示

当官方登记符合候选格式且缺少 `published` 时，助手提示“未见正式发布依据，继续当前任务，稍后复查。”仅凭这份登记无法确定原因。本次检查未能确认可下载的新版本。继续处理项目任务，稍后按授权运行 `status` 或 `check`。超时、登记异常、报告或清单不一致仍显示通用提示。

旧助手统一显示通用提示。新旧失败回执都只含 `status` 和 `hint`，状态为 `unverified`，退出码为 2。请按状态处理，避免匹配提示文字。缺依据时仍只读取 main 和该提交的登记，不增加请求，不缓存为成功。六小时复用与逐次下载授权保持原样。

按[升级与恢复](#六升级恢复和卸载)在副本预览项目升级，另存手改文件，获准后带 `--backup` 升级。用 `--scope project --registration --require-updates` 核对 16 项登记。若保留了自改的 `scripts/kit_updates.py`，先人工核对差异及登记，核验前不要执行。回退时用升级快照恢复，复核原版登记。快照后有新手改时先另存，禁止强行覆盖。无需迁移缓存、启用联网或更改全局设置。

## v7.8.0 任务自评

在已核实脚本的项目根目录运行 `python -B scripts/lifecycle.py brief` 开工，验收时运行同一脚本的 `check`、`status` 和既定验证命令。项目规则与路线技能引导代理执行，未运行入口时没有后台观察。check、status 拒绝输入时保留原两字段失败回执，建议另送标准错误。顶层 verify.py 失败或缺测时会在标准错误提示下一步，原退出码和测试计数仍有效。

看到 advice 时先看问题与证据。可回复“选首选，只在副本复现并补回归”“选备选，先隔离风险并复核”或“暂缓，保留阻塞”。选择不授权额外联网、生产写入或跨项目操作。建议本身不会改代码、登记反馈或批准发布。确认后把脱敏反馈关联到 TEST，复测后由独立人员审核。再次发生时另记运行和前次反馈。

需要更多项时运行 `python -B scripts/lifecycle.py advise --budget 1200`。变更范围、可选的既有安全或依赖告警接入与翻页见[运行协议](templates/LIFECYCLE.md#任务自评)。旧项目无需新增报告。无报告不代表安全，工具不扫描系统，不调用模型。

升级前先独立备份手改及未登记文件。按[升级与恢复](#六升级恢复和卸载)用新套件预览并带备份升级，在副本验证恢复。核对 --registration 及 --registration --require-evolution，查看 lifecycle.py、verify.py、交接助手、项目规则和 roadmap 技能是否与模板配套。保留手改，未登记或不匹配先人工比对，不运行未知脚本。丢弃旧摘要和翻页指纹。verify.py 更新会改变治理声明，遇 basis_changed 先暂停旧实践并按原样本重评。回退时用升级前快照恢复副本，独立恢复自管资料并用原版重新核对登记与验收。

## v7.7.1 路径兼容

交接证据按所在系统的路径规则校验。例如 Linux 可以使用 `CON.md` 作为发布证据，Windows 会拒绝这个文件名。跨平台交接建议用 `release-01.md`。离线交付目录和产品标识在各平台都检查 Windows 保留名，逐段拒绝 `docs/AUX/guide.md` 等路径，支持 `说明/指南.md`。本次兼容修订不要求重命名已有资料。

1. 依照[升级与恢复](#六升级恢复和卸载)从受信套件预览并备份。重点检查 `scripts/context_check.py` 和 `deploy/kit_core.py`。如有手改或同名冲突，先比对差异并人工合并，保留原件。
2. 升级后执行 `python -B manage_ai_kit.py --project-root PROJECT --registration`，确认完整项目汇总为 PASS 15/15。登记只列差异，完全匹配的脚本不会单独显示。确认两份脚本没有异常明细。已启用文档的项目另加 `--require-docs`，核对 PASS 25/25。登记数量齐全时仍需处理 WARN 和 FAIL。回到项目运行 `python -B -W error::DeprecationWarning scripts/context_check.py --strict --json`，确认合法证据通过，再复验交付目录。若生成器或清单摘要已变，重新构建、审核受影响的分册。保留已冻结的历史包。
3. 如校验失败，暂停交付。按本次升级快照先在副本预览并恢复，核对手改与项目自管内容。旧工具在启用严格警告时可能中断，回退应使用已验证的旧环境。原命令、目录和清单格式不变。

## v7.7.0 产品交付文档

首次生成分册会结合主栈、附加栈和设备角色给出草稿提示。Web 核对权限和交易，后端核对幂等和迁移，Android 分开模拟器与真机，机器人分列命令、应答、读回、物理结果，嵌入式核对板型和断电恢复。light 生成合册，存量正文和用户手改保持原样。提示不能替代实际证据。

在受信套件登记检查通过后，运行 `python -B scripts/documents/main.py tools --json` 静态清点文件。必需工具缺失会以 DOC_TOOL_REQUIRED 和退出码 3 中止。清点不执行部署工具，也不证明其内容正确。open --launch 只在显式请求时尝试打开已验读的本地首页。查看 launch_status，预览、CI、无桌面或浏览器不可用时保留首页路径，不能算已启动。

需要给不同读者交付分册时显式启用。文档规格与技术栈、治理等级互相独立。旧项目默认不启用。以下命令供获准版本使用，候选只在隔离测试副本运行。

### 1. 预览和登记

在受信套件目录先按[日常盘点](#4-日常变更时定位章节)核实存量，再选一条预览。先单独备份项目正文、审批原件和历史资料。已有 deliverables、同名入口、目录文件或手改交付工具时先停，核实所有权和迁移范围。不要删原件或强制接管。

```text
python -B -X utf8 init_ai_kit.py --project-root ./sample --stack web --docs-profile standard --backup --dry-run
python -B -X utf8 manage_ai_kit.py --project-root ./sample --upgrade --docs-profile standard --backup --dry-run
```

确认预览后去掉 --dry-run，在副本应用，然后执行[文档登记检查](REGISTRATION.md#v770-文档检查)。light 建一册快速入门。standard 建七册，覆盖产品、架构、操作、开发、运维、验收和发布。strict 另要求有效分册有需求及测试编号，复核记录含影响和恢复说明。明确选择后，后续升级沿用原规格。

### 2. 维护资料和建立离线索引

打开项目的 docs/engineering/delivery-docs.json，核实产品与构建清单一致，设置文档版次 edition。正文和资源放在 deliverables 的 01 至 07 分册内。使用项目根相对路径、正斜线和 UTF-8。删除初稿的 [待编写] 标记并写入实际内容。以下是目录中一个分册的示例。

```json
{
  "id": "DOC-03", "title": "操作与恢复", "ownerRole": "培训负责人",
  "readers": ["操作员", "培训讲师"], "classification": "customer",
  "source": "deliverables/03_用户使用手册/README.md",
  "assets": ["deliverables/03_用户使用手册/assets/操作.png"],
  "chapters": ["恢复连接"], "requirements": ["REQ-1"], "tests": ["TEST-1"],
  "applicability": "required"
}
```

chapters 是本册标题生成的锚点，字母小写，空白转连字符，删除其余标点。使用标题、段落、围栏代码块、相对链接和本册已登记的 PNG 或 JPEG。正文示例如下，引用的图片须实际存在。

```markdown
## 恢复连接

![操作](assets/操作.png)

[恢复连接](#恢复连接)
```

Markdown 子集不支持表格、原始 HTML、引用式链接和网络资源。单文件上限 4 MiB，当前受众源和资源合计 64 MiB。图片只做格式标识检查，须另审截图、隐私和元数据。

required 和 optional 在适用时都核对原件。明确不适用填 na 并补 reason、confirmedBy。customer 只含客户资料，internal 含内部和客户资料，restricted 可见全部。除内部核对外只接受 customer 受众。越权引用直接停止，请修正文案，禁止自动扩大受众。读者标签用于检索，文件访问仍须项目自行授权。

切到项目根目录，使用实际构建返回的 release 目录替换 RELEASE_DIR。以下演示内部资料。Windows 也可用 Build-Docs.cmd、Check-Docs.cmd 和 Build-Delivery.cmd，分别代替到 build、check 和 archive 为止的命令前缀。

```text
python -B -X utf8 scripts/documents/main.py build --release RELEASE_DIR --type internal --audience internal
python -B -X utf8 scripts/documents/main.py check --release RELEASE_DIR --type internal --audience internal
python -B -X utf8 scripts/documents/main.py archive --release RELEASE_DIR --type internal --audience internal --dry-run
```

打开返回目录的 README.html 做离线验读，按岗位、章节、需求或测试编号筛选。build --dry-run 只计算，check 只核对。对照清单检查实际章节、编号、读者、图示、附件许可和脱敏，工具不能证明内容准确或测试已执行。

### 3. 复核和冻结

归档预览会调用原有交付器。五类附件仍使用 deploy/config/delivery.json，单独放在经批准的项目相对目录，例如 approved/。禁止引用 docs、deploy、deliverables 或缓存目录。分册不能抵扣正式必需材料。交付人员须有权在本机核对目录中未选分册和图片的原件摘要。仍适用的资料缺失时停止归档，未选资料的单项摘要不随包分发。附件与制品均检查未选原件的相同字节、项目目录声明及生成中心标识。重写过的文字、截图和二进制内部内容须人工复核。demo 需 staging 和 manuals。customer、offline、upgrade 需 production、manuals、evidence、changes 和 --report 指定的部署证明。upgrade 加 examples，offline 加 examples 与 dependencies。按同一类型、受众、配置和部署证明完整执行上面三步。

审阅者独立核对预览 projection 和原件，将 documents_sha256、decision（仅 APPROVED 放行）、reviewer、date（YYYY-MM-DD，不晚于当前 UTC 日期）写入 docs/review.json。strict 另填 impact、recovery。通过受控渠道取得该文件原始字节的 SHA-256 替换 REVIEW_SHA。工具只校验格式与绑定，审批身份和时钟由项目核实。不要用脚本自批。

```text
python -B -X utf8 scripts/documents/main.py archive --release RELEASE_DIR --type internal --audience internal --review docs/review.json --review-sha256 REVIEW_SHA
```

目录冻结在 deliverables/08_交付归档/软件版本/构建清单摘要/文档版次/受众/交付类型。相同内容只验旧件。资料、工具或复核变化需新文档版次、重新编制与审阅。并发占用时停止，残留锁须确认无写入者后人工处置。不要将内部与受限资料、归档或复核证据提交至公开仓库。

接收方先从可信渠道核实工具和整包清单，文档包必须同时提供独立取得的 documents_sha256 和 sums_sha256。请勿从待验目录自行生成预期摘要。清单逐行比对，允许平台排序差异，重复行仍会失败。早期候选 56dfb55 的演练结果保留，使用修订工具重新编制时选新版次并重新审阅，切勿覆盖旧目录。普通交付沿用旧命令。在目录根执行以下命令，再打开 06_使用说明书/交付中心/README.html。通过仅表示目录核验成功，部署、服务与客户签收分别验收。

```text
python -B -X utf8 03_一键部署工具/verify_package.py --docs-sha256 DOC_SHA --sums-sha256 SUMS_SHA
```

卸载保留项目目录声明、正文与归档。回退先暂停交付，在副本按逆序恢复工具快照，核对独立资料备份。首次创建的未改初稿可随首次快照恢复撤销，后续手改须人工合并。旧工具无法承担新增核验。无独立资料备份、来源不明或恢复冲突时保留双方并停止。

### 4. 日常变更时定位章节

先在受信套件目录运行以下盘点。它只核对约定入口、目录占用和本机登记，不导入目标项目代码。无登记时也能运行。INFO 表示已列出当前状态，WARN 表示有冲突或缺项，两者的退出码都是 0。先读 conflicts 与 missing，逐项核实归属，切勿依据退出码直接接管。

```text
python -B -X utf8 manage_ai_kit.py --project-root ./sample --audit-docs --json
```

显式启用文档后，项目按需提供 $doc-plan 规划分册与责任、$doc-maintain 分析变更、$doc-check 检查交付资料。共享技能重名、空正文和本地手改须复核。跨机器同步前，用原配置加 --skill-policy local --dry-run 预览，确认后再同步。共享技能正文不会因复用自动分发。旧项目未启用文档时不增加这些技能。

**举例**　分批金额规则调整后，既要修改操作说明，也需核对设计、开发参考、回归、已知问题与现场用例。先为每个受影响章节在目录中登记实际锚点、需求和测试。假设已在上文 DOC-03 的 chapters 和正文中加入“分批金额核对”，并登记了 REQ-81 与 TEST-81。请按项目替换 product、edition、路径、章节与编号。每条关联单独写一项，允许同一变更命中多册。

可选文件 docs/engineering/document-impact.json 由项目自行维护，不修改原目录 v1。

```json
{
  "schemaVersion": 1, "product": "demo", "edition": "1.0",
  "rules": [
    {"path":"src/amount.py","document":"DOC-03","chapter":"分批金额核对","requirement":"REQ-81","test":"TEST-81"}
  ]
}
```

将经核对的变更写入 docs/engineering/doc-changes.json。按项目根相对路径精确匹配，使用正斜线，区分大小写，无通配符。重命名时列出新旧路径。删除项仍可填入。工具只读取这份清单，不会运行列出的代码或自行推断差异范围。

```json
{"files":["src/amount.py","api/new.py"]}
```

从项目根运行下列命令。Windows 的 Audit-Docs.cmd 和 Open-Docs.cmd 可分别替代到 audit 和 open 为止的命令前缀。

```text
python -B -X utf8 scripts/documents/main.py audit --audience internal
python -B -X utf8 scripts/documents/main.py audit --audience internal --changes docs/engineering/doc-changes.json
python -B -X utf8 scripts/documents/main.py open --release RELEASE_DIR --type internal --audience internal --dry-run
```

- audit 按指定受众核对分册、资源、章节和链接。有私有登记时另比对本机工具归属与摘要。没有登记时 ownership 为 unknown，须先核实共享来源。无技能的 CI 可直接运行脚本。检查通过仍需按构建运行 check，测试、授权与现场验收另计。
- 加 --changes 时，affected 中 change 为输入序号，从 1 开始。mapping 指向章节，source 表示命中分册原文或资源。例中第二项未映射，unmapped 为 [2]，状态 REVIEW，需补充映射或人工解释。缺少映射时不推断无影响。客户报告只列允许的分册和关联，不回显变更路径。报告仍按内部材料管理。
- open 只验读与构建、类型和受众匹配的本地首页。默认返回路径，缺失时先执行 build 和 check。仅 --launch 请求打开浏览器。预览和 CI 不启动应用，无桌面或未能启动时查看 home 和 opened。请勿在未授权的共享设备上打开内部或受限资料。
- 两个脚本动作成功返回 0，REVIEW、FAIL 返回 1，参数用法错误返回 2。PLAN 仅表示已生成计划。遇到草稿、失效章节、工具变化或输入错误时修正原件再查。未验证项不得标记为完成。

**从早期候选升级**　先备份自管资料和工具登记。已有同名脚本、两份 JSON 或手改时先盘点，保留原件，明确归属后再在副本预览并升级。两份文件仅供项目内部使用，不要公开。归档时须获准比对两份原件指纹，附件及制品不得夹带原样副本，改写内容仍须人工复核。新入口会改变生成器摘要，需另选版次编制并重新审阅。回退时逆序恢复工具快照，自管资料按独立备份核验，勿让旧工具承担新增检查。

### 5. 已有合规分册的原地登记

只在受控、完整的项目副本操作。先按上节盘点，暂停编辑、构建和同步，独立备份整个项目并核对备份访问权限。须有权查看全部受众和备份原件。以下命令从受信套件目录运行，示例根为 ./sample。旧版先单独预演普通项目升级，核实手改和恢复后再升级到同一套件版本。未登记先核实来源。已经启用文档的版本走原有升级流程。新建初稿用第 1 节。

1. 仅接收完整登记、尚未启用文档的项目。准备 v1 目录、适用的正文与图片，产品与 deploy/config/build.json 一致，缺配置时核对 build.example.json。当前范围要求每个受众都有适用内容。不接受 na、已有私有映射或变更单、未知原件、缺页、别名、链接文件或手改工具。不要通过删除资料、放宽权限或改分类强行通过。
2. 生成本地计划，核对 product、edition、policy、groups、originals、references、tools、targets、gates 和 restore。报告含敏感路径与引用，严禁作为客户资料。计划逐个核验客户、内部、受限三个视角。每份原件最多 4 MiB，正文及图片合计最多 64 MiB。分册目录最多 4000 项，目录层数受限。历史与派生只标记边界，不展开内容。未分类或缺失时停止。
3. 单独保存并审批计划中的 sha256。将下文 PLAN_SHA256 整体替换为独立保留的 64 位值。在同一项目路径预览，批准后仅去掉 apply 命令末尾的 --dry-run 执行。升级工具或更换副本后重新计划。摘要用于发现变化，不能代替授权。

```text
python -B -X utf8 manage_ai_kit.py --project-root ./sample --docs-migration plan --docs-audience restricted --json
python -B -X utf8 manage_ai_kit.py --project-root ./sample --docs-migration apply --docs-audience restricted --plan-sha256 PLAN_SHA256 --dry-run
python -B -X utf8 manage_ai_kit.py --project-root ./sample --registration --require-docs --json
```

执行后再跑最后一行，逐项核对告警，再按第 4 节复验读者视角。只增加八个文档工具，更新受管 delivery.py 和本机登记。不改 AGENTS.md、技能、CI、分册或历史证据。需要同步技能时另行预演普通升级，先结束本次恢复窗口。工具变化后重新编制并审阅，旧版审批不能沿用。

**恢复**　在同一副本、同版套件下使用原批准摘要。执行或恢复中断时先停止其他进程并保全现场。核实 .ai-kit/doc-migrations/摘要/ 下的 tools.json、originals.json 和各写入凭据。两份备份按原始字节分别保存受影响工具及登记、项目目录及原件，内容未加密，须另行离线保管。备份目录与迁移报告不可提交或随包交付。

```text
python -B -X utf8 manage_ai_kit.py --project-root ./sample --docs-migration restore --docs-audience restricted --plan-sha256 PLAN_SHA256 --dry-run
```

预览并经批准后去掉 --dry-run。恢复按逆序还原工具和登记，逐项重验正文、权限及引用。后续手改、工具身份变化、依据不完整或权限不匹配时停止，保留双方。正文始终原地保留，损坏时从独立备份人工比对恢复。禁止使用 --force。已成功恢复可重复核对。保留的备份会阻止用相同摘要再次登记。若两份备份未能成对生成，工具尚未开始写入，保留临时目录并核实后重试。

仅适用本地、权限相容且独占的副本。Windows 核验读写位、所有者、组及 DACL，其他平台要求支持扩展属性检查并拒绝现有扩展属性。PLAN 或预览成功不保证目标盘具备写入空间、权限继承或原子替换能力。发生 FAIL 时按失败阶段核查，禁止跳过校验。协作锁不防外部强制写入。未覆盖任意断电、网络共享、恶意并发或改写后的敏感内容识别。

## v7.6.0 站点签收迁移

旧命令继续核对日期格式和日历有效性，已有签收不改判。需要排除未来日期的项目须在签收命令显式提供 `--require-site-clock SITE`、`--site-clock FILE` 和 `--site-clock-sha256 SHA256`。治理等级 strict 不会自动打开这项核验。

1. 先独立备份签收、部署和自管脚本。按[升级与恢复](#六升级恢复和卸载)预览，再经批准带快照升级。一起核对 deploy/acceptance.py、quality_gate.py、kit_core.py 和 risk.py。不要从不同版本拼装脚本或覆盖手改。
2. 在可信套件目录执行[签收登记检查](REGISTRATION.md#v760-签收检查)，要求 PASS 和 16/16。未登记、手改、脚本不配套或旧版不识别参数时停止，保留原件，独立复核差异。交付副本同样须核对工具来源与清单。
3. 按[时间回执与命令](templates/deploy/GOVERNANCE.md#严格站点日期核验)核实授权、站点和原件，再预览。摘要须由独立渠道提供。没有可信时钟或有效审批时保留待核验，不得省略参数重试放行。演练和 PLAN 都不能当作客户验收。
4. 回退前保全新增记录及快照外资料，在隔离副本恢复升级前快照并核对摘要。旧工具无法证明日期上界，需暂停自动签收并由授权人员复核。保留原时间回执，不改写历史。

## v7.5.0 项目改进迁移

配对计量新增 metrics --require-cohort 与 reconcile --input audit.json。详见[分组和对账示例](templates/LIFECYCLE.md#计量分组与回执对账)。旧批次可继续使用默认 metrics，不补造历史精度或分组。先备份 scripts/lifecycle.py、LIFECYCLE.md、登记清单及自定义技能，在副本预览升级并比对手改。运行 --registration 核对脚本及 --help 核对选项。旧工具不识别时停止，手改冲突先人工合并。恢复时使用原快照及独立备份，保留原始回执。

每次开始任务和复盘时运行 `python -B scripts/lifecycle.py evolve`，先看建议处理的用例和风险下限，再按[项目改进循环](templates/LIFECYCLE.md#项目改进循环)对照正反例。技术来源默认离线，仅经授权才检查指定站点。没有试验和独立审查时，建议不能作为采纳依据。

从正式 v7.4.1 升级时，同时执行下方回执迁移。先按第六节预览，在副本备份升级，保留定制内容。检查 scripts/lifecycle.py、deploy/risk.py、路线技能和项目指引，再单独比对新增的 scripts/evolution.py、scripts/frontier.py 与 templates 同名文件。启用前从可信套件执行[增强登记检查](REGISTRATION.md#v750-项目改进检查) `python -B manage_ai_kit.py --registration --require-evolution --project-root /absolute/path/to/project --json`，核实 PASS 和 17/17。默认 15 项不覆盖新增助手。未登记或不匹配时先停。核实后运行 evolve 及 `python -B scripts/frontier.py --list`，按原项目跑门禁。旧项目缺少可选台账也可使用。命令缺失、版本混用或证据异常时停止复用，按第六节恢复快照。单独备份并保留项目自管的经验、决策与试验文件。

启用前确认 scripts/lifecycle.py、scripts/portfolio.py 和 scripts/evolution.py 同批更新。evolve、claims 报 review_upgrade_required 时停止，按副本核对三份脚本和登记，手改保留后再合并。整套旧版无法识别新约束，勿用旧版验证新记录。对已存在的联合署名和不可见符号先在副本检查。原始记录不改写，冲突时暂停复用，留存原件、人工复审后按项目变更流程迁移。

项目可自管根目录 EVOLUTION_INPUTS.json，详见[辅助文件](templates/LIFECYCLE.md#绑定影响实践的辅助文件)。先将关键辅助实现、规则及试验资料纳入项目自己的备份，再按 TEST 逐项核对 input_count 和 basis。未启用时无须建空文件。升级或回退不自动接管该清单。依据变化后重新对照并取得独立复核，保留原有决定。

先[区分决定和依据](templates/LIFECYCLE.md#把决定和实践依据分开)。根目录 EVOLUTION.json 及同一文件的别名不能作为实践输入。旧候选可能接受这样的草稿，追加决定后却立即失效。遇到 ledger_dependency 应保留历史，纠正映射或按原前驱独立复核撤回。回退时还原配套工具与项目自管资料，人工排查同类循环。根目录未映射的邻项仍需完整核对。

已有 v7.5.0 早期候选也要预览同版本升级。核对 deploy/config/governance.json 中的主栈、可选 profile 与 roles。早期声明无法还原全部叠加栈，先向维护者确认配置，团队只共享已审核的声明，保留各自的本机登记。手改文件须单独比对并按项目流程合并。缺少原始依据时停止复用。

对照 policy_source 和开发门禁。quality.json 不是常规文件时采用 quality.example.json，治理降级时按 review_policy 核实。生效配置和读取依据变化时，先重新评估旧实践。技术来源回执可用 source_reports 在项目内离线交接，见[示例与时效](templates/LIFECYCLE.md#评估来源与时效)。手工观察和登记异常同样会提示其他任务。按需用 [source_review](templates/LIFECYCLE.md#按项目安排来源复核) 核对到期日和受影响数量。有 review_task 时按当前路线切换核对范围，保留本次全部变化和观测，缺少 basis 时不要生成采纳草稿。

成套更新 scripts/context_check.py、scripts/evolution.py 和 scripts/lifecycle.py。出现 handoff_upgrade_required 时停止并复核登记，不能用早期候选的检查器补位。按[跨任务复核与风险下限](templates/LIFECYCLE.md#跨任务复核与风险下限)核对大小写变体、邻项与提案目标。遇到 unindexed_task，先核实原始任务、当前路线和索引。回退旧版时手工核对这些范围，跨任务仍须完整验证。

需要跨会话保留观察时，按[项目回执登记步骤](templates/LIFECYCLE.md#跨会话保留来源回执)在 FRONTIER.json 绑定已核对的本地回执。登记的回执必须是独立的项目内普通文件，禁止软硬链接。新旧格式可按来源混用。用 evolve 核对 pinned_checks、临时 source_checks 及相关实践的处理原因。未启用时无额外输出。升级前备份登记、来源回执和决定链，核对副本与手改。手改过的 LIFECYCLE.md 会保留，升级日志可能不单列。运行增强登记检查，按 WARN 对照新旧指引，手工合并需要的部分。关键脚本不一致显示 FAIL 时先停用。早期候选读取新对象可能报 TypeError。回退时还原配套脚本和旧格式登记，保留每份回执，恢复逐次传入并人工核对。未经复核不得清除异常。

旧候选不识别 source_review 时可能返回 evolution_request，默认用法也可能漏报其他任务。核对增强登记 17/17、实际脚本和来源提交，不可只看版本号。回退时使用升级前的工具和原有输入，不向旧命令传递新增字段。保留完整决定链，手工逐项核实来源和时效。

## v7.4.2 回执校验迁移

1. 保留历史原件。build 至 operate 五个阶段可省略 purpose 和 result。显式填写时分别限 completed 和 PASS。遇到 stage_receipt 时停止放行，把计划与失败记录另存，核实真实结果后重新出具。退役、风险和纠正沿用原规则。
2. 从原始文本核查 AI_KIT_TEST_RESULT 和签收 --record。每层 JSON 对象内字段名必须唯一，同值也会拒绝。请修正生成器后重出，勿先转字典覆盖冲突。签收 PASS 与 NOT PASS、NOT OK、PASS=0、验收不通过或 ERROR 等证据矛盾时拒绝保存。旧命令只校验日历格式，人工复核站点日期。需要自动核验日期上界时见[站点签收迁移](#v760-站点签收迁移)。
3. npm 的 previous 应从可信旧提交独立取出。与 lock 同路径或互为硬链接会报 dependency_baseline。独立副本即使内容相同也需核对来源。
4. 按[升级与恢复](#六升级恢复和卸载)先预演再备份。逐项比对 scripts/lifecycle.py、scripts/portfolio.py、deploy/kit_core.py、deploy/test_counts.py 和 deploy/acceptance.py 及其对应模板。保留手改，人工合并后在副本复跑正反例。登记 15/15 不覆盖 acceptance.py，旧脚本可能误放行，不能仅凭版本号或 --require-contracts 判定已升级。
5. 失败时暂停审批，保留原始资料及自定义文件，在副本恢复升级前快照并核对摘要。恢复旧工具不会补上新校验，需继续人工核查。历史签收不会自动重判。

## v7.4.1 计时口径迁移

机器运行时间和人员投入分文件记录。新批次在 JSON 顶层填写 `"time_basis": "machine"` 或 `"time_basis": "human"`。任务和观测可继承，显式标注必须一致。见[完整示例和错误说明](templates/LIFECYCLE.md#计时口径)。保存示例为 study.json，在项目根执行以下命令。维护仓库用 templates 替换 scripts。

```sh
python -B scripts/lifecycle.py study --input study.json --require-time-basis --require-elapsed-ms
python -B scripts/lifecycle.py metrics --input study.json --require-time-basis --require-elapsed-ms
```

两条命令都保留口径。含失败或单侧记录时先用 study，metrics 仅核对双方成功的配对。只记录分钟时省略毫秒开关。完全无标注的旧批次沿用原命令，结果不含口径。旧记录曾自行使用同名字段时，先保留原件，逐条查证并分批转换。无法确认的记录单列待核，不补猜测值。

按[升级与恢复](#六升级恢复和卸载)先备份和预览，成套升级脚本、路线技能与文档。有手改先核对登记并合并差异。旧脚本会忽略新字段，遇到未知开关应停止并核对版本。回退时保留新数据，在副本恢复旧快照，仅复算兼容的旧输入。

## v7.4.0 计量和读取计划迁移

旧批次无需补值。记录短任务时，每个已执行的观测点保留原 minutes，并增加非负整数 elapsed_ms。确认两侧计时范围一致。未执行的一整侧仍用 null，执行失败保留 passed=false 和实际成本。可在项目根运行下列命令，维护仓库将 scripts 换为 templates。

```sh
python -B scripts/lifecycle.py study --input study.json --require-elapsed-ms
python -B scripts/lifecycle.py read-plan --input read.json --budget 1200
```

旧脚本可能忽略毫秒。需要精细统计时保留开关，遇到未知参数先核对脚本版本。升级前备份并预览，按登记提示核对手改，成套更新 lifecycle.py、context_check.py、路线技能与文档，首次完整读取。回退时先保留原始毫秒数据和当前修改，在副本恢复原快照。旧版仅用于兼容旧批次。勿删开关后把整数分钟解释为精细耗时。

读取计划返回首个决定原因 reason 及可选和推迟的文件、字符数。字符数不能折算为实际 Token。读取范围和完整门禁保持不变。详见[计量与复读说明](templates/LIFECYCLE.md#精细耗时与复读诊断)。

## v7.3.6 快速体验目录迁移

[首页](README.md#快速体验)把预览与登记的示例路径统一为 `~/AegisFlow-demo`。套件会把 `~` 展开为当前用户的主目录。使用同一账户，先核对预览的绝对路径。若目录已被占用，请同时替换两处参数，选择套件仓库和归档目录之外的独立空目录。命令接口、技能和登记范围不变。

1. 旧示例的 `../demo` 相对于当时的工作目录。从仓库内版本目录运行时，项目可能位于被 Git 忽略的 `dist/demo`，普通克隆不会带走它。从源码根目录或单独复制的离线版本运行时，请查原工作目录的上一级。只做过预览则无需迁移。
2. 已经写入的项目不会自动迁移。保留原目录，先在本机完整备份项目、隐藏文件、`.ai-kit` 清单和快照，再复制到独立空目录。不要将私有备份加入 Git 或历史版本。
3. 迁移已有项目时建议保留原目录名，如把 `dist/demo` 复制到归档之外的 `工作区/demo`。新体验目录 `~/AegisFlow-demo` 仅供新建项目使用。若改名，升级预览可能更新 `deploy/config/` 下构建、追溯、部署和适配器示例的产品名。先逐项检查差异，保留现场配置。
4. 按[登记说明](REGISTRATION.md)对新副本的绝对路径运行 `--registration`，对照原项目检查手改及绝对路径配置。即使显示 15/15，也要核实 WARN 列出的手改。登记不完整或验证失败时，保留两份资料并回退到原目录核查。不要覆盖、重装或直接删除旧项目。若还要升级套件，另按[升级与恢复](#六升级恢复和卸载)预览。

## v7.3.5 版本目录迁移

正式版本统一保存在维护仓库的 `dist/` 下，例如 `AegisFlowAIKiT/dist/AegisFlowAIKiT-v7.3.5`。新项目可使用已核准的 main，或直接从对应版本目录运行本手册命令。离线分发时完整复制单个版本目录，包括隐藏文件和 BASELINE.json。不要在历史目录内编辑、生成项目或覆盖旧版。

- 维护者在完整 Git 仓库根目录执行 `python -B tools/check_dist.py` 核对版本历史。只持有离线目录的用户按上文运行套件体检，并通过可信发布记录核实清单摘要。
- 旧脚本若指向仓库外的同级目录，请把路径改到仓库内的 dist/。从 v7.3.4 迁移不改变命令、技能或登记范围，现有业务项目不会自动升级。回退时使用原版本目录和升级前的项目快照，先在副本预览。

## v7.3.4 用户文档迁移

从 v7.3.3 升级时，命令、审批约定和登记范围保持不变。只想看新示例，可直接阅读[快速体验](README.md#快速体验)和[版本能力演进](版本说明.md#版本能力演进)。需要将实施说明带入项目时，按[升级与恢复](#六升级恢复和卸载)先在副本预览并备份。

- 正常登记且无手改的完整项目更新 `deploy/GOVERNANCE.md`、`deploy/README_DEPLOY.md` 和本机项目清单。已有自定义内容会保留，请根据 WARN 对照新模板人工合并。
- 复核两份手册能互相跳转，并按各自标明的目录执行命令。登记通过仍须核对手改和实际项目测试。
- 回退使用本次升级输出的快照号。先在副本核对原目录与两份手册，保存后续改动。项目升级不会更换全局配置。

## v7.3.3 多份审批原件迁移

从 v7.3.2 升级时，`read-plan` 的命令、输入字段、指纹算法和审批流程保持兼容。已有项目也可直接参照[多份审批原件](templates/LIFECYCLE.md#多份审批原件)核对独立清单、`required` 与 `read`。更新示例不会自动发现漏填，也不会替你审批。

如需同步指引，先在隔离副本保全原件与手改。按下方升级步骤指定项目路径，使用 `--scope project --upgrade --backup --dry-run` 预览，确认后去掉 `--dry-run` 并保存快照号。用 `--scope project --registration` 复查登记，打开项目根目录 LIFECYCLE.md 和实际生效的 roadmap 技能核对示例。沿用全局技能的项目需单独核查其版本，项目升级不更新全局。保留手改时请人工合并。

变更清单后丢弃旧指纹，完整读取后逐项核实原件。回退前保全后续改动，在副本预览 `--scope project --restore 快照号 --dry-run`，确认后去掉 `--dry-run`，与备份逐文件比对。回退仍须手工核对全部原件和授权。

## v7.3.2 交接与读取计划迁移

从 v7.3.1 升级时，在隔离副本保全原件和手改。先用新管理器执行 `--scope project --upgrade --backup --dry-run`，核对后去掉 `--dry-run`，保存快照号。用 `--scope project --registration` 复查登记，核对 scripts/context_check.py、scripts/lifecycle.py、LIFECYCLE.md 和 roadmap 技能。旧检查器配新计划器会报告 handoff_upgrade_required。手改保留的旧计划器仍可能接受原命令却遗漏任务卡，须先合并手改、复核实际文件。不要仅凭清单版本判断升级成功。

read-plan 参数、正常输出及预算不变。丢弃旧指纹，首次读取完整材料。自动必读仅覆盖当前索引行在 docs/tasks 下直接链接的本地 Markdown 卡及目录规则。额外审批和其他资料仍要列入 required。状态冲突、空状态、阻塞缺恢复条件、链接缺失或不安全时停止。检查器也会核对重复声明、转义竖线、空恢复条件和指向目录的任务卡，拒绝 .svn 私有路径。恢复条件应在同一行、同一单元格写明。严格交接会核查全部索引，历史坏链也需处理。仅缺阶段标记时只可完整读取，先补交接再过严格检查。阻塞任务即使写明恢复条件也只可完整读取，须实际解除阻塞后再执行。先运行 context_check.py --strict --json 和 lifecycle.py status --require-contracts，核实权限与原件。

回退前保全后续改动。在副本预览 `--scope project --restore 快照号 --dry-run`，确认后移除 `--dry-run` 并逐项核对。旧版停用复用，手工打开任务卡和各级规则，检查状态与审批。仅克隆候选不会改变已安装环境。

## v7.3.1 按需读取迁移

从 v7.3.0 升级时，先备份原件及手改。在隔离项目副本用新管理器执行 `--scope project --upgrade --backup --dry-run`，核对清单再移除 `--dry-run`。保留快照号。执行 `--scope project --registration`，核对 scripts/lifecycle.py、LIFECYCLE.md 与 roadmap 技能。保留手改的旧脚本应先人工合并。旧命令也接受 --budget，但会忽略 read-plan 的显式值。不能只根据退出码或清单版本判断升级成功。

丢弃旧指纹，首次完整读取。建议 brief 和 read-plan 都显式传 `--budget 1200`。失效映射仍须打开实现、测试和适用规则。缺文件、越界、解码失败或含 NUL 时先核实原件，再重试。完整审批和测试保持必需。见[读取约定](templates/LIFECYCLE.md)。

回退前保全升级后的改动，预览 `--scope project --restore 快照号 --dry-run`，确认后在副本恢复并逐项比对。回到旧版后停止复用，手工核对 select 的 invalid、unmapped 及路线两端和目录规则。

## v7.3.0 升级与回退

先保全 v7.2.1 的原始回执、清单、手改与未登记文件。在隔离项目副本用新管理器 --upgrade --backup --dry-run 预览，再移除 --dry-run 执行。保留快照号，运行 --registration 并核对 scripts/lifecycle.py、scripts/portfolio.py、LIFECYCLE.md 与技能。若保留旧脚本，先人工合并再使用新契约。重复升级应无写入。失败时保全后续改动，预览 --restore 快照号 --dry-run，确认后在副本恢复并与独立备份逐项比对。

按[三项输入契约](templates/LIFECYCLE.md#v730-交付与运维校验)执行命令并附 --require-contracts。旧版会忽略新 JSON 字段，不能只看退出码。不得移除选项来消除升级错误。退役旧文本只读保留，需人工复核并由原责任方补充独立凭据。先在回退目标与当前提交登记契约，再启用在线验证。Python 清单按单一环境独立导出，不解析 requirements 或安装包。回退旧版后停止依赖这些校验。

## v7.2.1 恢复回执迁移

先单独备份未登记文件、手改、原始回执及摘要。在 v7.2.0 项目副本运行管理器 --backup，再用 --upgrade --backup --dry-run 预览，核对后去掉 --dry-run 执行。保留本次升级输出的快照 ID。运行 --registration 并检查保留提示，成套更新 scripts/lifecycle.py 和 scripts/portfolio.py 后再启用 [purpose 标记](templates/LIFECYCLE.md#v721-恢复回执)。旧程序忽略该字段，也可能放过未来时间。手改保留旧检查器时须人工合并并重测。

用已完成记录和计划反例复测，重复升级应无写入。日期和时间之间使用 T、t 或空格，时间须可精确到微秒，时区偏移使用整秒。遇到更高精度或不合规格式请保留原件并由来源端核实，勿截断原回执。发现时钟偏差先校时，保留原始时间和摘要。失败时暂停使用核验结果，预览 --restore 快照ID --dry-run，再于副本恢复并比对独立备份。快照后另有改动时先保存并核对，勿强制覆盖。回退后须人工复核计划及时间。

## v7.2.0 升级与回退

本版累计纳入 v7.0.1。备份项目、用户手改、登记、证据和本地台账，先在副本预览并成对更新 scripts/lifecycle.py、scripts/portfolio.py。按[严格追溯与复发](templates/LIFECYCLE.md#v720-严格追溯和复发)重新检查提交、依赖差异和审批。新接口见[计量、按需读取与离线复用](templates/LIFECYCLE.md#计量和读取计划)。旧 metrics 接口保留。历史反馈缺运行编号时维持旧模式。手改脚本应先对照合并，登记不一致时暂停晋级。

分别运行登记、严格上下文、路线及完整项目回归。遇到失败保留失败证据，在副本恢复原快照并核验手工备份。旧版不识别新增命令，不能核实新增的复发和撤回约束。不要删除台账或使用旧版结果替代新审批。

## v7.0.1 证据迁移

本次再修订与初始候选同号。先确认来源提交，完整备份项目、脚本、原始证据及对应摘要。用临时副本预览升级，再一并更新 scripts/lifecycle.py 和 scripts/portfolio.py。保留手改，逐份核对模板和登记。混用旧脚本时可能出现 trace_helper_upgrade_required 或旧版误判，不能只看版本号。

按 [回执、编号与事件](templates/LIFECYCLE.md#证据迁移) 检查存量记录。带行内说明的自定义结果需要迁移。对照真实测试重跑，另存单独成行的回执并独立复核摘要。保留旧证据和历史提交，不要改写旧结果。运行 python -B scripts/lifecycle.py check --release current，再按项目配置核对 trace 与审批草稿。失败时暂停晋级，预览并在副本恢复原快照和另存的项目资料，核对清单与文件摘要。旧版对这些反例有漏检，回退后须人工复核。

## v7.0.1 计量数据迁移

`metrics` 现在拒绝同一批次内相互矛盾的来源或任务标识。合法旧样本、计数单位、成功输出和登记范围不变。仅在独立副本中升级。先保存原始脱敏计量文件、登记清单及手改，再用 `manage_ai_kit.py --project-root <副本> --upgrade --dry-run` 核对范围，确认后去掉 --dry-run。在副本运行 --registration 并检查保留提示，特别核对 scripts/lifecycle.py 与 LIFECYCLE.md。手改保留可能让旧脚本继续工作。

1. 运行 `python -B scripts/lifecycle.py metrics --input samples.json`。输入路径相对项目根，套件维护用 templates 入口。按[效率计量](templates/LIFECYCLE.md#效率计量)检查原始记录。
2. 退出 1 且返回 mixed_source 或 sample_tasks 时，整批作废。按原始采样依据拆分来源或重新配对。禁止删除冲突字段、伪造验收通过或用零补缺来取得通过。不能确认的记录留待复核。
3. 回退前保全新增资料，使用制作快照的管理器在副本预览并恢复，另核对未登记原件。旧版会忽略两侧冲突，旧结果也应复查。未取得真实同口径样本时，模型费用和工时收益未知。

## v7.0.0 迁移与登记变化

新项目按 [路线和持续改进](templates/LIFECYCLE.md) 使用 $roadmap。项目根目录生成 ROADMAP.md 和 LIFECYCLE.md。日常运行 python -B scripts/lifecycle.py brief 获取当前任务，按需展开，失败时保留复现证据。多模块项目可用 [规则快照与对比](templates/LIFECYCLE.md#多模块规则变化) 定位需要重读的文件。套件本身使用 [同一协议](ROADMAP.md)。正式版本目录沿用 AegisFlowAIKiT-vX.Y.Z。

从 v6.0.1 升级时，完整项目登记由 13 变为 15。接入前独立备份路线、反馈及未登记文件。原有 ROADMAP.md 保留手改，需人工迁移列名。使用 import-trace 从已有追溯清单起草路线。先在副本确认 check、status、生产审批、恢复及 CI 步骤。不要把已有 13/13 当成本版合格。新项目可从空路线表开始，生产审批前必须填实际记录。

对比 v6.0.0，完整项目的关键路径从 12 项增加到 15 项，包含 lifecycle.py、portfolio.py 及 `scripts/context_check.py`。自动化使用者请同步更新[登记诊断示例](REGISTRATION.md)。旧版的 PASS 12/12 无法证明项目检查器可用。手改脚本与标准模板不一致会报告 FAIL，即使项目命令实测成功，也需审核差异。仅安装独立技能的检查范围不变。

从 v5.5.0 或 v6.0.0 迁移时，先保留项目级独立备份。项目快照只覆盖登记和本次计划修改的路径。首次安装前就存在的同名文件可能从未登记。升级管理器不自动接管，未登记的脚本和工作流需另外备份。不可用强制覆盖或改写清单来消除差异。

1. 先在副本上用旧工具记录现状。在新版套件根目录用 `manage_ai_kit.py --upgrade --backup --dry-run` 指定副本，查看 PLAN 和 WARN。升级预览按计划中的文档做严格检查，不执行被检查项目的 Python。发现问题以 WARN 提示，升级仍可能返回 0。
2. 核对阶段、索引和焦点。missing_phase 表示缺少阶段，missing_focus_id 表示当前待办未以编号开头，unknown_focus 表示该编号未在索引中登记。保留真实任务和验收历史。
3. 在副本完成升级与必要的人工合并后，先从可信套件运行下面的第一条 Python 命令。审阅项目脚本后再运行第二条，对照实际脚本与当前模板。若脚本不识别 --strict，先协调版本。最后确认工作流在依赖安装前执行严格检查。
4. 运行第三条 Python 命令核对 15 个关键路径的登记与模板。登记失败、交接失败、工作流没有检查步骤分别处理。核实手改和备份后再决定是否推广。回退前保全快照后的改动，用生成快照的工具预览恢复，未登记文件从独立备份核对。

```powershell
$Project = (Resolve-Path -LiteralPath (Read-Host "隔离项目根目录") -ErrorAction Stop).Path
python -B templates/context_check.py --project-root "$Project" --strict --json
python -B "$Project/scripts/context_check.py" --project-root "$Project" --strict --json
python -B manage_ai_kit.py --project-root "$Project" --registration --json
```

## v6 交接约定

新版 CI 在安装依赖前校验交接。原命令仍可检查旧文档。严格模式要求在 CONTEXT.md 声明一个阶段，并在 TASK_CONTEXT.md 留一个以索引编号开头的待办。首次接入从 TASK-1 核实项目命令开始。切换任务时更新索引和交接，不要把同一个编号同时放在已完成和待办行首。已完成子步骤可引用父任务，但行首用独立编号或普通说明。历史示例放入围栏代码块。

```powershell
python -B scripts/context_check.py --json
python -B scripts/context_check.py --strict --json
```

| CONTEXT.md 中的独立注释行 | 含义 | 附加要求 |
| --- | --- | --- |
| `<!-- handoff-phase: source -->` | 只描述源码和任务 | 不声明已发布 |
| `<!-- handoff-phase: candidate -->` | 候选交接 | 增加 project-version，和 VERSION 一致 |
| `<!-- handoff-phase: released -->` | 已发布交接 | 还需 release-evidence 指向本地发布记录 |

以项目版本 1.2.3 为例，正式交接在 CONTEXT.md 分行声明以下字段。每项只写一次，去掉旧阶段。项目版本来自项目自身的 VERSION，不能照抄套件版本。

```markdown
<!-- handoff-phase: released -->
<!-- project-version: 1.2.3 -->
<!-- release-evidence: docs/verification/release-1.2.3.md -->
```

记录必须是 docs/verification 下的 Markdown 文件。文件和子目录使用字母、数字、汉字、下划线或连字符，文件名允许内部点。拒绝 TEMPLATE.md、链接、路径跳转和 URL。正文写实际验证结果、时间、运行链接、清单摘要、未覆盖范围和恢复方法。另起两行写 `<!-- project-version: 1.2.3 -->` 与 release-commit 注释，后者值取实际发布提交的 40 或 64 位小写十六进制完整编号。不要用后续文档提交代替发布提交。已发布声明仅用于发布后的记录，不用它预先证明构建、授权或签收。

发布复核时从受信的独立记录取得阶段、版本、提交和报告原始字节的 SHA-256。以下 PowerShell 变量须先填入已核对的值，不从被检文件反推。

```powershell
python -B scripts/context_check.py --json --expect-phase released --expect-version $version --expect-commit $commit --expect-evidence-sha256 $reportHash
```

任一预期参数均启用严格模式。指定提交或摘要还要求 released。输出的 phase 为文档声明，strict 表示检查模式，issues 给出文件与错误码。检查通过返回 0，发现问题返回 1，参数用法错误返回 2。定义明确的标记和证据摘要可以比对，正文真实性、外部 CI、最新远端及实际安装仍需人工核实。报告换行变化也会影响字节摘要。校验不执行报告内容、不联网、不写文件。

**从 v5 升级** 先备份并在副本预览。旧文档未声明阶段时，原命令允许继续，严格模式会报 missing_phase。保留手改，逐份协调三份根文档中的阶段、索引、焦点和版本。旧的空索引需补首个任务，已阻塞的任务须保留解除条件。先运行严格检查，再成套合入检查脚本、技能和工作流。用户改过的旧工作流需人工合并检查步骤。旧工具不会识别新的依据，不要仅更新文档。回退使用生成快照的管理器，核实手改后先预览再恢复。审批格式仍为 54。

v5.5.0 新增可配置风险路径、分场景体检、变更影响分析和上下文检查，包含 v5.4.2 的验证修订。已接入项目须在副本升级后核对生成脚本与治理声明。

从 v5.3.1 升级时，先保留原工具和项目快照，在副本中预览并核对手改。生产审批须提交 deploy/config/trace.json，并按格式 54 重新集成和审批。风险范围、审批格式及升级顺序见[版本说明](版本说明.md)与[治理手册](templates/deploy/GOVERNANCE.md)。

写入类命令及其预览先检查套件来源。Git 检出需要 main、与本地 origin/main 相同的提交，以及干净的发布范围和一致的 VERSION。检查不联网，使用前确认已同步可信远端。发布目录需要完整的 BASELINE.json 与对应文件。不要把缺少 Git 记录的源码副本当作已验证的发布版。

拒绝时请先保留开发中的修改，再从维护仓库的 dist/ 中选用已核验的正式版本，或联系维护者确认 main。不会自动切换分支、覆盖工作区或降级项目。登记诊断、技能列表和 doctor 保持只读可用。


从 v5.3.0 起支持维护者可选的[只读登记诊断](REGISTRATION.md)。从套件根目录运行以下命令即可检查已登记项目，无需先安装或升级。仅在获准检查的目录使用。

```powershell
$Project = (Resolve-Path -LiteralPath (Read-Host "请输入目标项目目录") -ErrorAction Stop).Path
python -B -X utf8 ./manage_ai_kit.py --registration --project-root "$Project" --json
```

诊断不会修改项目或启用全局基线。团队新检出目录缺少本机清单时，请向维护者核对来源。恢复脚本统一使用完整的 `--restore`。维护已有清单时先核对工具版本。旧工具可能将新版清单改回旧版本，详见[版本保护与回退](版本说明.md)。

从 v5.2 或 v5.3 系列升级，请先核对 [版本说明](版本说明.md)。部署门禁、主验证入口、治理声明、CI 脚本和工作流需配套更新。Python 项目先运行 `python -B scripts/ci_check.py --python-plan`，确认锁文件、依赖组与解释器，再按 [配置示例](专项验证配置.md) 检查缺插件、跳过和必测项。

安装依赖后，CI 用同一环境复核包元数据。按需在 scripts/verification.json 中用 python.native_tests 注册离线动态库、编解码器或模型测试。参阅 [完整示例](templates/deploy/GOVERNANCE.md)。

1. 保留原版与快照。项目治理下限在 deploy/config/governance.json，提交该文件、scripts/verify.py 和 deploy/test_counts.py。治理配置降级或主验证入口不兼容时，先合并冲突。勿用修改摘要的方式消除提示。
2. 正式测试核对本次实际通过数和必测 ID。多模块项目检查 --list 与 --require-tests。自定义 test 需输出 [约定的统计](专项验证配置.md)，零用例、全跳过和无法判定的统计都会阻断正式流程。
3. 所有生产构建均绑定同提交的 staging 成功记录与定稿审批摘要。单需求多条件用不同 AC 编号。旧审批、旧正式制品无法直接用于新生产门禁。升级前演练历史恢复，保留原版工具。
4. 团队或多工具接入考虑 --skill-policy local。仅本机复用的技能不会复制到其他工具，同步预览列出缺项。升级遇到手改区块将保留并提醒人工合并。
5. 本版套件目录和本机实际启用的全局基线由各自的安装范围决定。生成、升级项目时不会顺带升级用户级配置。

### 从 v4.2、v4.3、v5.0、v5.1 或 v5.2.x 迁移

先保留原版本目录，完整复制 v7.4.2。已有 .ai-kit/manifest.json 的项目可以从新目录执行以下命令。管理器会继续使用原技术栈和主题，已登记的多工具同步目标会随之更新。

```powershell
$Kit = (Resolve-Path -LiteralPath (Read-Host "请输入套件根目录")).Path
$Project = (Resolve-Path -LiteralPath (Read-Host "请输入目标项目目录")).Path
python "$Kit\manage_ai_kit.py" --scope project --project-root "$Project" --upgrade --backup --dry-run
```

请按[升级与恢复](#六升级恢复和卸载)先处理告警再执行。

全局配置单独使用 --scope global 执行。没有登记记录时按原配置初始化。若有 WARN，请核对保留的文件，尤其是原项目已有的 deploy/ 和 AGENTS.md。先整合冲突，验证脚本入口后再执行，不要将不兼容的旧脚本直接用于生产。套件本身不会自动安装到现有项目或设备。

# 维护目录与版本发布

```text
脚本/
├── AegisFlowAIKiT/           唯一维护源和本机默认入口
│   ├── VERSION               版本原文 X.Y.Z
│   ├── common/               初始化与管理入口共享逻辑
│   ├── templates/            生成项目所需模板
│   ├── tests/                套件回归
│   ├── tools/                套件自身的发布工具与测试
│   ├── docs/                 维护记录
│   ├── build/                忽略的本地测试输出
│   └── dist/                 Git 管理的正式版本，按版本号追加
│       ├── AegisFlowAIKiT-v5.3.0/  历史原件，按源码提交核对
│       ├── …                 其余已发布版本，各自保留原始清单
│       ├── AegisFlowAIKiT-v7.3.4/  历史发布目录
│       ├── AegisFlowAIKiT-v7.3.5/  历史发布目录
│       ├── AegisFlowAIKiT-v7.3.6/  历史发布目录
│       ├── AegisFlowAIKiT-v7.4.0/  历史发布目录
│       ├── AegisFlowAIKiT-v7.4.1/  历史发布目录
│       ├── AegisFlowAIKiT-v7.5.0/  历史发布目录
│       ├── AegisFlowAIKiT-v7.6.0/  历史发布目录
│       ├── AegisFlowAIKiT-v7.7.0/  已归档的历史版本
│       ├── AegisFlowAIKiT-v7.7.1/  已归档的历史版本
│       ├── AegisFlowAIKiT-v7.8.0/  已归档的历史版本
│       ├── AegisFlowAIKiT-v7.8.1/  已归档的历史版本
│       ├── AegisFlowAIKiT-v8.0.0/  当前正式发布目录
│       └── AegisFlowAIKiT-vX.Y.Z/  后续按版本号发布
└── 版本备份/                 本机历史记录与原 Git 元数据
```

项目内 dist 保存已归档的正式版本。历史基线见[v5.5.0 发布记录](docs/verification/BASELINE-5.5.0.md)。见 [v5.4.0 发布提交与核验方法](docs/verification/BASELINE-5.4.0.md)。文档提交也会改变 HEAD，历史制品保留原始 BASELINE.json。

## 默认入口与稳定版本

本机从 AegisFlowAIKiT 接入新项目，实际版本取决于当前检出。默认入口必须与已确认的 main 基准版及用户全局声明一致。开发或候选分支上的改动可能直接影响本机初始化工具。接入前核对分支、提交、工作区和 VERSION。若有差异，使用已验证的对应正式版本目录。历史源码和旧 Git 元数据的保留位置见 [ADR-530B](docs/decisions/ADR-530B.md)。

## 自 v5.3.1 起的来源保护

命令行先执行 [来源检查](common/baseline.py)。Git 入口使用本地 origin/main 作为正式提交记录。独立发布目录另附 BASELINE.json。使用前核实来源和远端新鲜度，见 [ADR-530C](docs/decisions/ADR-530C.md)。发布预览可以在干净的候选提交上运行，正式导出要求 main 与本地 origin/main 已对齐。

[套件自身 CI](.github/workflows/kit-regression.yml) 独立于 templates/workflows 中面向生成项目的模板。CI 只读检出，在系统临时目录准备 Playwright，先运行发布预览与专项，再运行非归档回归。任何一端失败都需要核对对应作业日志。

## v5.4.0 的模块边界

生成项目由 deploy/risk.py 计算事件与发布范围，deploy/quality_gate.py 关联同提交登记和实测证据。审批与构建复核同一范围。deploy/acceptance.py 负责签收，deploy/evidence_review.py 负责离线复核。详见[治理手册](templates/deploy/GOVERNANCE.md)。

套件自身通过 tests/run_without_archives.py 核对发现和实际成功 ID。common/baseline.py 为发布工具与离线接入共用目录校验逻辑。

## 在 AegisFlowAIKiT 根目录操作

1. 确认新版范围后在独立分支维护代码、版本说明和 `VERSION`。核对 [发布清单](common/baseline.py) 中的 `FILES` 和 `FOLDERS`。新增根文件或目录要明确是否交付。综合回归按 [AGENTS.md](AGENTS.md) 执行。
2. 审核并提交待发布内容后执行以下命令。工具测试会创建和清理本目录 `build` 下的临时仓库。预览只输出提交、数量和目标路径。

```powershell
python -B -X utf8 tools/test_publish_dist.py
python -B -X utf8 tools/publish_dist.py --dry-run
```

3. 核对预览结果与批准的版本和提交一致后，才可执行本地发布。保持同一提交，发布成功后立即校验。

```powershell
python -B -X utf8 tools/publish_dist.py --publish
python -B -X utf8 tools/publish_dist.py --verify
```

发布工具默认仅预览。它从 Git HEAD 读取发布文件，若发布范围有未提交内容则停止。发布时先写入项目内 dist 下的临时目录，核对目录、文件集合和 SHA-256 后改名。遇到同名目录停止，保留现有文件。同一版本不可重复发布。dist 不在文件白名单中，归档不会嵌套。

4. 另建归档分支，按版本名显式添加刚发布的目录和清单，不要使用 git add -A。将发布提交、双亲、树、清单摘要、发布报告和维护追溯登记到维护资料中。保留源提交不变，使用完整历史核对发布提交和独立归档提交。禁止手工改写 BASELINE.json。发布目录内的原件由 .gitattributes 关闭换行转换，压缩包、本机备份和临时文件不入库。
5. 提交后运行 `python -B tools/check_dist.py`，对照第一父提交链中各版本第一次引入 VERSION 的提交核对完整历史。CI 对每次推送及 PR 执行同样的检查。v5.3.0 原本没有清单，按源码文件集合和 Git 对象核对。自 v5.3.1 起验证原始清单。正式归档后，`tools/publish_dist.py --verify` 仍按原发布提交核验当版。源码与归档的审核、合并及安装授权分别核实。

套件发布与接入项目的 `doctor_release.py release` 用途不同。此工具不会提交、推送、打标签、安装或切换全局默认目录。

## v5.5.0 的模块边界

deploy/risk.py 共享风险范围和追溯解析器。quality_gate.py 的 --impact 按需附加路径和测试关联，常规报告不公开路径明细。doctor_release.py 使用套件内模板评估目标，避免导入被检查项目的业务代码。scripts/context_check.py 从 templates/context_check.py 安装，只读检查 Markdown。新技能通过原有安装、复用和多工具同步机制分发。配置变更须重新集成，历史版本须用对应的流程复核。

## v6.0.0 交接与证据边界

common/kit.py 提供初始索引和交接。templates/context_check.py 同时供套件与生成项目使用。两套 CI 都在依赖安装前运行严格检查。共享源码使用 source，声明 VERSION 和维护焦点。发布完成后，发布方另用 released 和独立记录核验实际制品，避免通过提交自身声明未来的合并编号。历史核验使用发布时的清单。[迁移与回退](README_AI_KIT.md) 包含手改保留及旧工作流处理。

## v6.0.1 登记与预览

安装和登记共用 common/kit.py 的 gate_assets。完整项目新增检查器为第 13 个关键路径。manage_ai_kit.py 在合并组件与同步计划后，交给套件自带的 templates/context_check.py 只读检查。待写入的根文档和链接目标优先采用内存中的计划。此时不运行项目脚本。诊断、升级告警和真实 CI 各自独立。见[登记说明](REGISTRATION.md)。

## 版本路线与反馈

templates/lifecycle.py 管理可读路线、证据和摘要。templates/portfolio.py 处理本地仓库及离线报告。项目接入由 common/kit.py 分发到 scripts。套件维护者直接调用模板入口。路线是承诺，任务索引管理执行，追溯清单与正式审批约束交付。brief 不运行项目脚本，select 不改变门禁。反馈由项目负责人独立审核，仅保留必要证据。详见[路线协议](templates/LIFECYCLE.md)。

## v7.3.1 发布与维护

[正式发布记录](docs/verification/BASELINE-7.3.1.md) 对应 2ddb0c3，按 LF 原始字节核验。按需读取的映射回退、摘要预算和输入限制见[迁移与回退](README_AI_KIT.md#v731-按需读取迁移)。

[发布追溯](docs/verification/KIT-731-trace.json) 从 d5206c8 起算。[维护追溯](docs/verification/KIT-731D-trace.json) 从 2ddb0c3 起算。维护提交沿用原发布清单，不重发同版。

## v7.3.0 发布与维护

[正式发布记录](docs/verification/BASELINE-7.3.0.md) 对应 6179cd1。该报告固定 LF，按原始字节核对。退役回执由 lifecycle.py 核验，Git 回退组合与 Python 离线清单由 portfolio.py 核验。两个脚本成套升级，命令附 --require-contracts，详见[升级与回退](README_AI_KIT.md#v730-升级与回退)。

原[发布追溯](docs/verification/KIT-730-trace.json) 从 452548f 起算。[维护追溯](docs/verification/KIT-730D-trace.json) 从 6179cd1 起算。维护提交沿用正式发布清单，不重发同版。

## v7.2.1 发布与候选核对

[正式发布记录](docs/verification/BASELINE-7.2.1.md) 对应 348de6e。该报告按原始字节校验，.gitattributes 指定 LF。原发布区间与[后续维护区间](docs/archive/KIT-721D.md) 各自追溯，维护提交不得重发同版。

维护 CI 检出完整历史，tools/check_candidate.py 使用 tools/candidate.json 核对 VERSION、说明、反馈原件与历史发布和维护提交。变更该清单需对照独立记录复审。当前检出按 GITHUB_SHA 核对，PR 临时合并与正式发布分开处理。tests/run_without_archives.py 另将每条路线与实际成功标识匹配。发布与维护提交的历史判定见 [v7.0.0 记录](docs/verification/BASELINE-7.0.0.md)。目录图描述正式发布。未晋级时清单不含 published，交接使用 candidate，目录指向历史基线。发布后以独立发布记录新增 published，目录指向 VERSION，维护源码使用 source。发布方另用 released 和独立报告摘要核实实际安装。见 [v7.2.0 记录](docs/verification/BASELINE-7.2.0.md)。

维护提交的 HEAD 会变化。核对时用原发布提交号和当前交付文件重建清单，并核对 Git 文件模式。仅当与原始清单和发布树一致时通过。变更交付内容须按新版本走候选流程。检查器验证记录与源码一致性，不能证明本机存在发布目录。

## v7.3.2 发布与维护

[正式发布记录](docs/verification/BASELINE-7.3.2.md) 对应 4b8b352，按 LF 原始字节核验。交接状态与任务卡的兼容约定见[迁移与回退](README_AI_KIT.md#v732-交接与读取计划迁移)。检查维护提交时沿用原发布清单和文件模式，按[维护追溯](docs/verification/KIT-732D-trace.json)核对区间。

## v7.3.3 发布与维护

[正式发布记录](docs/verification/BASELINE-7.3.3.md) 对应 5a81b5b，按 LF 原始字节核验。维护检出沿用原发布的文件内容、模式及清单，另按[维护追溯](docs/verification/KIT-733D-trace.json)核对区间。

## KIT-780 · 任务自评边界

lifecycle.py 复用路线、反馈和受限的项目摘要。brief、check、status 仅附加首项，advise 负责按变更展开和分页。单独的 check 不为识别焦点导入项目助手。生产调用 gate 默认不附建议，失败对象保留旧协议。verify.py 只在外层失败或缺测时提示，不改测试子进程计数。建议没有执行入口，只有获得选择后才按[项目改进循环](templates/LIFECYCLE.md#项目改进循环)操作。详见[运行协议](templates/LIFECYCLE.md#任务自评)。

## 项目自适应与技术评估

lifecycle.py 的 evolve 只读调用 evolution.py，复用路线、反馈及可信 deploy/risk.py。frontier.py 提供固定技术来源和单独授权后的摘要比较。共享治理声明格式 52 增加可选 profile、roles。evolve 依据实际选中的质量配置和治理下限计算建议，按项目保留审查链。对最新有效决定逐条核对离线回执、观察、登记与期限，再按任务选取建议。跨任务提醒通过 context_check 的已解析索引定位当前路线，单纯提醒不展开历史实现。提案按实际目标合并风险，已有文件的拼写归一仅辅助识别，原始变化仍用于正式选择。项目可在 FRONTIER.json 同时登记批准的页面摘要和一份本地回执的文件引用。SourceChecks 分别核对已登记和本次提供的证据。汇总只读，正式检查独立运行。项目自管的 EVOLUTION_INPUTS.json 只按测试补充本地实践依据，未覆盖的改动仍须完整核验。根 EVOLUTION.json 只保存决定引用。实践输入按文件身份排除该账本。撤回依赖已核对的决定链，不用失效的当前材料生成新依据。lifecycle、portfolio 和 evolution 在对应命令核对审核协议，不自动推断人员身份。evolve 不触发网络或执行输入。交接、发布门禁、安装和项目内实践分别管理。参见[项目改进循环](templates/LIFECYCLE.md#项目改进循环)。

## 复算套件当前提交的两项实践

在可信、完整、干净的源码根目录执行。只核对本地 HEAD，不接受参数。推荐以 Python 隔离模式运行，避免继承其他工作目录、用户模块或 PYTHONPATH。入口只用标准库和本机 Git 预检，检出已提交原件后才在隔离子进程加载套件代码。先核对脚本和提交来源，运行会在临时目录使用已提交的代码和本地历史。脚本不联网，不执行回执内容，不写入原项目或自动批准决定。

```sh
python -I -B -X utf8 tools/replay_current.py
```

- 核对 revision。TEST-108 对照 85 组签收样例，TEST-115 对照 18 组项目策略。before 和 current 中的 false_allow、false_block 分别表示误放、误拒。outcome_differences 另按每个样例的准确处理结果计数。两种处理即使都不允许局部起步，也可能有不同去向。这些数字有交集，不能相加。策略样例触发预料之外的已知拒绝时，如实统计误拒和去向偏差。未识别的异常、结构错误或样例被改写都会中止复算。
- 两组均通过且 action 都为 consult 才返回 PASS 和退出码 0。结果相符但 action 为 recheck 时，先核实来源、时效及输入变化。可分别运行 `python -B templates/lifecycle.py evolve --input docs/verification/KIT-750-scope.json` 和 `python -B templates/lifecycle.py evolve --input docs/verification/KIT-750-policy4-scope.json`。以 signals、当前任务及授权为准，保留完整验证。
- FAIL 退出码为 1。dirty_source 和 shallow_history 需要完整的干净检出，保留原工作和全部证据。revision_changed 时核对执行期间的变更。replay_unavailable 时检查历史对象是否齐全、原件摘要、交接链接、有效脚本及超时。禁止通过改日期、跳过失败或覆写历史使复核通过。
- `tools/replay_policy.py` 与 `tools/replay_practice.py` 分别复算两组**固定历史版本**，即使历史结果都正确，当前版本仍须另测。新命令核对相同的已审样本，增加或调整样本须先独立复核并更新相应检查。当前提交检查也不能代替完整回归、线上资料核实、正式门禁或现场验收。
- 详见[当前提交复算任务](docs/tasks/KIT-750K.md)及[隔离对照](docs/verification/KIT-750-current-after.md)。运行 `python -B -X utf8 tools/test_replay_current.py -v` 复验维护工具。上述工具仅在源码维护区使用，不随生成项目或正式版本目录分发。

## 站点签收的日期依据

v7.6.0 将核验时刻与报告生成、签收、补录分开。严格模式由独立渠道固定站点和时间回执摘要。部署报告、签收单及时间回执各读取一次，解析和摘要基于相同字节，复用原生产部署检查。按审核时刻的站点 UTC 偏移计算日期上界，先显式限制时分秒，再用标准库核对日历。避免依赖执行机日期和解释器对 24 时的不同处理。

站点身份、时钟可信度和授权状态由独立渠道审核。旧入口保持兼容。升级前后检查[签收登记](REGISTRATION.md#v760-签收检查)，回退时暂停自动签收并保全原件。[决策与证据](docs/archive/KIT-760.md)

## KIT-770 · 产品交付文档边界

由 common/documents.py 在首次明确选择时通过 Plan 创建项目自管初稿。入口和部署工具随登记升级。模板 templates/documents/catalog.py 安装到 deploy/document_set.py，与 scripts/documents/main.py 共用原有部署路径和质量门禁。资料、审批、派生页及冻结目录各自独立，旧交付和现场签收仍按原契约。

编制以构建清单、目录原件、生成器和选定资料的摘要定位缓存。交付器重算资料和附件，先验证审批原件，再在同卷暂存并按允许列表复读。交付侧对未选资料按授权在本机计算摘要，拦截资料经附件或制品原样回流。收件侧使用随包工具和两份独立摘要。目录内部复读另核对授权的文档清单、内置模板和说明原件，不以包内自报值代替收件方的外部摘要。锁保护协作写入，不能对抗有目录写权限的恶意并发者。目录备份、可信分发及人工内容审查由项目负责。见[接入与恢复](README_AI_KIT.md#v770-产品交付文档)。

### KIT-770C · 文档维护与验读

三项技能由 common/governance.py 按项目登记选择。common/kit.py 在项目安装与按需同步时复用同一集合，用户级复用不分发原文。未登记先由受信 manage_ai_kit.py --audit-docs 盘点保留名，不导入目标代码。分册工具通过 common/documents.py 显式安装，登记与 CI 核验独立于技能。

templates/documents/audit.py 安装为 deploy/document_audit.py。只读流程与编制共用目录、可见性、原件和链接核验。变更单与章节映射均为项目自有，独立于目录 v1、八列路线及发布验收。在本地按精确路径和分册授权筛选，未知项进入待审。open 复用已编制目录的验证，缺失不重建。归档拦截两份内部输入的原样副本。见[日常流程](README_AI_KIT.md#4-日常变更时定位章节)。

### KIT-770D · 存量分册

manage_ai_kit.py 单独分派给 common/document_migration.py。复用登记、分册 v1 及受众渲染校验，使用套件自带模板，禁止导入项目实现。只为当前版本未启用项目生成固定目标。常规 Plan 不承担项目资料恢复。正文和历史始终归项目所有。迁移保存独立工具与项目原件副本，批准摘要覆盖计划及两份规范字节。按文件身份、权限与内容逆序恢复，遇冲突保全双方。见[适用条件](README_AI_KIT.md#5-已有合规分册的原地登记)。

### KIT-770E · 分册与任务启动

common/documents.py 按技术栈和角色仅在首次生成时添加读者与提示。文档 tools 在导入部署工具之前清点，运行时仍走原验读和审批。common/kit.py 另将 templates/kit_updates.py 登记成项目脚本。AGENTS 指向项目必装的 strict-engineering 技能，路线技能复用同一检查，约束当前窗口授权，独立于只读 brief 和项目升级链。无后台服务。AI_KIT_OFFLINE=1 可临时停用检查。

仅访问固定官方 HTTPS 主机，按 main 对象读取公开发布登记与摘要，校验受限路径和内容。授权分为持久项目开关和短期指定版本票据。私有更新目录加独占锁，同文件系统暂存并校验后改名，不执行原件。面向本机受信工作区，不提供对恶意本地管理员、并发替换或上游仓库失陷的防护。见[用户流程](README_AI_KIT.md#稳定版提醒与下载)。

## 项目迭代与归档复核

[ADR-800](docs/decisions/ADR-800.md) 将项目治理、变更路径、反馈和验证证据汇入 templates/lifecycle.py 的 cycle 入口。来源由原模块负责。新流程只读，不创建用户决定或审批。验收后更新任务卡，复发另开记录。[归档助手](docs/archive/KIT-781E.md)仅用于维护主线，使用前确认源码合并、归档合并与已批准提交，不取代历史检查。

## v8.1 项目范围核对

cycle 默认仅使用声明路径。显式 --check-git 复用 portfolio 的受限本地进程调用，两次观察 Git 根、HEAD 及未提交路径，比较范围绑定核对模式与 HEAD。Git 只负责清单，工作文件风险、阅读和回执仍由 evolve、read_plan 与 compare_cycle 核对。对照 [KIT-810](docs/tasks/KIT-810.md)。开工提示在快照外，不改变原手工协议。可选读取决策复用末次检查，两次指纹不一致即停止。

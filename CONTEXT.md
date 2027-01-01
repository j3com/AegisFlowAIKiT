# AegisFlowAIKiT 项目现状

[开发者与联系方式](AUTHORS.md)

AegisFlowAIKiT 是 AI 工程开发与项目交付全生命周期治理套件。初始化、升级、恢复和登记诊断见 [套件使用说明](README_AI_KIT.md)。推荐 Python 3.10+ 和 Git 2.30+。核心脚本和本地发布工具使用 Python 标准库。集成回归另需 Node、npm、Playwright、Chromium 及原生 Git 钩子运行环境。

## v8.1.0 本地候选

<!-- handoff-phase: candidate -->
<!-- project-version: 8.1.0 -->

[KIT-810](docs/tasks/KIT-810.md) 在 8522e51 之上增加显式 Git 路径核对，保留手工模式和完整门禁。无新依赖或持久变量。正式版仍为 v8.0.0。[本地验收](docs/archive/KIT-810.md)已通过，下一步为 [KIT-810B](docs/tasks/KIT-810B.md)。

## v8.0.0 维护源码

[KIT-800](docs/tasks/KIT-800.md) 新增只读迭代流程，[本机验收](docs/archive/KIT-800.md)已完成。[架构决定](docs/decisions/ADR-800.md)保留既有协议与人工选择。[正式发布](docs/verification/BASELINE-8.0.0.md)对应 d60aea9，保留 v7.8.1。无新增依赖和持久变量。

## v7.8.1 维护源码

[KIT-781](docs/tasks/KIT-781.md) 仅细分更新助手的失败提示。[正式发布](docs/verification/BASELINE-7.8.1.md)对应 cbc7035，保留 v7.8.0 历史及原有验证和授权条件，无新增依赖或持久变量。缺少发布依据时不能推断归档进度。[本地验收](docs/archive/KIT-781.md)已通过，[KIT-781D](docs/archive/KIT-781-archive.md) 已核对归档。

## v7.8.0 维护源码

[KIT-780](docs/tasks/KIT-780.md) 在原任务摘要与验收入口做只读评估，按风险与当前任务排序。可选脱敏信号仅作提示。用户选择后再按反馈、回归、独立审核和撤回流程处理。无新增依赖或持久变量。[正式发布](docs/verification/BASELINE-7.8.0.md)对应 8ed08e8，保留 v7.7.1 历史。

[本地验收](docs/archive/KIT-780.md)通过，任务开始时使用 brief 和 evolve，验收查 check、status。三项返工已记录防复发用例与独立审核。安装和项目验收需独立核对。[KIT-780D](docs/archive/KIT-780-archive.md) 已复核。

## v7.7.1 维护源码

[KIT-771](docs/tasks/KIT-771.md) 兼容路径保留名接口。证据使用宿主规则，交付标识和相对路径使用 Windows 规则。两个入口仍可独立分发。无新增依赖或持久变量，不改登记和回执格式。升级前预览并保留手改，见[迁移与恢复](README_AI_KIT.md#v771-路径兼容)。Python 3.15 尚未实跑。[正式发布](docs/verification/BASELINE-7.7.1.md)对应 d28d805，保留 v7.7.0 历史。

[本地验收](docs/archive/KIT-771.md)已核对四环境路径、升级恢复和两项策略复算。完整变更仍按 L3 复核。安装和项目验收需独立核对。[KIT-771D](docs/archive/KIT-771-archive.md) 已核对归档。

## v7.7.0 维护源码

[KIT-770](docs/tasks/KIT-770.md) 将显式文档编制接入既有交付门禁。[PR #40 正式发布](docs/verification/BASELINE-7.7.0.md)对应 3ff8212，已有项目和本机默认配置须另行确认升级。无新增依赖或持久变量。

[KIT-770B 复核](docs/archive/KIT-770B.md)后，归档人员须获准比对未选资料指纹，接收者须独立取得文档和整包清单两项摘要。项目原件保留自管，工具回退与资料恢复分开。跨栈文档验收见 KIT-770E，实际业务与设备验收仍待证。

[KIT-770C](docs/archive/KIT-770C.md) 已接入按需文档技能、变更与章节对照、只读盘点和首页验读。两份输入由项目自行维护，不自动迁移，旧项目默认不启用。无新依赖或持久变量。

[KIT-770D](docs/archive/KIT-770D.md) 增加已登记项目合规 v1 分册的原地登记和工具恢复。只用受信套件 --docs-migration，核对完整受众、私有备份、原计划摘要和文件身份。项目原件始终自管。无新依赖或持久变量，尚未迁移真实项目。

[KIT-770E](docs/archive/KIT-770E.md) 增加五栈文档草稿和静态工具清点。项目启动规则按需提示稳定版，首次允许后六小时内复用检查，当前窗口同意具体版本后仅下载核验，不自动安装或切换。AI_KIT_OFFLINE 可临时停用网络，未设置持久变量或引入依赖。旧项目需独立评估升级，已有任务规则和资料保留。

[KIT-760](docs/tasks/KIT-760.md) 增加可选的站点签收日期核验。[PR #38 正式发布](docs/verification/BASELINE-7.6.0.md)对应 fafd81b。已有项目和本机默认配置须另行升级。无新增依赖或持久变量。时间与授权由项目独立核实，旧记录不改判。[三版 Python 复验和回退](docs/archive/KIT-760.md)通过。保留 TEST-115 相邻文件重评，真实验收和收益待证。

[KIT-750N](docs/archive/KIT-750N.md) 沿用 lifecycle.py 安装与登记。计量默认兼容，严格分组需显式选择。对账只读输入并按逐侧引用核对，实际收益仍待证。已独立复核并保留历史实践，累计范围仍需重评。无新依赖或持久变量。

[项目改进与来源评估](docs/archive/KIT-750.md)新增只读建议、前沿技术入口和可撤回的项目实践。已在套件自身验证签收计数修订。见[使用与迁移](README_AI_KIT.md#v750-项目改进迁移)。[PR #36 正式发布](docs/verification/BASELINE-7.5.0.md)对应 e51739e。克隆仓库不会自动升级已有项目或全局配置。无新增依赖或持久变量。交付门禁、实际收益和现场验收单独核实。

[第二轮盲测](docs/archive/KIT-750A.md)补充交接冲突、共用文件风险、分页和按需读取。原试验保留，可用本地工具独立复算。

[本地项目复核](docs/tasks/KIT-750B.md)验证两种合成项目，发现旧脚本同名碰撞后增加显式 17 项登记。启用前核实 [增强检查](REGISTRATION.md#v750-项目改进检查)。累计候选已包含 v7.4.2 修订，无新依赖或持久变量。

[本地复核](docs/tasks/KIT-750C.md)发现风险下限、资料有效性和叠加栈的[新反例](docs/verification/KIT-750-effective-before.md)。[KIT-750D](docs/tasks/KIT-750D.md) 已核对生效配置和组合栈，复验规则、实践材料及离线回执。参见[独立审查](docs/verification/KIT-750-effective-review.md)。[KIT-750E](docs/tasks/KIT-750E.md) 在本地追加首份策略实践，保留签收实践与所有技术评审。

[再验证](docs/verification/KIT-750-inputs-before.md)发现审核标识和辅助文件遗漏。[本地任务](docs/tasks/KIT-750F.md)按测试声明辅助输入，严格核对独立审核标识。无新增依赖或持久变量。

[后继实践](docs/verification/KIT-750-policy2-review.md)已在 9888794 追加。随后复现[跨任务来源遗漏](docs/verification/KIT-750-sources-before.md)，见 [KIT-750G](docs/tasks/KIT-750G.md)。无新增依赖或持久变量。

[跨任务来源复核](docs/verification/KIT-750-sources-review.md)完成，[策略实践](docs/verification/KIT-750-policy3-review.md)在 2037879 追加。随后发现[循环依据](docs/verification/KIT-750-ledger-before.md)，见 [KIT-750H](docs/tasks/KIT-750H.md)。

[账本别名及撤回复核](docs/verification/KIT-750-ledger-review.md)已在 7b4e0c8 关闭三条反馈。[跨任务复核](docs/tasks/KIT-750I.md)继续处理范围风险。保留四笔决定，新增实践只在合并复核后审查。无新依赖或持久变量。

[跨任务风险](docs/verification/KIT-750-scope-review.md)在 603e3a3 关闭四项反馈。旧版单次回执在新会话中需要重复传入。[KIT-750J](docs/tasks/KIT-750J.md)核对每项来源可选的本地回执及迁移。保留历史，后继实践按最终依据复核。

[项目回执审查](docs/verification/KIT-750-bound-review.md)已完成，仅在 6e56a4e 追加[后继决定](docs/verification/KIT-750-policy4-review.md)。保留此前四笔决定。[KIT-750K](docs/tasks/KIT-750K.md)把历史回放与当前提交的复算分开，不修改生成项目或已批准的试验。

[当前提交复算](docs/verification/KIT-750-current-review.md)在 3bc219c 通过独立复审。完整可信检出可用 `python -I -B -X utf8 tools/replay_current.py` 区分当前行为与实践资格。无新增依赖或持久变量。交付输入保持 f294ff0 的内容和模式。见[本轮归档](docs/archive/KIT-750HIJK.md)及[后续验证条件](docs/tasks/KIT-750L.md)。正式基线仍为 v7.4.1。

## v7.4.2 本地修订候选

[修订范围](docs/archive/KIT-742.md)涵盖阶段、签收、重复键及 npm 清单身份。参见[迁移](README_AI_KIT.md#v742-回执校验迁移)。v7.4.1 仍为正式基线。无新增依赖或持久变量。真实现场验收、签收日期策略及人员工时收益仍待证。

## v7.4.1 维护源码

[任务范围](docs/archive/KIT-741.md)覆盖机器时间与人员工时的声明校验。见[旧批次与迁移](README_AI_KIT.md#v741-计时口径迁移)。[PR #34 正式发布](docs/verification/BASELINE-7.4.1.md)对应 563970b。克隆仓库不会自动升级已有项目或全局配置。未新增依赖或持久变量。真实人员工时收益仍待证。

## v7.4.0 维护源码

[任务范围](docs/archive/KIT-740.md)涵盖毫秒计量、失败成本和读取解释。[迁移说明](README_AI_KIT.md#v740-计量和读取计划迁移)保留旧批次。[PR #32 正式发布](docs/verification/BASELINE-7.4.0.md)对应 6788aff。克隆仓库不会自动升级已有项目或全局配置。未新增依赖或持久变量。

## v7.3.6 维护源码

[快速体验](README.md#快速体验)在源码、仓库内版本和离线副本使用同一用户目录。见[迁移及找回](README_AI_KIT.md#v736-快速体验目录迁移)和[验收范围](docs/archive/KIT-736.md)。见[独立审查](docs/verification/KIT-736-review.md)。[PR #30 正式发布](docs/verification/BASELINE-7.3.6.md)对应 0ba0f0a。克隆仓库不会自动升级已有项目或全局配置。没有新增依赖或持久变量。

## v7.3.5 维护源码

[PR #28 正式发布](docs/verification/BASELINE-7.3.5.md) 对应 ed14624。[版本目录](dist/) 由 Git 管理，按版本号追加。见[迁移指引](README_AI_KIT.md#v735-版本目录迁移)和[核对步骤](docs/archive/KIT-735C.md)。克隆不改变全局或业务项目。无新增依赖或持久变量。

## v7.3.4 维护源码

[PR #27 正式发布](docs/verification/BASELINE-7.3.4.md) 对应 7a5ed5e。见[首页](README.md)、[使用手册](README_AI_KIT.md)、[版本能力演进表](版本说明.md#版本能力演进)。安装状态需在使用者本机单独核对。

## v7.3.3 维护源码

[PR #25 正式发布](docs/verification/BASELINE-7.3.3.md) 对应 5a81b5b。[KIT-733](docs/archive/KIT-733.md) 补充多份原件示例，先按[迁移指引](README_AI_KIT.md#v733-多份审批原件迁移)核对独立清单、必读项与实际授权。

维护检出运行 python -B tools/check_candidate.py，按 [KIT-733D](docs/archive/KIT-733D.md) 区分发布与维护追溯。克隆不会升级全局或项目。无新增依赖或持久变量。真实用量、工时和业务验收仍需独立证据。

## v7.3.2 维护源码

[PR #23 发布记录](docs/verification/BASELINE-7.3.2.md) 对应 4b8b352。[KIT-732](docs/archive/KIT-732.md) 将当前索引直接链接的本地任务卡和目录规则纳入读取计划。额外审批材料仍需显式声明，阻塞任务须核实解除条件。见[迁移与回退](README_AI_KIT.md#v732-交接与读取计划迁移)。

维护检出运行 python -B tools/check_candidate.py，按 [KIT-732D](docs/archive/KIT-732D.md) 区分原发布和维护追溯。克隆源码不会安装全局技能或升级已有项目。无新增依赖或持久变量，真实效率与业务验收仍需独立证据。

## v7.3.1 维护源码

[KIT-731](docs/archive/KIT-731.md) 修订按需读取的失效映射、预算和文本校验。参见[升级与回退](README_AI_KIT.md#v731-按需读取迁移)。无新增依赖或持久变量。[PR #21 的正式发布](docs/verification/BASELINE-7.3.1.md) 对应 2ddb0c3。维护检出运行 python -B tools/check_candidate.py，按 [KIT-731D](docs/archive/KIT-731D.md) 区分原发布和维护追溯。克隆源码不自动安装或升级已有项目。

## v7.3.0 维护源码

[KIT-730](docs/archive/KIT-730.md) 增加退役回执、Git 在线回退组合与 Python 离线清单校验。见[迁移说明](README_AI_KIT.md#v730-升级与回退)与[独立复审](docs/verification/KIT-730-review.md)。[PR #19 的正式发布](docs/verification/BASELINE-7.3.0.md) 对应 6179cd1。维护检出用 python -B tools/check_candidate.py 核对发布事实，按 [KIT-730D](docs/archive/KIT-730D.md) 区分原发布和维护区间。安装、服务可用性和现场验收须单独验证。无新增依赖或持久变量。

## v7.2.1 维护源码

[KIT-721A](docs/archive/KIT-721A.md) 修订恢复记录的时间和用途校验。[独立审查](docs/verification/KIT-721A-review.md) 已通过。以 v7.2.0 维护提交 ecf1a24 为追溯基点。[迁移与回退](README_AI_KIT.md#v721-恢复回执迁移) 保留旧完成回执。未增加依赖或持久变量。[正式发布](docs/verification/BASELINE-7.2.1.md) 对应 PR #17 和提交 348de6e。按 [KIT-721D](docs/archive/KIT-721D.md) 核对共享交接及原清单。源码检出不证明本机已安装、服务已恢复或项目已验收。

## v7.2.0 维护源码

[正式发布](docs/verification/BASELINE-7.2.0.md) 对应 PR #15，发布提交 2f74340。后续源码维护沿用该发布清单。按 [KIT-720C](docs/archive/KIT-720C.md) 复核交接、目录和发布依据。无新增依赖或持久变量。实际项目验收、模型用量和开发工时仍待证。

### 晋级前记录

[KIT-701](docs/tasks/KIT-701.md) 加强计量来源和任务一致性，见[迁移说明](README_AI_KIT.md#v701-计量数据迁移)。无新增依赖或持久变量。PR #14 已合并为 35ae33c，当时正式版本为 v7.0.0。未采集真实用量。[本地复核](docs/verification/KIT-701.md) 完成。以 4c64dda 为对照，[KIT-701B](docs/verification/KIT-701B.md) 已在本地收紧回执、阶段和提交追溯。自定义行内结论须迁移，旧候选保留。原候选保留，按 [KIT-720](docs/tasks/KIT-720.md) 累计验证 P0 和 P1，真实收益和现场验收待证。

## v7.0.0 维护源码

[KIT-700](docs/archive/KIT-700.md) 集成 [路线](ROADMAP.md) 和 [反馈协议](templates/LIFECYCLE.md)。维护者与接入方共享生命周期检查。入口 python -B templates/lifecycle.py brief、check、status。[v7.0.0 已发布](docs/verification/BASELINE-7.0.0.md)，版本提交 105d813 的严格历史追溯保留 commit_policy 失败。源码交接与本机安装独立。未新增持久变量或第三方 Python 包。

[KIT-700P](docs/archive/KIT-700P.md) 用独立维护区间核对拟用消息和实际合并，不改变发布内容。托管平台执行隔离回归，维护者另在完整历史核对实际对象。

### 发布前的验证记录

[KIT-700B 复核](docs/verification/KIT-700B.md) 使用隔离 SVN 和离线分词。修订提交 bd794ca 拒绝重复修订、本地实现漂移及否定回执，摘要对齐交接中的示例和状态处理。临时工具不随套件分发。未增加持久变量或运行时依赖。真实模型和工时数据仍待采集。

[KIT-700C 本地计量](docs/verification/KIT-700C.md) 精简项目规范并保留强制门禁。brief 指纹新增根架构文档，select 仅去重本地建议，失效回退完整回归。metrics 区分来源、验收口径、缓存和返工，真实收益未知。无新增运行依赖或持久变量。[KIT-700D](docs/archive/KIT-700D.md) 确认根指纹无法反映子目录规则变化，须独立核对。

[KIT-700E](docs/verification/KIT-700E.md) 为 modules 增加可选 --fingerprints 和 --compare。根 brief 保持原语义，子规则须独立核对。默认调用兼容保留的旧辅助脚本。共享规则只在一次命令内复用，禁止依据差异跳过必读规则、授权或验证。无新增运行依赖或持久变量，真实模型和工时收益未知。

[KIT-700F / G](docs/verification/KIT-700F.md) 支持按目标选择技能读取方式。sync_ai_rules.py --skill-mode on-demand 需先在临时项目预览，--check-shared 只读核对选定目标与本地提交。默认派生文件不变。模式保存在项目私有清单，不增加运行依赖或持久变量。见[决策](docs/decisions/ADR-700F.md)和[干净检出复核](docs/archive/KIT-700H.md)。完整接入还须核对项目资料，实际模型与工时收益未知。

[KIT-700I 至 K](docs/verification/KIT-700I.md) 增加 sync_ai_rules.py --check-project 核对工作区、暂存区和同一提交的十份资料。团队有独立审核预期时，另用 lifecycle.py check --expect-feedback-sha256 核对改进记录。旧命令和已有 CI 不自动启用，未新增依赖或持久变量。见[决策](docs/decisions/ADR-700I.md)。真实模型和工时收益仍未知。

[KIT-700L / M](docs/verification/KIT-700L.md) 已核对两类 CI 和人工审批边界。生产追溯按目标提交核实反馈及阶段文件，不再把工作区丢失等同从未启用。FIX-700M 经独立复核关闭。团队要求独立反馈预期时显式执行[清单](docs/verification/KIT-700L-checklist.md)。本地验证完成，无新依赖或持久变量，当时等待托管验证授权，后续结果见本页发布事实。

## v6.0.1 历史

PR #12 已合并，正式提交 f8c371e。[KIT-601](docs/archive/KIT-601.md) 将交接检查器纳入登记比对，并为项目升级增加严格交接预检。完整项目的检查范围为 13 项。迁移前保全未登记文件。无新依赖或持久变量。当前仅记录源码能力。

## v6.0.0 历史

[KIT-600](docs/archive/KIT-600.md) 增加严格交接、发布依据核验和 CI 检查。新项目从 TASK-1 开始。无新依赖或持久变量。见[迁移说明](README_AI_KIT.md)。本页描述源码，发布状态另按对应的 main 提交、双平台运行和正式目录核实。下方保留各阶段历史。

## 2026-12-18 · v5.5.0 正式基线

[PR #9](https://github.com/j3com/AegisFlowAIKiT/pull/9) 已合并。正式提交 d999289 包含 v5.4.2 的验证修订。详见[v5.5.0 发布记录](docs/verification/BASELINE-5.5.0.md)。新检出不会自动安装或升级既有项目。

## 历史阶段 · v5.5.0 本地候选

[KIT-550](docs/archive/KIT-550.md) 从 v5.4.2 本地修订继续。风险与影响共用范围，体检分场景运行，交接检查只读。未添加第三方依赖或持久环境变量。[本机验证](docs/verification/KIT-542-550.md) 通过。视觉需求与最高风险分别判定，发版体检检查输入格式，交接按表头读取状态。候选验证时尚未切换默认入口。

## 历史阶段 · v5.4.2 本地候选

[KIT-542](docs/archive/KIT-542.md) 加强签收、跳过项、CTest 配置和追溯预检。当时使用 v5.4.1 正式入口，未引入外部依赖或持久环境变量。测试使用临时项目与独立用户目录。

## 2026-12-18 · v5.4.1

[KIT-540L](版本说明.md) 限于测试页面与文档。正常页和 404 页均声明内联图标。生成项目的 UI 检查脚本、审批流程、依赖和环境配置保持不变。发布前应核对 main 的对应提交和双平台检查，使用本版独立目录，不覆盖旧版。

## 2026-12-18 · v5.4.0 正式基线

- [正式发布及复核记录](docs/verification/BASELINE-5.4.0.md) 包含合并提交、双平台结果、目录清单摘要和只读核对方法。当前任务见[交接卡](TASK_CONTEXT.md)。
- 源码维护与独立版本目录遵循[发布流程](ARCHITECTURE.md)。历史 v5.3.1 已引入[来源保护](docs/decisions/ADR-530C.md)。v5.4.0 增加风险范围、生产审批和交付证据的核验，升级先看[版本说明](版本说明.md)。
- [套件工作流](.github/workflows/kit-regression.yml) 和接入项目的工作流各自验证。新增环境变量 AI_KIT_RISK_EVENT 仅在生成项目的相关作业中临时传递，不持久设置。维护文档更新没有引入依赖。
- 仓库共享发布事实与复核步骤。个人安装路径、全局快照、隔离测试输出和会话记录保存在本机。仓库不会自动配置新机器。

## 历史记录

[维护目录建立](docs/archive/KIT-530A.md) · [默认入口决策](docs/decisions/ADR-530B.md) · [套件 CI 首次验证](docs/verification/KIT-530CD.md)

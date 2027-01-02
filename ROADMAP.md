# AegisFlowAIKiT 路线

旧验收条件前的编号为功能分组，按版本列核对。verified 仅代表本地用例验证，产品发布、服务与客户签收另计。

用 $roadmap 维护。每个验收点一行，状态 planned / active / blocked / verified。空表只允许初始化，发布须有目标版本和可核验的实现、测试。示例见 templates/LIFECYCLE.md。

|版本|需求|任务|状态|验收条件|实现|测试|用例文件#标识|
|---|---|---|---|---|---|---|---|
|7.0.0|REQ-1|KIT-700|verified|5.4.2 验收矛盾拒绝|templates/deploy/acceptance.py|TEST-1|tests/test_validation.py#test_conflicting_signoff|
|7.0.0|REQ-2|KIT-700|verified|5.4.2 统计跳过与执行数|templates/deploy/test_counts.py|TEST-2|tests/test_validation.py#test_junit_skips|
|7.0.0|REQ-3|KIT-700|verified|5.4.2 CTest多配置选择|templates/verify.py|TEST-3|tests/test_validation.py#test_cmake_config|
|7.0.0|REQ-4|KIT-700|verified|5.4.2 追溯预检拒绝错版|templates/deploy/quality_gate.py|TEST-4|tests/test_validation.py#test_trace_preflight|
|7.0.0|REQ-5|KIT-700|verified|5.5.0 风险按路径分级|templates/deploy/risk.py|TEST-5|tests/test_governance_tools.py#test_risk_paths|
|7.0.0|REQ-6|KIT-700|verified|5.5.0 体检按场景执行|doctor_release.py|TEST-6|tests/test_governance_tools.py#test_doctor_modes|
|7.0.0|REQ-7|KIT-700|verified|5.5.0 变更影响与风险范围一致|templates/deploy/risk.py|TEST-7|tests/test_governance_tools.py#test_impact|
|7.0.0|REQ-8|KIT-700|verified|5.5.0 交接发现状态矛盾|templates/context_check.py|TEST-8|tests/test_governance_tools.py#test_context|
|7.0.0|REQ-9|KIT-700|verified|6.1.0 只读接入对比并保留手改|templates/portfolio.py|TEST-9|tests/test_lifecycle.py#test_adopt|
|7.0.0|REQ-10|KIT-700|verified|6.1.0 子项目继承下限并隔离范围|templates/portfolio.py|TEST-10|tests/test_lifecycle.py#test_modules|
|7.0.0|REQ-11|KIT-700|verified|6.2.0 Git与SVN识别修订和改动|templates/portfolio.py|TEST-11|tests/test_lifecycle.py#test_revisions|
|7.0.0|REQ-12|KIT-700|verified|6.3.0 多仓锁版联合验证和逆序回退|templates/portfolio.py|TEST-12|tests/test_lifecycle.py#test_system|
|7.0.0|REQ-13|KIT-700|verified|6.4.0 并行任务冲突与交叉评审|templates/portfolio.py|TEST-13|tests/test_lifecycle.py#test_claims|
|7.0.0|REQ-14|KIT-700|verified|6.5.0 依赖清单及离线漏洞审批|templates/portfolio.py|TEST-14|tests/test_lifecycle.py#test_dependencies|
|7.0.0|REQ-15|KIT-700|verified|5.4.0 交付证据留存审查|templates/deploy/evidence_review.py|TEST-15|tests/test_assurance.py#test_retention_review|
|7.0.0|REQ-16|KIT-700|verified|6.6.0 隔离恢复核实数据与时间目标|templates/portfolio.py|TEST-16|tests/test_lifecycle.py#test_recovery|
|7.0.0|REQ-17|KIT-700|verified|6.7.0 阶段状态汇总及风险阻断|templates/lifecycle.py|TEST-17|tests/test_lifecycle.py#test_state|
|7.0.0|REQ-18|KIT-700|verified|6.8.0 提交到验收双向追溯|templates/lifecycle.py|TEST-18|tests/test_lifecycle.py#test_trace|
|7.0.0|REQ-19|KIT-700|verified|7.0.0 运维纠正和退役顺序约束|templates/lifecycle.py|TEST-19|tests/test_lifecycle.py#test_retire|
|7.0.0|REQ-20|KIT-700|verified|7.0.0 路线随项目接入并阻断遗漏|templates/lifecycle.py|TEST-20|tests/test_lifecycle.py#test_roadmap|
|7.0.0|REQ-21|KIT-700|verified|7.0.0 复现到纠正及防复发|templates/lifecycle.py|TEST-21|tests/test_lifecycle.py#test_improve|
|7.0.0|REQ-22|KIT-700|verified|7.0.0 限长续接与未变去重|templates/lifecycle.py|TEST-22|tests/test_lifecycle.py#test_brief|
|7.0.0|REQ-23|KIT-700C|verified|精简项目规范并保留门禁与技能入口|common/kit.py|TEST-23|tests/test_lifecycle.py#test_efficiency_rules|
|7.0.0|REQ-24|KIT-700C|verified|架构文档漂移使摘要失效|templates/lifecycle.py|TEST-24|tests/test_lifecycle.py#test_efficiency_fingerprint|
|7.0.0|REQ-25|KIT-700C|verified|局部用例去重与失效回退|templates/lifecycle.py|TEST-25|tests/test_lifecycle.py#test_efficiency_select|
|7.0.0|REQ-26|KIT-700C|verified|同口径计量及无样本未知|templates/lifecycle.py|TEST-26|tests/test_lifecycle.py#test_efficiency_metrics|
|7.0.0|REQ-27|KIT-700E|verified|模块规则指纹绑定路径顺序内容和治理强度|templates/portfolio.py|TEST-27|tests/test_lifecycle.py#test_module_fingerprints|
|7.0.0|REQ-28|KIT-700E|verified|隔离同名模块并拒绝无效快照|templates/portfolio.py|TEST-28|tests/test_lifecycle.py#test_module_snapshot_boundaries|
|7.0.0|REQ-29|KIT-700E|verified|兼容旧调用并只读输出模块变化|templates/lifecycle.py|TEST-29|tests/test_lifecycle.py#test_module_snapshot_cli|
|7.0.0|REQ-30|KIT-700F|verified|按需展开五类同步入口并保留默认输出|templates/sync.py|TEST-30|tests/test_kit.py#test_sync_on_demand|
|7.0.0|REQ-31|KIT-700F|verified|按目标保存同步选择并支持恢复和清理|common/kit.py|TEST-31|tests/test_kit.py#test_sync_mode_scope|
|7.0.0|REQ-32|KIT-700F|verified|识别缺失和复用技能并拒绝命名冲突|common/kit.py|TEST-32|tests/test_kit.py#test_sync_skill_sources|
|7.0.0|REQ-33|KIT-700G|verified|只读核对已提交按需入口和技能内容|sync_ai_rules.py|TEST-33|tests/test_kit.py#test_sync_shared_commit|
|7.0.0|REQ-34|KIT-700G|verified|按目标识别未入库和手改的技能引用|common/kit.py|TEST-34|tests/test_kit.py#test_sync_shared_ignored|
|7.0.0|REQ-35|KIT-700I|verified|完整资料逐项缺失及现有共享检查兼容|sync_ai_rules.py|TEST-35|tests/test_kit.py#test_check_project_materials|
|7.0.0|REQ-36|KIT-700I|verified|无私有登记只读比对本地提交和工作区|common/git_ops.py|TEST-36|tests/test_kit.py#test_check_project_checkout|
|7.0.0|REQ-37|KIT-700I|verified|拒绝无效文本和冲突选项|sync_ai_rules.py|TEST-37|tests/test_kit.py#test_check_project_boundaries|
|7.0.0|REQ-38|KIT-700J|verified|按独立摘要阻断漏交及替换的反馈记录|templates/lifecycle.py|TEST-38|tests/test_lifecycle.py#test_feedback_pin|
|7.0.0|REQ-39|KIT-700J|verified|反馈按原始字节核对并保留重复字段检查|templates/lifecycle.py|TEST-39|tests/test_lifecycle.py#test_feedback_pin_boundaries|
|7.0.0|REQ-40|KIT-700K|verified|识别仅暂存的资料差异和局部换行改动|common/git_ops.py|TEST-40|tests/test_kit.py#test_check_project_index|
|7.0.0|REQ-41|KIT-700M|verified|生产审批拒绝缺失的已提交反馈和阶段记录|templates/deploy/quality_gate.py|TEST-41|tests/test_validation.py#test_committed_lifecycle_deletion|
|7.0.1|REQ-42|KIT-701|verified|拒绝任一计量侧与批次来源冲突|templates/lifecycle.py|TEST-42|tests/test_lifecycle.py#test_metrics_point_source|
|7.0.1|REQ-43|KIT-701|verified|拒绝任一计量侧与样本任务冲突|templates/lifecycle.py|TEST-43|tests/test_lifecycle.py#test_metrics_point_task|
|7.0.1|REQ-44|KIT-701B|verified|回执必须明确且一致指向通过的用例|templates/lifecycle.py|TEST-44|tests/test_lifecycle.py#test_evidence_guard_feedback|
|7.0.1|REQ-45|KIT-701B|verified|阶段清单仅接受不重复的本版测试编号数组|templates/lifecycle.py|TEST-45|tests/test_lifecycle.py#test_evidence_guard_events|
|7.0.1|REQ-46|KIT-701B|verified|提交按完整点分任务编号追溯|templates/portfolio.py|TEST-46|tests/test_lifecycle.py#test_evidence_guard_trace|
|7.2.0|REQ-47|KIT-720|verified|Git 严格追溯拒绝未提交的证据|templates/portfolio.py|TEST-47|tests/test_lifecycle.py#test_evolution_trace|
|7.2.0|REQ-48|KIT-720|verified|npm 安装信息变化须重新审批|templates/portfolio.py|TEST-48|tests/test_lifecycle.py#test_evolution_dependencies|
|7.2.0|REQ-49|KIT-720|verified|同次去重与新运行复发关联|templates/lifecycle.py|TEST-49|tests/test_lifecycle.py#test_evolution_recurrence|
|7.2.0|REQ-50|KIT-720|verified|版本依据与成功测试标识一致|tests/run_without_archives.py|TEST-50|tests/test_runner.py#test_evolution_ids|
|7.2.0|REQ-51|KIT-720|verified|分层配对计量含失败和缺口|templates/lifecycle.py|TEST-51|tests/test_lifecycle.py#test_evolution_study|
|7.2.0|REQ-52|KIT-720|verified|按需读取遇到失效回退全量|templates/lifecycle.py|TEST-52|tests/test_lifecycle.py#test_evolution_read_plan|
|7.2.0|REQ-53|KIT-720|verified|两项目离线经验提案及撤回演练|templates/lifecycle.py|TEST-53|tests/test_lifecycle.py#test_evolution_exchange|
|7.2.0|REQ-54|KIT-720|verified|隔离交付与服务失败恢复演练|tests/test_validation.py|TEST-54|tests/test_validation.py#test_evolution_pilot|
|7.2.1|REQ-55|KIT-721A|verified|按同一时钟拒绝未来恢复并核对保留期|templates/portfolio.py|TEST-55|tests/test_lifecycle.py#test_recovery_clock|
|7.2.1|REQ-56|KIT-721A|verified|输入及回执缺省兼容且显式用途只允许 completed|templates/portfolio.py|TEST-56|tests/test_lifecycle.py#test_recovery_purpose|
|7.2.1|REQ-57|KIT-721A|verified|命令行保持旧成功输出并拒绝计划和未来恢复|templates/portfolio.py|TEST-57|tests/test_lifecycle.py#test_recovery_cli|
|7.3.0|REQ-58|KIT-730|verified|退役单项与综合回执绑定用途、版本、修订和完成结果|templates/lifecycle.py|TEST-58|tests/test_lifecycle.py#test_retirement_receipts|
|7.3.0|REQ-59|KIT-730|verified|状态、发布与带事件追溯一致拒绝无效退役凭据|templates/lifecycle.py|TEST-59|tests/test_lifecycle.py#test_retirement_commands|
|7.3.0|REQ-60|KIT-730|verified|多仓旧顺序标明未验证，在线模式核对固定提交与过渡组合|templates/portfolio.py|TEST-60|tests/test_lifecycle.py#test_online_rollback|
|7.3.0|REQ-61|KIT-730|verified|回退目标不兼容、缺失契约和依赖环均拒绝|templates/portfolio.py|TEST-61|tests/test_lifecycle.py#test_rollback_graph|
|7.3.0|REQ-62|KIT-730|verified|Python 离线清单约束名称、固定版本、许可、来源与摘要|templates/portfolio.py|TEST-62|tests/test_lifecycle.py#test_python_inventory|
|7.3.0|REQ-63|KIT-730|verified|Python 变更绑定扫描与审批，旧 npm 行为兼容|templates/portfolio.py|TEST-63|tests/test_lifecycle.py#test_python_review|
|7.3.0|REQ-64|KIT-730|verified|新契约命令可检测旧版与脚本不匹配|templates/lifecycle.py|TEST-64|tests/test_lifecycle.py#test_contract_guard|
|7.3.1|REQ-65|KIT-731|verified|失效与混合映射保留关联文件和目录规则|templates/lifecycle.py|TEST-65|tests/test_lifecycle.py#test_read_plan_invalid_routes|
|7.3.1|REQ-66|KIT-731|verified|缺失、越界及不可解码的映射材料阻断计划|templates/lifecycle.py|TEST-66|tests/test_lifecycle.py#test_read_plan_unavailable|
|7.3.1|REQ-67|KIT-731|verified|计划遵守摘要预算及截断回退，保留原默认值|templates/lifecycle.py|TEST-67|tests/test_lifecycle.py#test_read_plan_budget|
|7.3.1|REQ-68|KIT-731|verified|含 NUL 的必读和可选材料均拒绝|templates/lifecycle.py|TEST-68|tests/test_lifecycle.py#test_read_plan_text|
|7.3.2|REQ-69|KIT-732|verified|交接异常停止，缺阶段例外不得覆盖其他错误|templates/lifecycle.py|TEST-69|tests/test_lifecycle.py#test_read_plan_handoff|
|7.3.2|REQ-70|KIT-732|verified|保留当前任务卡和各级规则并核对指纹|templates/context_check.py|TEST-70|tests/test_lifecycle.py#test_read_plan_task_cards|
|7.3.2|REQ-71|KIT-732|verified|拒绝缺失、不安全或无效的活动卡|templates/context_check.py|TEST-71|tests/test_lifecycle.py#test_read_plan_link_errors|
|7.3.2|REQ-72|KIT-732|verified|阻塞有恢复条件或仅缺阶段时全读|templates/lifecycle.py|TEST-72|tests/test_lifecycle.py#test_read_plan_blocked_legacy|
|7.3.3|REQ-73|KIT-733|verified|多原件示例可运行且缺件停止|templates/LIFECYCLE.md|TEST-73|tests/test_lifecycle.py#test_read_plan_approval_example|
|7.3.3|REQ-74|KIT-733|verified|技能要求逐项核对并覆盖漏填与误列可选边界|templates/skills/roadmap.md|TEST-74|tests/test_lifecycle.py#test_read_plan_approval_scope|
|7.3.4|REQ-75|KIT-734|verified|首页预览无写入并完成登记和首任务核对|README.md|TEST-75|tests/test_user_docs.py#test_quick_start|
|7.3.4|REQ-76|KIT-734|verified|四组接入与管理示例先预览|README_AI_KIT.md|TEST-76|tests/test_user_docs.py#test_setup_preview|
|7.3.4|REQ-77|KIT-734|verified|版本能力表与当前版及正式历史一致|版本说明.md|TEST-77|tests/test_user_docs.py#test_version_history|
|7.3.4|REQ-78|KIT-734|verified|用户文档的交付链接和标题可达|templates/deploy/GOVERNANCE.md|TEST-78|tests/test_user_docs.py#test_guide_links|
|7.3.5|REQ-79|KIT-735|verified|接入指南给出项目内正式目录和核对命令|README_AI_KIT.md|TEST-79|tests/test_user_docs.py#test_distribution_layout|
|7.3.5|REQ-80|KIT-735|verified|能力表保留版本目录迁移和追溯说明|版本说明.md|TEST-80|tests/test_user_docs.py#test_distribution_history|
|7.3.6|REQ-81|KIT-736|verified|三种套件位置的首页命令均预览和登记到独立的用户目录|README.md|TEST-81|tests/test_user_docs.py#test_quick_start_locations|
|7.3.6|REQ-82|KIT-736|verified|升级时提示找回旧示例并明确备份及恢复办法|README_AI_KIT.md|TEST-82|tests/test_user_docs.py#test_quick_start_migration|
|7.4.0|REQ-83|KIT-740|verified|计量按整数毫秒汇总并输出秒差|templates/lifecycle.py|TEST-83|tests/test_lifecycle.py#test_metrics_elapsed|
|7.4.0|REQ-84|KIT-740|verified|分别汇总全部观测、成功配对和差值中位数|templates/lifecycle.py|TEST-84|tests/test_lifecycle.py#test_study_elapsed|
|7.4.0|REQ-85|KIT-740|verified|失败及缺侧的已观测耗时不得缺失或非法|templates/lifecycle.py|TEST-85|tests/test_lifecycle.py#test_study_elapsed_invalid|
|7.4.0|REQ-86|KIT-740|verified|精细耗时可显式要求，旧批次默认兼容|templates/lifecycle.py|TEST-86|tests/test_lifecycle.py#test_elapsed_cli|
|7.4.0|REQ-87|KIT-740|verified|可选材料去重并分别统计推迟读取的文件与字符|templates/lifecycle.py|TEST-87|tests/test_lifecycle.py#test_read_plan_counts|
|7.4.0|REQ-88|KIT-740|verified|说明复用或完整读取的原因且不放宽门禁|templates/lifecycle.py|TEST-88|tests/test_lifecycle.py#test_read_plan_reasons|
|7.4.1|REQ-89|KIT-741|verified|批次计时口径继承并拒绝显式冲突|templates/lifecycle.py|TEST-89|tests/test_lifecycle.py#test_time_basis_metrics|
|7.4.1|REQ-90|KIT-741|verified|校验失败及缺侧观测并保留配对口径|templates/lifecycle.py|TEST-90|tests/test_lifecycle.py#test_time_basis_study|
|7.4.1|REQ-91|KIT-741|verified|拒绝非法或仅嵌套声明并兼容旧输入|templates/lifecycle.py|TEST-91|tests/test_lifecycle.py#test_time_basis_invalid|
|7.4.1|REQ-92|KIT-741|verified|显式要求时间口径且与毫秒开关独立|templates/lifecycle.py|TEST-92|tests/test_lifecycle.py#test_time_basis_cli|
|7.4.2|REQ-93|KIT-742|verified|普通阶段拒绝显式计划或失败并兼容缺省字段|templates/lifecycle.py|TEST-93|tests/test_lifecycle.py#test_stage_receipts|
|7.4.2|REQ-94|KIT-742|verified|状态、事件追溯与发布复核一致拦截非法阶段|templates/lifecycle.py|TEST-94|tests/test_lifecycle.py#test_stage_receipt_commands|
|7.4.2|REQ-95|KIT-742|verified|npm 新旧清单不得指向同一文件或硬链接|templates/portfolio.py|TEST-95|tests/test_lifecycle.py#test_npm_previous_identity|
|7.4.2|REQ-96|KIT-742|verified|拦截非法阶段且不生成生产审批草稿|templates/lifecycle.py|TEST-96|tests/test_validation.py#test_stage_receipt_drafts|
|7.4.2|REQ-97|KIT-742|verified|多条件签收拒绝明确否定与零通过证据|templates/deploy/acceptance.py|TEST-97|tests/test_validation.py#test_signoff_negations|
|7.4.2|REQ-98|KIT-742|verified|测试统计逐层拒绝重复键且与顺序无关|templates/deploy/test_counts.py|TEST-98|tests/test_validation.py#test_test_result_duplicate_keys|
|7.4.2|REQ-99|KIT-742|verified|签收原件拒绝重复键和矛盾证据并保留正常路径|templates/deploy/kit_core.py|TEST-99|tests/test_assurance.py#test_signoff_raw_records|
|7.5.0|REQ-100|KIT-750|verified|从共享声明和角色识别技术栈与治理下限|templates/evolution.py|TEST-100|tests/test_evolution.py#test_project_profile|
|7.5.0|REQ-101|KIT-750|verified|优先显示同目录反馈和未解决复发并保留门禁|templates/evolution.py|TEST-101|tests/test_evolution.py#test_scope_and_recurrence|
|7.5.0|REQ-102|KIT-750|verified|本地正反例、证据和独立审核约束试验|templates/evolution.py|TEST-102|tests/test_evolution.py#test_trial_and_review|
|7.5.0|REQ-103|KIT-750|verified|依据过期或资料变化暂停复用并支持审查撤回|templates/evolution.py|TEST-103|tests/test_evolution.py#test_reuse_and_withdraw|
|7.5.0|REQ-104|KIT-750|verified|公开资料目录默认离线且限定目标|templates/frontier.py|TEST-104|tests/test_frontier.py#test_catalog|
|7.5.0|REQ-105|KIT-750|verified|显式单个来源更新仅输出可比较元数据|templates/frontier.py|TEST-105|tests/test_frontier.py#test_snapshot|
|7.5.0|REQ-106|KIT-750|verified|拒绝越界目标、重定向、超限和超时|templates/frontier.py|TEST-106|tests/test_frontier.py#test_boundaries|
|7.5.0|REQ-107|KIT-750|verified|项目安装后可离线复盘且不写入项目|common/kit.py|TEST-107|tests/test_evolution.py#test_generated_loop|
|7.5.0|REQ-108|KIT-750|verified|补齐百分比、用例数量及零失败签收对照|templates/deploy/acceptance.py|TEST-108|tests/test_validation.py#test_signoff_rate_counts|
|7.5.0|REQ-109|KIT-750|verified|本项目实践经新反馈自动暂停并要求重评|templates/lifecycle.py|TEST-109|tests/test_evolution.py#test_local_practice|
|7.5.0|REQ-110|KIT-750A|verified|交接冲突拒绝并隔离历史任务和阻塞状态|templates/evolution.py|TEST-110|tests/test_evolution.py#test_scoped_handoff|
|7.5.0|REQ-111|KIT-750A|verified|同一实现及共用用例继承风险并排除角色示例|templates/evolution.py|TEST-111|tests/test_evolution.py#test_shared_implementation|
|7.5.0|REQ-112|KIT-750A|verified|无关实现不展开、重复读取有界、建议支持翻页|templates/evolution.py|TEST-112|tests/test_evolution.py#test_scoped_reading|
|7.5.0|REQ-113|KIT-750B|verified|显式登记同时核对两个项目改进助手且保留旧范围|common/registration.py|TEST-113|tests/test_kit.py#test_registration_evolution|
|7.5.0|REQ-114|KIT-750B|verified|拒绝同名未登记助手与独立组件并提示保留原件|common/kit.py|TEST-114|tests/test_kit.py#test_registration_evolution_collision|
|7.5.0|REQ-115|KIT-750D|verified|按实际质量配置及回退规则计算建议并重评|templates/evolution.py|TEST-115|tests/test_evolution.py#test_effective_quality|
|7.5.0|REQ-116|KIT-750D|verified|组合栈和角色在共享声明、建议和登记中一致|common/shipping.py|TEST-116|tests/test_kit.py#test_evolution_profiles|
|7.5.0|REQ-117|KIT-750D|verified|拒绝无效的规则目录、二进制映射和非文本材料|templates/evolution.py|TEST-117|tests/test_evolution.py#test_basis_materials|
|7.5.0|REQ-118|KIT-750D|verified|实践需可读且用例结论唯一明确|templates/evolution.py|TEST-118|tests/test_evolution.py#test_practice_receipts|
|7.5.0|REQ-119|KIT-750D|verified|按本地技术来源回执判断能否复用，禁止自动续期|templates/evolution.py|TEST-119|tests/test_evolution.py#test_source_reports|
|7.5.0|REQ-120|KIT-750D|verified|来源回执核对固定入口、状态、时间及重复记录|templates/frontier.py|TEST-120|tests/test_frontier.py#test_saved_report|
|7.5.0|REQ-121|KIT-750F|verified|反馈、跨项目经验和协作认领拒绝无效或同名审核人|templates/lifecycle.py|TEST-121|tests/test_lifecycle.py#test_review_names|
|7.5.0|REQ-122|KIT-750F|verified|采纳与撤回核对规范化审核标识且保留中文名称|templates/evolution.py|TEST-122|tests/test_evolution.py#test_practice_reviewers|
|7.5.0|REQ-123|KIT-750F|verified|实践关联的显式输入和上级规则变化后暂停复用|templates/evolution.py|TEST-123|tests/test_evolution.py#test_dependency_basis|
|7.5.0|REQ-124|KIT-750F|verified|按声明定位跨目录共享依赖、风险和用例，按需读取|templates/evolution.py|TEST-124|tests/test_evolution.py#test_dependency_scope|
|7.5.0|REQ-125|KIT-750F|verified|拒绝越界、重复、过多、失效及不可读的实践输入|templates/evolution.py|TEST-125|tests/test_evolution.py#test_dependency_boundaries|
|7.5.0|REQ-126|KIT-750F|verified|未登记的相邻变更要求重评，旧建议不能覆盖当前风险|templates/evolution.py|TEST-126|tests/test_evolution.py#test_unmapped_neighbor|
|7.5.0|REQ-127|KIT-750F|verified|新旧脚本混用时停止协作审核与实践建议，保留无关命令|templates/lifecycle.py|TEST-127|tests/test_lifecycle.py#test_review_pairing|
|7.5.0|REQ-128|KIT-750G|verified|来源登记和手工观察与离线回执一致提示其他任务|templates/evolution.py|TEST-128|tests/test_evolution.py#test_source_scope|
|7.5.0|REQ-129|KIT-750G|verified|跨任务核对到期边界、反馈优先级及撤回|templates/evolution.py|TEST-129|tests/test_evolution.py#test_source_expiry|
|7.5.0|REQ-130|KIT-750G|verified|来源提醒仅核验记录，按原任务再查实现与辅助输入|templates/evolution.py|TEST-130|tests/test_evolution.py#test_source_reading|
|7.5.0|REQ-131|KIT-750G|verified|按需汇总最新采纳的来源、重评数和最早到期日|templates/evolution.py|TEST-131|tests/test_evolution.py#test_source_review|
|7.5.0|REQ-132|KIT-750H|verified|识别根决定账本及其别名，阻止实践自引用|templates/evolution.py|TEST-132|tests/test_evolution.py#test_ledger_dependency|
|7.5.0|REQ-133|KIT-750H|verified|保留旧决定的核对与撤回，修正依据后允许后继|templates/evolution.py|TEST-133|tests/test_evolution.py#test_ledger_withdrawal|
|7.5.0|REQ-134|KIT-750H|verified|按实际 Git 变化核对根目录、来源输入与相邻文件|templates/evolution.py|TEST-134|tests/test_evolution.py#test_root_neighbors|
|7.5.0|REQ-135|KIT-750H|verified|识别项目档案、反馈与实践原件指向决定账本的情况|templates/evolution.py|TEST-135|tests/test_evolution.py#test_ledger_evidence_aliases|
|7.5.0|REQ-136|KIT-750H|verified|共享输入失效时隔离撤回复核与其他路线的依据重算|templates/evolution.py|TEST-136|tests/test_evolution.py#test_shared_withdrawal|
|7.5.0|REQ-137|KIT-750I|verified|显式提案核对目标风险并保留当前任务|templates/evolution.py|TEST-137|tests/test_evolution.py#test_proposal_risk|
|7.5.0|REQ-138|KIT-750I|verified|按实际路径识别变更，邻项不得遗漏主实现风险|templates/evolution.py|TEST-138|tests/test_evolution.py#test_reported_spelling|
|7.5.0|REQ-139|KIT-750I|verified|复核任务必须能够在当前索引定位，保留撤回|templates/evolution.py|TEST-139|tests/test_evolution.py#test_unindexed_review|
|7.5.0|REQ-140|KIT-750I|verified|未映射的相邻变更和上级规则按对应实现核对风险，不依赖历史反馈|templates/evolution.py|TEST-140|tests/test_evolution.py#test_neighbor_risk|
|7.5.0|REQ-141|KIT-750J|verified|项目登记的来源回执跨会话复核，未登记保持原用法|templates/evolution.py|TEST-141|tests/test_evolution.py#test_pinned_report|
|7.5.0|REQ-142|KIT-750J|verified|登记与临时证据均能暂停采纳与复用，保留撤回和原期限|templates/evolution.py|TEST-142|tests/test_evolution.py#test_report_conflicts|
|7.5.0|REQ-143|KIT-750J|verified|核对登记文件、原始摘要、来源、字段与日期，失效停止|templates/evolution.py|TEST-143|tests/test_evolution.py#test_report_binding|
|7.5.0|REQ-144|KIT-750J|verified|生成项目可用本地回执重复核对，保留项目自管原件|templates/evolution.py|TEST-144|tests/test_evolution.py#test_installed_reports|
|7.5.0|REQ-145|KIT-750N|verified|严格分组校验批次、任务与两侧，保留无组旧输入及计时选项|templates/lifecycle.py|TEST-145|tests/test_measurement.py#test_strict_cohort|
|7.5.0|REQ-146|KIT-750N|verified|study 传递分组并覆盖失败及缺侧|templates/lifecycle.py|TEST-146|tests/test_measurement.py#test_study_cohort|
|7.5.0|REQ-147|KIT-750N|verified|按登记逐侧核对用量和凭据，人机两批只计一次|templates/lifecycle.py|TEST-147|tests/test_measurement.py#test_audit_receipts|
|7.5.0|REQ-148|KIT-750N|verified|单批保留失败成本、缺侧及未运行原因，空批无收益|templates/lifecycle.py|TEST-148|tests/test_measurement.py#test_audit_partition|
|7.5.0|REQ-149|KIT-750N|verified|同人扣除暂停并集，检查跨任务跨侧重叠与人员并行|templates/lifecycle.py|TEST-149|tests/test_measurement.py#test_audit_windows|
|7.5.0|REQ-150|KIT-750N|verified|逐侧合计后取整，保留旧分钟精度与未知状态|templates/lifecycle.py|TEST-150|tests/test_measurement.py#test_audit_precision|
|7.5.0|REQ-151|KIT-750N|verified|生成项目离线执行只读对账，拒绝无效选项和重复键|templates/lifecycle.py|TEST-151|tests/test_measurement.py#test_audit_cli|
|7.6.0|REQ-152|KIT-760|verified|按核验时刻的站点偏移核对跨日、闰年和历史补录|templates/deploy/acceptance.py|TEST-152|tests/test_site_clock.py#test_clock_calendar|
|7.6.0|REQ-153|KIT-760|verified|拒绝无效偏移、时间、用途、标识和部署绑定|templates/deploy/acceptance.py|TEST-153|tests/test_site_clock.py#test_clock_contract|
|7.6.0|REQ-154|KIT-760|verified|严格签收绑定三份原件，拒绝重复键、缺项与改写|templates/deploy/quality_gate.py|TEST-154|tests/test_site_clock.py#test_clock_binding|
|7.6.0|REQ-155|KIT-760|verified|保留旧签收与未通过项，严格预览不落盘|templates/deploy/acceptance.py|TEST-155|tests/test_site_clock.py#test_clock_compatibility|
|7.6.0|REQ-156|KIT-760|verified|启用前只读核对签收脚本登记，保留手改并提醒缺项|common/registration.py|TEST-156|tests/test_kit.py#test_registration_signoff|
|7.7.0|REQ-157|KIT-770|verified|显式三档规格独立于技术配置，预览无写入|common/documents.py|TEST-157|tests/test_documents.py#test_profiles|
|7.7.0|REQ-158|KIT-770|verified|默认升级及卸载保留项目既有工具、正文及冻结目录|common/documents.py|TEST-158|tests/test_documents.py#test_ownership|
|7.7.0|REQ-159|KIT-770|verified|增强登记检查实际工具及来源，手改时阻止升级|common/registration.py|TEST-159|tests/test_documents.py#test_registration|
|7.7.0|REQ-160|KIT-770|verified|拒绝重复标识、错误版本、越权字段和目标冲突|templates/documents/catalog.py|TEST-160|tests/test_documents.py#test_catalog|
|7.7.0|REQ-161|KIT-770|verified|同名分册保留相对层级，链接或来源变化须重验|templates/documents/catalog.py|TEST-161|tests/test_documents.py#test_render|
|7.7.0|REQ-162|KIT-770|verified|客户投影不包含内部资料，越权引用停止|templates/documents/catalog.py|TEST-162|tests/test_documents.py#test_filter|
|7.7.0|REQ-163|KIT-770|verified|拒绝危险路径、硬链接、外链及疑似凭据|templates/documents/catalog.py|TEST-163|tests/test_documents.py#test_boundary|
|7.7.0|REQ-164|KIT-770|verified|交付绑定审阅、软件与文档，目录可脱离项目验读|templates/deploy/delivery.py|TEST-164|tests/test_documents.py#test_archive|
|7.7.0|REQ-165|KIT-770|verified|直接交付保留五类阶段与复核要求|templates/deploy/delivery.py|TEST-165|tests/test_documents.py#test_promotion|
|7.7.0|REQ-166|KIT-770|verified|预览拒绝旧附件与保留文件及彼此重名|templates/deploy/delivery.py|TEST-166|tests/test_documents.py#test_legacy_paths|
|7.7.0|REQ-167|KIT-770|verified|同版异内容或占用时保留原件|templates/documents/catalog.py|TEST-167|tests/test_documents.py#test_frozen_identity|
|7.7.0|REQ-168|KIT-770|verified|接收端核验独立摘要及新增文件|templates/deploy/verify_package.py|TEST-168|tests/test_documents.py#test_receiving|
|7.7.0|REQ-169|KIT-770|verified|严格规格核对追溯、影响和恢复说明|templates/documents/catalog.py|TEST-169|tests/test_documents.py#test_strict|
|7.7.0|REQ-170|KIT-770B|verified|拒绝自有资料误登记、路径别名和重复字段，预览及写入均停止|common/file_ops.py|TEST-170|tests/test_documents.py#test_project_records|
|7.7.0|REQ-171|KIT-770B|verified|增强登记与升级共用所有权和原始摘要，卸载保留手改并允许重新接入|common/documents.py|TEST-171|tests/test_documents.py#test_tool_ownership|
|7.7.0|REQ-172|KIT-770B|verified|客户附件拒绝未选分册、图片和生成页副本，预留交付中心路径|templates/documents/catalog.py|TEST-172|tests/test_documents.py#test_reimport|
|7.7.0|REQ-173|KIT-770B|verified|制品也不得收录受众外原文副本|templates/deploy/delivery.py|TEST-173|tests/test_documents.py#test_payload_audience|
|7.7.0|REQ-174|KIT-770B|verified|接收强制独立双摘要，复验内置资料，容许跨平台排序但拒绝重复|templates/deploy/verify_package.py|TEST-174|tests/test_documents.py#test_external_pins|
|7.7.0|REQ-175|KIT-770B|verified|严格解析构建及部署证据重复字段并固定审阅日期格式|templates/deploy/quality_gate.py|TEST-175|tests/test_documents.py#test_receipt_fields|
|7.7.0|REQ-176|KIT-770B|verified|未启用分册的预览兼容原有单参数制品核验入口|templates/deploy/delivery.py|TEST-176|tests/test_documents.py#test_legacy_delivery_tools|
|7.7.0|REQ-177|KIT-770C|verified|项目显式启用三项技能并能按快照回退|common/kit.py|TEST-177|tests/test_documents.py#test_doc_skills|
|7.7.0|REQ-178|KIT-770C|verified|共享复用、按需同步、手改与冲突保护|common/governance.py|TEST-178|tests/test_documents.py#test_doc_skill_sync|
|7.7.0|REQ-179|KIT-770C|verified|未登记盘点只读且不执行项目脚本|common/documents.py|TEST-179|tests/test_documents.py#test_doc_inventory|
|7.7.0|REQ-180|KIT-770C|verified|草稿与工具漂移阻止审计通过|templates/documents/audit.py|TEST-180|tests/test_documents.py#test_doc_audit|
|7.7.0|REQ-181|KIT-770C|verified|分批金额变化命中七册，未知路径待审|templates/documents/audit.py|TEST-181|tests/test_documents.py#test_document_impact|
|7.7.0|REQ-182|KIT-770C|verified|仅输出已授权的实际章节|templates/documents/audit.py|TEST-182|tests/test_documents.py#test_document_impact_scope|
|7.7.0|REQ-183|KIT-770C|verified|拒绝过期映射、重复项和非法路径|templates/documents/audit.py|TEST-183|tests/test_documents.py#test_document_impact_invalid|
|7.7.0|REQ-184|KIT-770C|verified|只验读匹配首页，缺失和篡改不重建|templates/documents/main.py|TEST-184|tests/test_documents.py#test_documents_open|
|7.7.0|REQ-185|KIT-770C|verified|无技能和私有登记时仍可独立编制与检查|templates/documents/main.py|TEST-185|tests/test_documents.py#test_document_no_skills|
|7.7.0|REQ-186|KIT-770C|verified|保留两份既有输入，附件不得原样重收|common/documents.py|TEST-186|tests/test_documents.py#test_doc_reserved_inputs|
|7.7.0|REQ-187|KIT-770C|verified|拒绝登记类型歧义及配置冲突|common/documents.py|TEST-187|tests/test_documents.py#test_doc_registry_types|
|7.7.0|REQ-188|KIT-770C|verified|显式空参数和异常章节拒绝且不泄露|templates/documents/audit.py|TEST-188|tests/test_documents.py#test_doc_error_redaction|
|7.7.0|REQ-189|KIT-770C|verified|手改规则与无私有登记仍能检查共享缺项|common/kit.py|TEST-189|tests/test_documents.py#test_doc_shared_checkout|
|7.7.0|REQ-190|KIT-770C|verified|重名和空正文的共享技能需人工核对|common/governance.py|TEST-190|tests/test_documents.py#test_doc_duplicate_skills|
|7.7.0|REQ-191|KIT-770C|verified|五入口预览和错误退出码，Windows 包装与脚本一致|templates/documents/main.py|TEST-191|tests/test_documents.py#test_document_entrypoints|
|7.7.0|REQ-192|KIT-770C|verified|客户制品拦截变更单与映射原样副本|templates/documents/catalog.py|TEST-192|tests/test_documents.py#test_document_payload_inputs|
|7.7.0|REQ-193|KIT-770D|verified|计划稳定、受限盘点与显式授权|common/document_migration.py|TEST-193|tests/test_documents_migration.py#test_docs_plan|
|7.7.0|REQ-194|KIT-770D|verified|原地登记、独立备份、逆序恢复与重试|common/document_migration.py|TEST-194|tests/test_documents_migration.py#test_docs_in_place|
|7.7.0|REQ-195|KIT-770D|verified|目录、原件、目标或登记变化后停止|common/document_migration.py|TEST-195|tests/test_documents_migration.py#test_docs_stale|
|7.7.0|REQ-196|KIT-770D|verified|保留同字节未登记入口、未知资料及工具手改|common/document_migration.py|TEST-196|tests/test_documents_migration.py#test_docs_conflict|
|7.7.0|REQ-197|KIT-770D|verified|拒绝越界、别名、硬链接、缺页与超限|common/document_migration.py|TEST-197|tests/test_documents_migration.py#test_docs_input_limits|
|7.7.0|REQ-198|KIT-770D|verified|按全部受众验证原有引用并隐藏失败详情|common/document_migration.py|TEST-198|tests/test_documents_migration.py#test_docs_projection|
|7.7.0|REQ-199|KIT-770D|verified|原件权限变化使计划过期|common/document_migration.py|TEST-199|tests/test_documents_migration.py#test_docs_modes|
|7.7.0|REQ-200|KIT-770D|verified|恢复保留后续手改并校验两组备份|common/document_migration.py|TEST-200|tests/test_documents_migration.py#test_docs_later_edits|
|7.7.0|REQ-201|KIT-770D|verified|模拟登记与恢复中断后重试|common/document_migration.py|TEST-201|tests/test_documents_migration.py#test_docs_interrupted|
|7.7.0|REQ-202|KIT-770D|verified|备份失败不改目标|common/document_migration.py|TEST-202|tests/test_documents_migration.py#test_docs_backup_failure|
|7.7.0|REQ-203|KIT-770D|verified|卸载保留项目自有分册与历史|common/document_migration.py|TEST-203|tests/test_documents_migration.py#test_docs_uninstall|
|7.7.0|REQ-204|KIT-770D|verified|拒绝别名与空项目配置|common/document_migration.py|TEST-204|tests/test_documents_migration.py#test_docs_alias_registration|
|7.7.0|REQ-205|KIT-770D|verified|关键门禁手改需先复核|common/document_migration.py|TEST-205|tests/test_documents_migration.py#test_docs_gate|
|7.7.0|REQ-206|KIT-770D|verified|同字节重建的用户文件必须保留|common/document_migration.py|TEST-206|tests/test_documents_migration.py#test_docs_identity|
|7.7.0|REQ-207|KIT-770D|verified|代码示例不作为实际引用|templates/documents/catalog.py|TEST-207|tests/test_documents_migration.py#test_docs_reference_examples|
|7.7.0|REQ-208|KIT-770D|verified|拒绝迁移缩写和重复根目录|manage_ai_kit.py|TEST-208|tests/test_documents_migration.py#test_docs_ambiguous_args|
|7.7.0|REQ-209|KIT-770D|verified|拒绝迁移备份经改名附件回流|templates/documents/catalog.py|TEST-209|tests/test_documents_migration.py#test_docs_backup_projection|
|7.7.0|REQ-210|KIT-770D|verified|第二份备份中断后可重新执行|common/document_migration.py|TEST-210|tests/test_documents_migration.py#test_docs_backup_retry|
|7.7.0|REQ-211|KIT-770D|verified|备份原件改名为客户分册仍拒绝|templates/documents/catalog.py|TEST-211|tests/test_documents_migration.py#test_docs_backup_as_book|
|7.7.0|REQ-212|KIT-770D|verified|工具快照额外字段须在恢复写入前拒绝|common/document_migration.py|TEST-212|tests/test_documents_migration.py#test_docs_backup_integrity|
|7.7.0|REQ-213|KIT-770D|verified|禁止跨项目使用计划或产品不一致|common/document_migration.py|TEST-213|tests/test_documents_migration.py#test_docs_project_binding|
|7.7.0|REQ-214|KIT-770D|verified|标准与严格分册升级恢复保持原件|common/document_migration.py|TEST-214|tests/test_documents_migration.py#test_docs_gate_profiles|
|7.7.0|REQ-215|KIT-770E|verified|Web 岗位与交易证据交付恢复|common/documents.py|TEST-215|tests/test_document_stacks.py#test_docs_web|
|7.7.0|REQ-216|KIT-770E|verified|后端接口与幂等证据交付恢复|common/documents.py|TEST-216|tests/test_document_stacks.py#test_docs_backend|
|7.7.0|REQ-217|KIT-770E|verified|Android 权限与真机证据交付恢复|common/documents.py|TEST-217|tests/test_document_stacks.py#test_docs_android|
|7.7.0|REQ-218|KIT-770E|verified|机器人命令及物理结果分开验读|common/documents.py|TEST-218|tests/test_document_stacks.py#test_docs_robot|
|7.7.0|REQ-219|KIT-770E|verified|嵌入式断电证据与目录回退|common/documents.py|TEST-219|tests/test_document_stacks.py#test_docs_embedded|
|7.7.0|REQ-220|KIT-770E|verified|组合技术栈保留角色、手改和受众|common/documents.py|TEST-220|tests/test_document_stacks.py#test_docs_composite|
|7.7.0|REQ-221|KIT-770E|verified|通用合册保持原始语义|common/documents.py|TEST-221|tests/test_document_stacks.py#test_docs_generic|
|7.7.0|REQ-222|KIT-770E|verified|必需组件缺失返回结构化诊断|templates/documents/main.py|TEST-222|tests/test_document_stacks.py#test_docs_required_tools|
|7.7.0|REQ-223|KIT-770E|verified|可选浏览器未启动明确原因|templates/documents/main.py|TEST-223|tests/test_document_stacks.py#test_docs_optional_tools|
|7.7.0|REQ-224|KIT-770E|verified|工具清点不执行部署实现|templates/documents/main.py|TEST-224|tests/test_document_stacks.py#test_docs_tool_inventory|
|7.7.0|REQ-225|KIT-770E|verified|项目助手登记与手改保留|templates/kit_updates.py|TEST-225|tests/test_kit_updates.py#test_update_registration|
|7.7.0|REQ-226|KIT-770E|verified|首次询问和停用不联网|templates/kit_updates.py|TEST-226|tests/test_kit_updates.py#test_update_optin|
|7.7.0|REQ-227|KIT-770E|verified|CI 与离线禁止自动访问|templates/kit_updates.py|TEST-227|tests/test_kit_updates.py#test_update_offline|
|7.7.0|REQ-228|KIT-770E|verified|六小时复用与过期刷新|templates/kit_updates.py|TEST-228|tests/test_kit_updates.py#test_update_ttl|
|7.7.0|REQ-229|KIT-770E|verified|票据轮换、期限与具体版本|templates/kit_updates.py|TEST-229|tests/test_kit_updates.py#test_update_consent|
|7.7.0|REQ-230|KIT-770E|verified|只接受正式登记与唯一键|templates/kit_updates.py|TEST-230|tests/test_kit_updates.py#test_update_published|
|7.7.0|REQ-231|KIT-770E|verified|固定提交变化停止下载|templates/kit_updates.py|TEST-231|tests/test_kit_updates.py#test_update_changed|
|7.7.0|REQ-232|KIT-770E|verified|清单与文件摘要失败撤销暂存|templates/kit_updates.py|TEST-232|tests/test_kit_updates.py#test_update_digest|
|7.7.0|REQ-233|KIT-770E|verified|拒绝越界、别名和重定向|templates/kit_updates.py|TEST-233|tests/test_kit_updates.py#test_update_paths|
|7.7.0|REQ-234|KIT-770E|verified|只缓存不安装且拒绝覆盖手改|templates/kit_updates.py|TEST-234|tests/test_kit_updates.py#test_update_download|
|7.7.0|REQ-235|KIT-770E|verified|授权与本地项目绑定|templates/kit_updates.py|TEST-235|tests/test_kit_updates.py#test_update_binding|
|7.7.0|REQ-236|KIT-770E|verified|同版不降级且超时不误报|templates/kit_updates.py|TEST-236|tests/test_kit_updates.py#test_update_no_downgrade|
|7.7.0|REQ-237|KIT-770E|verified|握手超时换地址且证书错误立即阻断|templates/kit_updates.py|TEST-237|tests/test_kit_updates.py#test_update_addresses|
|7.7.0|REQ-238|KIT-770E|verified|受限系统回环隧道与原始 TLS 主机|templates/kit_updates.py|TEST-238|tests/test_kit_updates.py#test_update_tunnel|
|7.7.1|REQ-239|KIT-771|verified|按宿主系统识别发布证据中的保留名并保留模板和目录约束|templates/context_check.py|TEST-239|tests/test_reserved_paths.py#test_host_evidence|
|7.7.1|REQ-240|KIT-771|verified|所有平台按 Windows 规则核验交付标识|templates/deploy/kit_core.py|TEST-240|tests/test_reserved_paths.py#test_windows_tokens|
|7.7.1|REQ-241|KIT-771|verified|逐段拒绝 Windows 设备名、非法字符和越界，允许中文分册|templates/deploy/kit_core.py|TEST-241|tests/test_reserved_paths.py#test_windows_segments|
|7.7.1|REQ-242|KIT-771|verified|新接口可用时交接和交付不调用旧接口|templates/context_check.py|TEST-242|tests/test_reserved_paths.py#test_modern_api_without_legacy|
|7.7.1|REQ-243|KIT-771|verified|缺少两种判定入口时需核验 Windows 名称的路径停止|templates/deploy/kit_core.py|TEST-243|tests/test_reserved_paths.py#test_missing_predicates_fail_closed|
|7.7.1|REQ-244|KIT-771|verified|将弃用警告视为错误时仍可验读合法交付并拦截摘要漂移|templates/deploy/kit_core.py|TEST-244|tests/test_reserved_paths.py#test_release_without_deprecation|
|7.8.0|REQ-245|KIT-780|verified|无风险提示时保持安静且不创建项目文件|templates/lifecycle.py|TEST-245|tests/test_advice.py#test_quiet|
|7.8.0|REQ-246|KIT-780|verified|按严重度去重并在开始和验收显示一条双选建议|templates/lifecycle.py|TEST-246|tests/test_advice.py#test_order_and_choices|
|7.8.0|REQ-247|KIT-780|verified|重复摘要仅保留最高优先级短提示|templates/lifecycle.py|TEST-247|tests/test_advice.py#test_since|
|7.8.0|REQ-248|KIT-780|verified|异常摘要不回显原文且显示待核实|templates/lifecycle.py|TEST-248|tests/test_advice.py#test_untrusted_evidence|
|7.8.0|REQ-249|KIT-780|verified|过期、未来或跨任务摘要不能提供有效结论|templates/lifecycle.py|TEST-249|tests/test_advice.py#test_scope_and_time|
|7.8.0|REQ-250|KIT-780|verified|反馈从待解到独审关闭及复发均按证据重评|templates/lifecycle.py|TEST-250|tests/test_advice.py#test_feedback_and_recurrence|
|7.8.0|REQ-251|KIT-780|verified|按字符预算分页且变更后拒用旧页|templates/lifecycle.py|TEST-251|tests/test_advice.py#test_budget_and_pages|
|7.8.0|REQ-252|KIT-780|verified|识别阻塞、变更无映射和用例失效|templates/lifecycle.py|TEST-252|tests/test_advice.py#test_coverage|
|7.8.0|REQ-253|KIT-780|verified|建议不改变门禁且同级优先当前任务|templates/lifecycle.py|TEST-253|tests/test_advice.py#test_no_gate_override|
|7.8.0|REQ-254|KIT-780|verified|子进程和发现模式保持静默且原始退出码不变|templates/verify.py|TEST-254|tests/test_advice.py#test_verifier_boundary|
|7.8.0|REQ-255|KIT-780|verified|单文件检查不执行邻近未登记脚本|templates/lifecycle.py|TEST-255|tests/test_advice.py#test_isolated_check|
|7.8.0|REQ-256|KIT-780|verified|失败门禁优先于普通建议且接受前置参数|templates/lifecycle.py|TEST-256|tests/test_advice.py#test_gate_priority|
|7.8.0|REQ-257|KIT-780|verified|限制记录数并拒绝硬链接和空范围|templates/lifecycle.py|TEST-257|tests/test_advice.py#test_report_limits|
|7.8.0|REQ-258|KIT-780|verified|回执时间改变、焦点歧义及预算越界不可复用|templates/lifecycle.py|TEST-258|tests/test_advice.py#test_scope_identity|
|7.8.0|REQ-259|KIT-780|verified|实跑验收区分缺测、失败和仅列举且不伪造计数|templates/verify.py|TEST-259|tests/test_advice.py#test_cli_receipt|
|7.8.0|REQ-260|KIT-780|verified|同排名下原件和验收条件变化使摘要或分页失效|templates/lifecycle.py|TEST-260|tests/test_advice.py#test_evidence_refresh|
|7.8.0|REQ-261|KIT-780|verified|链接式任务焦点与已完成冲突按交接规则匹配|templates/lifecycle.py|TEST-261|tests/test_advice.py#test_linked_task|
|7.8.1|REQ-262|KIT-781|verified|候选格式缺发布依据时仅提示稍后复查并保留两次读取|templates/kit_updates.py|TEST-262|tests/test_kit_updates.py#test_update_missing_publication|
|7.8.1|REQ-263|KIT-781|verified|字段异常或版本关系错误时沿用通用提示|templates/kit_updates.py|TEST-263|tests/test_kit_updates.py#test_update_incomplete_registration|
|7.8.1|REQ-264|KIT-781|verified|六小时边界失败不复用旧成功且可重新核验|templates/kit_updates.py|TEST-264|tests/test_kit_updates.py#test_update_publication_retry|
|7.8.1|REQ-265|KIT-781|verified|报告或清单损坏及超时保留原提示和退出码|templates/kit_updates.py|TEST-265|tests/test_kit_updates.py#test_update_unverified_fallback|
|8.0.0|REQ-266|KIT-800|verified|按风险与当前任务给出首项问题、首选、备选及验证条件|templates/lifecycle.py|TEST-266|tests/test_cycle.py#test_cycle_priority|
|8.0.0|REQ-267|KIT-800|verified|项目风险下限和完整回归要求覆盖低风险复读请求|templates/lifecycle.py|TEST-267|tests/test_cycle.py#test_cycle_profile|
|8.0.0|REQ-268|KIT-800|verified|同会话复用只省略可选材料，变动后重新给出完整建议|templates/lifecycle.py|TEST-268|tests/test_cycle.py#test_cycle_compact|
|8.0.0|REQ-269|KIT-800|verified|重复高优先级仍显式提示且不披露外部原文|templates/lifecycle.py|TEST-269|tests/test_cycle.py#test_cycle_p0|
|8.0.0|REQ-270|KIT-800|verified|同一反馈从复现、选择到复验并独立审核后仍保留完整门禁|templates/lifecycle.py|TEST-270|tests/test_cycle.py#test_cycle_review|
|8.0.0|REQ-271|KIT-800|verified|缺少选择或保留问题时不进入完成状态|templates/lifecycle.py|TEST-271|tests/test_cycle.py#test_cycle_choice|
|8.0.0|REQ-272|KIT-800|verified|历史快照被替换或范围变化时停止比较|templates/lifecycle.py|TEST-272|tests/test_cycle.py#test_cycle_anchor|
|8.0.0|REQ-273|KIT-800|verified|拒绝改写复现依据、运行标识或替换原问题|templates/lifecycle.py|TEST-273|tests/test_cycle.py#test_cycle_identity|
|8.0.0|REQ-274|KIT-800|verified|测试失败、自批或重复证据不能作为独立审核|templates/lifecycle.py|TEST-274|tests/test_cycle.py#test_cycle_receipt|
|8.0.0|REQ-275|KIT-800|verified|同一用例复发或出现新告警必须重评|templates/lifecycle.py|TEST-275|tests/test_cycle.py#test_cycle_recurrence|
|8.0.0|REQ-276|KIT-800|verified|不明参数及重复键停止，不运行外部命令|templates/lifecycle.py|TEST-276|tests/test_cycle.py#test_cycle_input|
|8.0.0|REQ-277|KIT-800|verified|安装式脚本可独立执行，未登记的旧输入不改写|templates/lifecycle.py|TEST-277|tests/test_cycle.py#test_cycle_cli|
|8.0.0|REQ-278|KIT-800|verified|拒绝跨任务、解除条件不全和过期的选择|templates/lifecycle.py|TEST-278|tests/test_cycle.py#test_cycle_scope|
|8.0.0|REQ-279|KIT-800|verified|反馈以外的旧记录不能无声消失，隔离后复核|templates/lifecycle.py|TEST-279|tests/test_cycle.py#test_cycle_drift|
|8.0.0|REQ-280|KIT-800|verified|告警来源缺失及摘要过期时不能推断风险解除|templates/lifecycle.py|TEST-280|tests/test_cycle.py#test_cycle_missing|
|8.1.0|REQ-281|KIT-810|verified|核对暂存、未暂存和未跟踪路径，漏列时停止复用|templates/lifecycle.py|TEST-281|tests/test_cycle.py#test_git_omissions|
|8.1.0|REQ-282|KIT-810|verified|补齐变更后按项目策略重评风险和受影响用例|templates/lifecycle.py|TEST-282|tests/test_cycle.py#test_git_risk|
|8.1.0|REQ-283|KIT-810|verified|按删除及新增处理改名，缺旧原件时明确转人工核对|templates/lifecycle.py|TEST-283|tests/test_cycle.py#test_git_removed|
|8.1.0|REQ-284|KIT-810|verified|核对 Git 根与有效提交，拒绝无仓库、嵌套目录及冲突状态|templates/lifecycle.py|TEST-284|tests/test_cycle.py#test_git_root|
|8.1.0|REQ-285|KIT-810|verified|前后两次核对清单和提交，期间变化停止|templates/lifecycle.py|TEST-285|tests/test_cycle.py#test_git_drift|
|8.1.0|REQ-286|KIT-810|verified|独立核对范围绑定到选择，复验漏列和模式切换不能沿用旧快照|templates/lifecycle.py|TEST-286|tests/test_cycle.py#test_git_compare|
|8.1.0|REQ-287|KIT-810|verified|Git 仅按选项运行，命令行不改索引和工作区|templates/lifecycle.py|TEST-287|tests/test_cycle.py#test_git_cli|
|8.1.0|REQ-288|KIT-810|verified|多条反馈说明阻塞依据，不代选，单条仍支持对照|templates/lifecycle.py|TEST-288|tests/test_cycle.py#test_feedback_ready|
|8.1.0|REQ-289|KIT-810|verified|同会话复读仅两轮读取，保留末次漂移探测|templates/lifecycle.py|TEST-289|tests/test_cycle.py#test_repeat_reads|
|8.1.0|REQ-290|KIT-810|verified|特殊文件名与未登记输入从严处理，保留手工及既有阅读协议|templates/lifecycle.py|TEST-290|tests/test_cycle.py#test_git_controls|

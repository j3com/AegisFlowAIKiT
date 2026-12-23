# KIT-732D · v7.3.2 共享交接

L3 维护。对应 REQ-69 至 REQ-72。保留 [PR #23 发布事实](../verification/BASELINE-7.3.2.md) 与 131 份交付文件的内容及 Git 模式。

- AC-1 正式发布提交 4b8b352 保留 candidate，维护检出为 source，发布方另用 released 和独立记录核验。发布事实 SHA-256 为 c6f50a3114c0d90d508ef1a2a308f58cc0f1af0fedc29ea04bb9ae9bdfaa8944。仅为本报告固定 LF。在 core.autocrlf=false 和 true 两组检出中运行 python -B tools/check_candidate.py。报告变成 CRLF 时应报 evidence_drift，按原件恢复。
- AC-2 在 4b8b352 检出核对[发布追溯](../verification/KIT-732-trace.json)。维护分支运行 python -B templates/lifecycle.py trace --input docs/verification/KIT-732D-trace.json 核对[维护追溯](../verification/KIT-732D-trace.json)。TEST-69 至 TEST-72 的实现分别来自 templates/lifecycle.py 与 templates/context_check.py，最后变更均为 f64015a。核对继承来源、实现及测试文件。
- AC-3 共享前核实授权与脱敏范围，验证严格交接、72 条路线、工具专项与非归档回归。按[合并约定](KIT-700P.md)预演后复核实际双亲合并和两平台作业。保留原发布清单，不重发同版。

## 下一项评估范围

KIT-732E 用合成任务对照同会话复用、跨会话重读和任务切换。分别改变任务卡、上级目录规则、审批原件与索引状态，核对读取范围、指纹失效、错误阻断和强制门禁。记录材料遗漏与展开字符数。真实模型消耗、返工、工时和业务效果须另取同口径证据。

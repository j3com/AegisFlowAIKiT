# KIT-731D · v7.3.1 共享交接

L3 维护。对应 REQ-65 至 REQ-68。保留 [PR #21 发布事实](../verification/BASELINE-7.3.1.md) 与 131 份交付文件的内容和 Git 模式。

- AC-1 正式发布提交 2ddb0c3 保留 candidate，维护检出为 source，发布方另用 released 和独立记录核验。报告 SHA-256 为 a6f92497173caafd5a5cd9b7480b1aaf05c03d77e99d75cacac94b5cf31fb8a0。仅为本报告固定 LF。在 core.autocrlf=false 和 true 两组检出中运行 python -B tools/check_candidate.py。报告变成 CRLF 时应报 evidence_drift，按原件恢复，勿重算摘要接受变动。
- AC-2 在 2ddb0c3 检出核对[发布追溯](../verification/KIT-731-trace.json)。维护分支运行 python -B templates/lifecycle.py trace --input docs/verification/KIT-731D-trace.json 核对[维护追溯](../verification/KIT-731D-trace.json)。TEST-65 至 TEST-68 继承 templates/lifecycle.py 最后变更 9577a42。测试文件仍按目标提交逐项核对。
- AC-3 共享前核实授权与脱敏范围，验证严格交接、68 条路线、工具专项与非归档回归。按[合并约定](KIT-700P.md)预演后复核实际双亲合并和两平台作业。保留原发布清单，不重发同版。

## 下一项评估范围

KIT-731E 使用合成任务对照完整读取和同会话复用。分别变更目录规则、映射材料、预算和任务焦点，核对失效后必读资料及门禁。记录漏读与展开量。真实用量、返工、工时和业务效果须另取获准的同口径证据。

# KIT-730D · v7.3.0 正式版共享交接

L3 维护。关联 REQ-58 至 REQ-64。保留 [PR #19 的发布事实](../verification/BASELINE-7.3.0.md) 和 131 份交付文件的内容及模式。

- AC-1 原提交 6179cd1 保留 candidate，维护源码用 source，发布方另用 released 和独立依据核验。报告 SHA-256 为 d72ef63ce3ddaa4e20c9a3b4661891c21bc90d55cf9366e62eab5d0c95212495。仅为该报告新增 LF 规则。分别使用 core.autocrlf=false 和 true 检出，在两处运行 python -B tools/check_candidate.py。将报告转换为 CRLF 应触发 evidence_drift，须恢复原件，不得重算摘要接受变动。
- AC-2 保留[原发布区间](../verification/KIT-730-trace.json)。运行 python -B templates/lifecycle.py trace --input docs/verification/KIT-730D-trace.json 核对[维护区间](../verification/KIT-730D-trace.json)。TEST-58 至 TEST-64 继承两个实现脚本在该区间之前的最后变更 3e30300。按[合并约定](KIT-700P.md)预演后用正式对象复核。发布清单始终使用原发布提交。
- AC-3 每次共享前核实授权与脱敏范围。核对严格交接、64 条路线、候选、合并、发布专项及非归档回归。分支、PR 与 main 按各自实际检出核验。证据漂移时停止同步，保留用户手改，独立检出原发布提交对照原件，不重发。

## 下一项评估范围

KIT-730E 建议使用合成任务对照完整读取与按需读取，覆盖规则变更、摘要失效、预算不足及跨模块场景。核实必须读取的资料和审批约束均保留。分别记录读取量、遗漏和返工，真实模型消耗及工时另用获准的同口径样本验证。

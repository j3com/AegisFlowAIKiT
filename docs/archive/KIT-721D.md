# KIT-721D · v7.2.1 正式版共享交接

L3 维护。关联 REQ-55 至 REQ-57。保留 [PR #17 的发布事实](../verification/BASELINE-7.2.1.md) 和 131 份交付文件的内容及模式。无新增依赖或持久变量。

- AC-1 原提交 348de6e 保留当时的 candidate。维护源码使用 source，发布方另用 released 和独立证据复核。报告 SHA-256 为 f48795afd09ea2b7b887919a498461743975820e4da581d56c666e4d1ac591f6。报告转成 CRLF 会触发 evidence_drift。仅为该报告指定 LF，分别在两种换行配置的干净检出运行 python -B tools/check_candidate.py。错误摘要须失败，禁止更改固定摘要来接受转换后的文件。
- AC-2 [发布追溯](../verification/KIT-721A-trace.json) 从 ecf1a24 起算。[维护追溯](../verification/KIT-721D-trace.json) 从 348de6e 起算，TEST-55 至 TEST-57 继承 templates/portfolio.py 在区间前最后一次实现改动 ce8442b。按[合并核对](KIT-700P.md) 用 tools/merge_guard.py 预演，合并后以实际对象复核。发布清单始终使用原发布提交。
- AC-3 每次共享前核实授权与脱敏范围。核对严格交接、57 条路线、候选、合并、发布专项及非归档回归。分支、PR 与 main 的结果按各自检出记录。若证据漂移，停止同步，独立检出原发布提交对照原始报告，不覆盖手改或重发同版。

## 下一项评估边界

KIT-721E 仅在临时仓库核对多仓回退的中间版本组合，以及退役记录能否区分计划与已执行、能否对应实际版本。记录现有行为、反例与兼容影响，再确定下一版范围。不得据此操作真实服务或宣称业务验收。

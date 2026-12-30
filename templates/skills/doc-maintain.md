---
name: doc-maintain
description: 变更接口、业务规则或文档后，定位受影响分册和章节，解释未知项与回归范围。
---

核对任务、差异基线和完整变更列表，包含删除和重命名两端。按 $change-impact 对照调用方、配置、数据库、权限、设备和已知限制。没有 Git 时注明人工差异来源。先核对受众授权，不读历史归档。

从项目根运行 python -B scripts/documents/main.py audit --audience internal --changes docs/engineering/doc-changes.json。按实际权限选择受众。输入 files 是项目相对路径数组。可选 docs/engineering/document-impact.json 以 product、edition 和 rules 关联 path、document、chapter、requirement、test。对照真实章节、ROADMAP.md 与测试原件。报告序号从 1 开始，未知、冲突或跨受众的材料转人工，不据此减少必测。

记录需修改的章节、无需修改的依据、未知项、负责人和现场待测项。将目录、变更单、已授权映射、命中正文和审批原件加入 lifecycle.py read-plan 的 required。仅按授权更新项目自有资料，清单或工具变更后重新编制与审阅。复发漏项按 $roadmap 登记反例与回归。

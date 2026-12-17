# KIT-530B 默认基线入口与历史版本迁移

2026-12-17 · 本机实际配置变更，按 L4 执行。用户指定默认入口 AegisFlowAIKiT，并要求将 v5.3.0 作为项目历史迁入 dist。

- [x] 核对已确认的 main 版本、旧目录、两份 Git 历史和原始发布清单。备份默认配置，切换套件路径，复核实际全局预览。
- [x] 将旧版 114 份文件移至同级 dist 下的 AegisFlowAIKiT-v5.3.0，原 Git 元数据单独保留。验证摘要与隔离项目兼容性。
- 迁移后原目录为空，清理时 Windows 报告 TGitCache.exe 和 tizumark.exe 占用。未强制结束进程。
- [x] 复核旧路径为空且无重解析点后，已完成空目录清理。

[验证结果](../verification/KIT-530B.md) · [决策和恢复](../decisions/ADR-530B.md)

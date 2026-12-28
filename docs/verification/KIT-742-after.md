# KIT-742 · 候选专项

临时 Git 仓库及生成项目通过以下专项。覆盖五阶段及未声明兼容、草稿不落盘、签收正反例、重复键嵌套和顺序、npm 文件身份。本地模拟不代表真实签收。

独立审查补充了编号、分数、相邻计数及中英文零通过。最终七项再验通过。五组共 41 个隔离场景符合预期，16 个原本放行的场景改为拒绝。模拟最终检查中有效构建走完整流程，异常构建因无法生成新草稿而使用先前样例的摘要，均在阶段校验处停止。未来日期仍按旧规则接受。

七种配置与一份手改副本从 v7.4.1 升级，重复预览无计划，快照恢复均逐文件匹配。手改的 lifecycle.py 与 acceptance.py 保留，登记分别提示内容变化与模板差异、内容变化与未比对模板。手改旧脚本仍需人工合并后再放行。

- test_stage_receipts PASS
- test_stage_receipt_commands PASS
- test_npm_previous_identity PASS
- test_stage_receipt_drafts PASS
- test_signoff_negations PASS
- test_test_result_duplicate_keys PASS
- test_signoff_raw_records PASS

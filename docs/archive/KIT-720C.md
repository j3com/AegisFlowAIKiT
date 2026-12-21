# KIT-720C · 正式目录与共享交接

L3 维护范围，关联 REQ-50 / TEST-50。交付清单、项目模板、反馈记录和历史追溯输入保持不变。维护专项在 tools 下单独验证。

- AC-1 用 tools/check_candidate.py 区分候选与已发布版本的目录依据，拒绝旧目录、重复标记和不匹配的交接阶段。
- AC-2 验证发布记录、双亲、树、历史关系、实际检出和清单。改动任一依据应失败。原有反馈、版本和文档检查继续生效。
- AC-3 运行 python -B tools/test_candidate.py、tools/test_merge_guard.py、tools/test_publish_dist.py 和 tests/run_without_archives.py，分别核对测试数与跳过项。CI 对完整历史执行同一组检查。
- AC-4 [本次维护追溯](../verification/KIT-720C-trace.json) 以 v7.2.0 发布提交为基点，8 条实现按原始来源继承。合并前按 [KIT-700P](KIT-700P.md) 核对完整消息、提交、树和双亲。维护提交不得重发同版。
- 恢复时保留原发布提交和清单。维护修订未合并前可独立检出原发布提交复核，原检出的候选交接表示当时状态。不得覆盖后续手改。

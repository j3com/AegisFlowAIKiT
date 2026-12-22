# KIT-730 · 候选专项

新增 7 项和旧版 3 项对照，旧实现出现 23 个失败断言和 3 个错误，原有 3 项通过。新增反例与合成输入见 tests/test_lifecycle.py。修订后定向 10/10 通过。候选与升级专项 14/14 通过，含原版和手改副本的升级、配套检查与恢复。完整回归及托管按各自检出另核。

- test_retirement_receipts PASS
- test_retirement_commands PASS
- test_online_rollback PASS
- test_rollback_graph PASS
- test_python_inventory PASS
- test_python_review PASS
- test_contract_guard PASS

复审专项 13/13。新增反例均已拒绝。将上下文检查器的导入限定在实际使用处，旧辅助脚本由契约保护返回明确原因。覆盖事件自身的计划与失败声明。

- test_retirement_boundaries PASS
- test_rollback_full_pin PASS
- test_python_independent_baseline PASS

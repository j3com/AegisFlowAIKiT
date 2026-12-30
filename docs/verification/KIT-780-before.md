# KIT-780 · 候选首轮回归

Windows Python 3.11.9，候选 545b604，启用浏览器和原生钩子的 tests/run_without_archives.py。发现 494 项，排除约定的三个归档场景，执行 491 项，488 项通过，三个方法共六个失败。原有用例与阈值保持不变。

- test_efficiency_rules FAIL
- test_retirement_commands FAIL
- test_stage_receipt_commands FAIL

新项目 general、local、全部组件生成的 AGENTS.md 为 2254 个字符，超过 2200 上限。带退役事件的发布检查，以及 purpose 为 planned 或 result 为 FAIL 的阶段回执在 status 和 check --release current 下均正确拒绝，但标准输出多了 advice，破坏 status、reason 两字段精确契约。

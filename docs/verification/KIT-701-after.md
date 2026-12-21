# FIX-701 · 计量复验

按[专项命令](../tasks/KIT-701.md)执行，5 项通过，无跳过。

- test_metrics_point_source PASS，三种来源、两侧冲突和缺省来源。
- test_metrics_point_task PASS，检查空白归一、显式任务冲突、空值和非字符串。
- test_metrics_identity_cli PASS，第二条冲突时退出 1，无部分合计。
- test_efficiency_metrics PASS，保留计量口径与可选计数。
- test_metrics PASS，旧格式继续可用。

用例为合成输入，不能推算实际收益。

# FIX-701 · 计量身份冲突复现

在 v7.0.0 维护提交 35ae33c 上，仅替换为新增测试。所有数据均为本地演练，含用于测试的 measured 字段。执行 [专项命令](../tasks/KIT-701.md)，原两项通过，新增三个用例出现 39 次失败，含参数化断言。

1. 令批次 source 为 measured，样本带验收标识且两侧均通过。分别只将 before.source 或 after.source 写为 synthetic。旧 CLI 仍退出 0 并返回 measured。
2. 样本 task 为 CASE-1，before.task 为 CASE-1，after.task 为 CASE-2。旧 CLI 仍输出合计。
3. 两条样本中仅第二条存在显式冲突，旧 CLI 也会给出整批汇总。

输入结构与 [使用协议](../../templates/LIFECYCLE.md) 的示例一致。原实现只比对批次与样本来源，并用样本任务去重，未检查两侧重复声明。

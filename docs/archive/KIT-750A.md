# KIT-750A · 对项目建议再做一次独立盲测

在第一轮候选 9b0245e 上，用未参与首批回归的合成项目测试建议。将反馈变成 TEST-110 至 112，按[改前](../verification/KIT-750-blind-before.md)、[修订后](../verification/KIT-750-blind-after.md)及[审查](../verification/KIT-750-blind-review.md)复核。仅本地，沿用[原范围](KIT-750.md)。没有改变正式基线或发布内容。

## 如何复查实际采纳

在包含完整历史的可信套件检出中运行。仅使用本地 Git 对象。复算工具选择固定的 847fa49 和 9b0245e，仅读取两版的四个模块和约定样例，在独立的临时 Python 进程中重新判定，逐项比对已入账试验。

```sh
python -B tools/replay_practice.py
python -B templates/lifecycle.py evolve --input docs/verification/KIT-750-scope.json
```

第一条应得到 pairs 85、false_allow 25、false_block 20、remaining 0。原单测夹具只截取错误尾部，不能靠日志长度统计偏差。当前实现还需运行[实践说明](../verification/KIT-750-practice.md)中的命令和完整回归。

第二条按历史任务回看，保留 active_task 和完整检查。核对 TEST-108 的 consult 及来源。若已超过 90 天或依据变化，应为 recheck，暂停复用并重做评估。出现复发先解决反馈。首轮 trial 文件留作证据，入账后原样重放将因 evolution_chain 被拒绝。重评用最新 previous 和 basis 另建试验。原件缺失或历史不足时停止，不用新记录覆盖旧文件。

- [范围](../verification/KIT-750-scope.json) · [试验](../verification/KIT-750-eval.json) · [首轮提案](../verification/KIT-750-trial.json) · [独立技术审查后的决定](../verification/KIT-750-decision.json)
- [本项目技术来源](../../FRONTIER.json) · [本项目建议台账](../../EVOLUTION.json) · [用户项目操作流程](../../templates/LIFECYCLE.md#项目改进循环)

台账只对套件维护项目生效，安装器不会把这条签收经验自动移植给其他项目。每个用户项目需提供自己的依据和试验。

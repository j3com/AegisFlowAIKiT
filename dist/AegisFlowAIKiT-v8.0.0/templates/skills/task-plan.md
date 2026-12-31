---
name: task-plan
description: 拆解任务、分配编号与建立验收标准。
---

# 拆解任务、分配编号与建立验收标准

1. 核对 TASK_INDEX.md 中的任务编号、依赖和冲突。
2. 按范围拆分可独立验证的任务，在 docs/tasks/ID.md 记录目标、非目标、依赖、验收命令和风险。
3. 将索引链接到详情，在 TASK_CONTEXT.md 只保留当前焦点、阻塞和下一步。

## v5 要求
关联需求、决策、任务和用例编号，执行 deploy/quality_gate.py 查看风险建议，结合实际影响上调等级。

用垂直切片组织跨层改动。每个切片写清入口、目标文件、修改意图、边界数据、一次成功和一次失败的预期、最小验证命令与恢复办法。先打通最小链路再扩展。

多项验收条件应提前分配唯一的 AC 编号，用同一编号关联审批与签收。

已接入路线管理时，使用 $roadmap 核对 ROADMAP.md 与改进记录，按任务读取摘要。结束前同步验收证据，未通过的项不得标记 verified。发布前运行 python -B scripts/lifecycle.py check --release X.Y.Z。

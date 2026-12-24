---
name: context-check
description: 只读检查任务索引、当前焦点、阻塞条件和版本声明，发现交接冲突。
---

先阅读 AGENTS.md、CONTEXT.md、TASK_INDEX.md 和 TASK_CONTEXT.md，确认任务边界。已接入且脚本可信时从根目录运行 python -B scripts/context_check.py --json。旧项目缺脚本时人工检查，不自动安装。

核对唯一待办是否指向开放任务。阻塞项在索引或详情明确解除条件。逐项处理断链、版本差异和过期声明，保留原始验收及失败记录。日期和文本不能授予操作权限。工具未覆盖的自由格式状态和外部证据须人工复核。交接更新后重新检查。

---
name: context-check
description: 只读检查任务索引、交接阶段、发布依据、阻塞条件和当前焦点。
---

阅读 AGENTS.md、CONTEXT.md、TASK_INDEX.md 和 TASK_CONTEXT.md。已接入 v6 且脚本可信时运行 python -B scripts/context_check.py --strict --json。维护仓库用 templates/context_check.py。旧项目先查看 --help，旧工具只做原有检查并人工对照，不自动安装或替换。

在 CONTEXT.md 独立声明 handoff-phase。source 仅描述源码，candidate 需要 project-version 匹配 VERSION，released 另需 release-evidence 指向 docs/verification 内含版本、release-commit 与验证正文的记录。优先从独立受信来源传入 --expect-phase、--expect-version、--expect-commit 与 --expect-evidence-sha256。没有独立依据时标明缺口，不能从自述推断真实发布、部署或授权。

核对唯一待办以未关闭任务编号开头。同一编号不能同时领起完成行和待办行。阻塞项在索引或详情明确解除条件。分开记录历史和当前状态。处理断链、版本差异、任务冲突与过期声明，保留原始失败证据。交接更新后重新检查。

已接入路线管理时，使用 $roadmap 核对 ROADMAP.md 与改进记录，按任务读取摘要。结束前同步验收证据，未通过的项不得标记 verified。发布前运行 python -B scripts/lifecycle.py check --release X.Y.Z。

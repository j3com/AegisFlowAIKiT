---
name: project-audit
description: 审查工程完整性与技术债。
---

# 审查工程完整性与技术债

1. 读取项目规则、文档索引和 CI，定位已安装的 AI Kit，执行 python <套件路径>/doctor_release.py doctor --strict。支持 --mode 时，套件源码用 kit，自包含项目用 project，CI 用 ci。若工具不可用，记录缺口并继续静态审查。
2. 比对文档承诺、源码与实际验证记录，列出缺失和风险。
3. 按影响程度列出位置、复现方法和修复建议。审查时不直接改动用户文件。

已接入路线管理时，使用 $roadmap 核对 ROADMAP.md 与改进记录，按任务读取摘要。结束前同步验收证据，未通过的项不得标记 verified。发布前运行 python -B scripts/lifecycle.py check --release X.Y.Z。

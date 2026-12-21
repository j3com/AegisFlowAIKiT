---
name: release-check
description: 检查发版条件和验证证据。
---

# 检查发版条件和验证证据

1. 检查工作区、目标版本、标签、迁移与恢复方案。
2. 运行 python <套件路径>/doctor_release.py doctor --strict、项目回归和 python <套件路径>/doctor_release.py release --dry-run，核对 CHANGELOG 范围、版本文件和必要验收记录。
3. 列出通过、失败和阻塞。未经授权不提交、打标签、推送、部署。

## v5 要求
核对 deploy/quality_gate.py 的阶段、风险下限和基准，检查工作区和证据是否对应待发版提交。审批草稿不是审核通过。

5.2 支持 --mode 时补充 doctor --mode release --strict。核对治理声明、生效来源、测试数量和必测 ID，检查同提交集成记录及独立确认的定稿摘要。旧审批需归档再审。

## v6 交接复核

在已接入 v6 的可信项目中，发布前运行 python -B scripts/context_check.py --strict --json 并对照目标版本。不要提前声明发布完成。发布后从独立受信来源取得版本、正式提交和报告 SHA-256，使用 --expect-phase released、--expect-version、--expect-commit 和 --expect-evidence-sha256 复核。套件维护仓库用 templates/context_check.py。仅源码交接不能代替实际制品核验。

已接入路线管理时，使用 $roadmap 核对 ROADMAP.md 与改进记录，按任务读取摘要。结束前同步验收证据，未通过的项不得标记 verified。发布前运行 python -B scripts/lifecycle.py check --release X.Y.Z。

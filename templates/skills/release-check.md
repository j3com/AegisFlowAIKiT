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

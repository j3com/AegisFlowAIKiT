---
name: change-impact
description: 变更前后核对路径、风险、需求映射、关联用例和回退条件。
---

在已接入项目核对 Git 根目录、预期发布基准与项目工具版本。确认 deploy/quality_gate.py 支持 --impact 后，执行 python -B deploy/quality_gate.py --stage staging --impact。需要比较指定祖先时加 --base，核对报告的 scope。不要执行未知来源的项目代码。

逐条检查旧路径、调用方、接口、持久化和设备风险。按 trace 与 tests 对照正式需求、任务、决策、必测 ID 和人工项。对 unmapped 逐个追踪并记录结论。风险只能上调，影响报告不能替代完整回归、审批或授权。缺少工具时按上述步骤人工核对并标明未执行。

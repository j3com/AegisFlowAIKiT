---
name: doc-plan
description: 项目启用产品文档后，按角色、技术栈和交付范围规划分册与责任，盘点旧资料。
---

先核实套件版本、授权、AGENTS.md 和当前任务。未登记先从受信套件运行 python -B manage_ai_kit.py --project-root PROJECT --audit-docs --json。遇同名工具、历史资料或手改，保留原件和现场权限，先分开备份，不迁移。

核对 docs/engineering/delivery-docs.json 中的产品、版次、受众、分册负责人及适用性。按需选 light 合册、standard 分册或 strict 追溯。列明缺项、来源、责任人、验收样例与不适用依据。Web 核对权限和交易，移动端核对权限和升级，设备端分开命令、应答、状态读回、物理结果和现场验收。模型项目另核对许可、数据与评测条件。

交给 $doc-maintain 维护映射和正文，交给 $doc-check 只读验读。不得自行填写审批、迁移或提高可见级别。

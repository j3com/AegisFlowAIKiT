---
name: delivery
description: 将指定正式版本整理为客户实施包或离线交付 ZIP，核对依赖、安装升级说明、现场配置模板、验收证据和校验清单。
---

# 客户交付

1. 根据交付对象和目标系统核对版本、组件清单、许可证与可分发范围。只选已确认的版本目录，逐一核对交付清单、摘要和签名。
2. 如有 deploy/delivery.py，参考 config/delivery.example.json 维护明确的依赖、脱敏配置样例、手册、验收证据和变更日志白名单。排除私钥、密码、客户数据、原始日志、源码和缓存。人工审查归档内部内容及日志，不依赖文件扩展名判断保密性。
3. 运行 `python deploy/delivery.py --release DIR --dry-run`，核对列表后正式生成。把 ZIP 解压到干净目录，验证外部摘要并运行 `python deploy/delivery.py --verify 解压后的产品目录`。对目标环境进行授权范围内的离线演练，缺少运行时或依赖时明确告知。
4. 返回包路径、SHA256、支持平台、必需环境、未提供的附件和实测范围。用户只要求生成时不向任何外部对象发送。

## v5 要求
指定 --type internal、demo、customer、offline 或 upgrade。正式类型须用 --report 关联同一版本的部署验收报告。标明外部依赖与缺失项，禁止用内部包替代正式包。

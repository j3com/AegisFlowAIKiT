# KIT-750B · 增强登记复验

七种正常配置保留默认 15 项，显式 --registration --require-evolution 时 17/17。两份各有一个同名脚本的项目保持原件，预览提示独立备份。增强检查返回 FAIL、partial 和 16/17。两份快照均在临时副本恢复一致。另有一份用户手改副本即使覆盖 17/17 也因内容差异拒绝。

同时预置两个未登记文件、已登记后缺失或手改、仅换行变化、单独组件和非登记命令的组合均按预期处理。首次使用与升级时须在可信套件执行增强检查并核对完整汇总。未测试真实业务环境。

- test_registration_evolution PASS
- test_registration_evolution_collision PASS

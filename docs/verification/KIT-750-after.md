# KIT-750 · 修订后专项

执行十个新增命令级用例。技术来源使用离线响应。API 最低 L3，电机控制与显式 L4 路径最低 L4。已验证同人拒绝、来源变更、原件漂移、复发、撤回、旧试验重放和独立目录边界。

签收对照逐项复算。47 个异常拒绝，38 个正常接受。85 组改后偏差为零。按测试中 reject、accept 元组从 1 开始编号。用例包含中文单位、英文 test cases、百分比、分数及零失败。混合标记仍需人工核实。

在七种隔离配置从 v7.4.1 升级。两份新脚本与模板一致，默认离线输出匹配角色。手改副本保留原件并触发预期登记失败。八次重复预览均无写入，八份快照恢复均与原始文件一致。未新增依赖或持久变量。

- test_project_profile PASS
- test_scope_and_recurrence PASS
- test_trial_and_review PASS
- test_reuse_and_withdraw PASS
- test_catalog PASS
- test_snapshot PASS
- test_boundaries PASS
- test_generated_loop PASS
- test_signoff_rate_counts PASS
- test_local_practice PASS

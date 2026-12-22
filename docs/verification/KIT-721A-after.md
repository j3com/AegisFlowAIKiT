# EV-14 本地专项

原失败命令复测 4 项通过。新增时钟、用途及 CLI 均通过，原有目标上限反例继续有效。

test_recovery PASS
test_recovery_clock PASS
test_recovery_purpose PASS
test_recovery_cli PASS

运行 python -B -X utf8 tools/test_candidate.py -v，12 项通过，覆盖 v7.2.0 旧固定点、新追溯输入以及两种隔离迁移。原版项目和手改项目分别独立保存全部原件，预览和执行升级，重复升级无计划项，恢复后逐文件比对原始字节。未改脚本的项目登记通过，保留手改的旧检查器触发警告并被登记检查拒绝。

test_recovery_upgrade PASS
test_recovery_upgrade_preserves_edits PASS
test_candidate_trace PASS

本记录只描述本地专项，完整回归、托管验证和业务恢复另计。

复审前恢复专项再次通过 4 项，补测超微秒非零尾数、负半秒偏移、无效偏移分钟和无损尾零。

完整匹配日期、分隔符、时刻与偏移后，恢复专项共 5 项通过，覆盖异常分隔符和常规秒小数。

test_recovery_fraction_format PASS

# TEST-115 · 任务自评接入后的项目验证策略

[前次评估](KIT-771-policy-practice.md)保持原样。候选 545b604 在七项辅助输入中修改了 lifecycle.py，首次复算提示 basis_changed，暂停套用旧决定。建议仅在本套件复核验证起点，不授予修改、交付或复用其他项目决策的权限。

1. 运行 `python -B templates/lifecycle.py evolve --input docs/verification/KIT-780-policy-scope.json`。指定原任务只定位策略，出现 confirm_task 时不可据此切换任务。累计变动独立按 L3 全量检查，邻近未映射的文件保留待核。
2. 在干净的本地完整检出运行 `python -B tools/replay_current.py`。先比对合成项目的默认、覆盖、缺失、重复、无效与预演设置。逐项对照[本轮回执](KIT-780-policy-eval.json)与历史样本，结果相同但原因不同也须停止复用。
3. 初版有 9 项误放行，当前 18 项中 5 项允许从相关测试开始，13 项先全量检查、复核策略或排除输入问题。与预期去向偏差为零。签收组另验 85 项，不代替策略判断。
4. 只在返回 consult 时作为建议。发生反馈、输入变化、过期、去向差异或审核失效时暂停复用，按[项目改进循环](../../templates/LIFECYCLE.md#项目改进循环)重评或关联最新决定撤回。保留完整门禁。样本不证明真实工时或用量收益。

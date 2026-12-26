# 在按需建议中核对实际生效的项目策略

只用于套件维护者调整项目建议、治理声明、风险和配置选择时。复核范围为 TEST-115。已有签收试验和本次项目策略试验分开，任何一项通过都不能授权部署。

1. 运行 `python -B templates/lifecycle.py evolve --input docs/verification/KIT-750-policy-scope.json`。按 TEST-115 查找，核对 previous 和 basis。回看历史任务不改变当前焦点。遇到 resolve 先处置反馈，recheck 重做试验。只有 consult 可以参考本实践。
2. 在完整可信检出运行 `python -B tools/replay_policy.py`。固定的 Web 样例只改一份样式。用同一组输入比较 8c46246 与 7fce27a。allow 表示可先跑映射的单项测试，block 表示须完整核验、先处理配置或停止。两种结果都必须保留正式门禁。18 组中有 5 组允许、13 组阻止局部起步。原版错误推荐局部测试 9 组，修订后应为 0。目录回退从报错改为完整核验，仍算阻止局部起步。复算还检查修订后的具体原因，不能用所有情况报错来取得通过。
3. 单独验证当前代码。运行 `python -B -m unittest discover -s tests -p test_evolution.py -k test_effective_quality -v` 和 `python -B -m unittest discover -s tests -p test_kit.py -k test_evolution_profiles -v`。若实现、配置规则或测试发生变化，核对实际项目门禁和用例，新增失败样例并保留原始对照。受影响的规则也包括 deploy/risk.py，不能只依赖建议的依据摘要。
4. 出现偏差时以完整门禁为准，暂停建议并登记新的运行。重评使用新文件和前次决定摘要。需要撤回时按[项目改进循环](../../templates/LIFECYCLE.md#项目改进循环)追加决定。恢复已确认的配置和实现，重跑门禁，禁止覆盖历史试验。

这些是隔离项目中同一个任务的配置变体，不能据此推算用户项目误判率、用量或工时。离线复算只使用固定的本地 Git 原件，不证明当前机器已安装候选。

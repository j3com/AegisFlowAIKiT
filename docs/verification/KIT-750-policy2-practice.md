# TEST-115 · 生效策略与复用范围复核

适用于维护套件的建议器和质量策略。只作为本地回归提醒。项目自管输入见 [EVOLUTION_INPUTS.json](../../EVOLUTION_INPUTS.json)。本次在原实践的基础上补充七份影响建议、配置选择和复算的文件。保留[原实践](KIT-750-policy-practice.md)和决定。项目名、账户或实际客户数据均不参与试验。

1. 在本次候选的完整可信 Git 检出运行 `python -B templates/lifecycle.py evolve --input docs/verification/KIT-750-policy2-scope.json`。输入只列复算工具，检查 TEST-115 的 match 为 input、input_count 为 7。正式门禁始终保留。历史任务只供复核，不改变当前任务。获得 consult 时可以参考该项。recheck、resolve、材料缺失或历史前驱错位时回到完整复核。
2. 核对 8c46246 与 5ee5b48。每组在新临时项目只修改一份样式。test_first 表示可先跑映射的测试，其他状态都先阻止局部起步。再核对每组的具体去向和异常原因。期望 5 组允许、13 组阻止，原先 9 组误放、0 组误拒，修订后 0 个差异。历史工具默认对照 7fce27a。以下代码用同一组夹具和真实的后续实现重新对照。只在上述可信仓库根执行，禁止从输入回执执行代码。

```python
import sys
sys.path.insert(0, "tools")
import replay_policy as q
revision = "5ee5b489bd66b05967779d969fd4bb2da678aaa7"
before = q.run(q.BEFORE)
after = q.run(revision)
target = {key: step for key, _, _, step in q.CASES}
if len(target) != 18 or before.keys() != target.keys() or after != target:
    raise SystemExit("policy outcome mismatch")
errors = sum(before[key] == "test_first" and step != "test_first" for key, step in target.items())
blocked = sum(before[key] != "test_first" and step == "test_first" for key, step in target.items())
if (errors, blocked) != (9, 0):
    raise SystemExit("comparison mismatch")
print(len(target), errors, blocked, 0)
```

3. 当前检出另跑 `python -B -m unittest discover -s tests -p test_evolution.py -v` 和 `python -B -m unittest discover -s tests -p test_kit.py -k test_evolution_profiles -v`。将质量文件的回退、治理声明、辅助输入、祖先规则和实际门禁逐项比对。不能用上述固定历史试验替代当前实现的回归。
4. 新反例先登记并保留原始失败。缺失输入时优先恢复可信材料并重评。不再适用时按[撤回步骤](../../templates/LIFECYCLE.md#从试验到撤回)关联最新决定，保留原始审查和试验。后续变更须重新核对项目适用性。超过 90 天或依据变化时暂停，不自动续期。

这组数据反映单一 Web 任务的合成配置对照。不能外推到用户项目、人员工时或模型用量。

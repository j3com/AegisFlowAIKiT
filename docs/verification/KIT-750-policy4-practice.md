# TEST-115 · 项目策略回归与来源冲突复核

适用于套件维护者更新建议器、项目风险判断、交接或回执读取时的本地回归。保留[上一轮实践](KIT-750-policy3-practice.md)及所有原始决定。此轮检查的实现为 `03ee0ff8d570d83b27eea1ca1c6cb0c5a0e29fb0`。它与此前的实现相比调整了账本依赖、跨任务风险和来源回执的处理，因此需要重新试验。仅以来源未到期或旧试验曾通过作为依据，无法确认当前实现可用。

## 如何复算

1. 在可信的完整检出中核对[七项辅助输入](../../EVOLUTION_INPUTS.json)、主实现、测试和适用的 AGENTS.md。运行 `python -B templates/lifecycle.py evolve --input docs/verification/KIT-750-policy4-scope.json`。当前任务不变，历史任务只供复核。TEST-115 应按 input 命中，input_count 为 7。变更后发布或采纳前，另用实际的全部变更路径评估，不得仅以这份小范围对照作为门禁。
2. 在仓库根执行下方 Python 代码。同一组临时 Web 项目只改样式，逐项核实配置来源、覆盖关系、异常与局部起步条件。历史命令默认比较此前已固定的两笔提交，下面显式使用本次实现。先核对脚本和提交，禁止执行来源页面或回执附带的代码。

```python
import json
from pathlib import Path
import sys

sys.path.insert(0, "tools")
import replay_policy as q

revision = "03ee0ff8d570d83b27eea1ca1c6cb0c5a0e29fb0"
before = q.run(q.BEFORE)
after = q.run(revision)
target = {key: step for key, _, _, step in q.CASES}
if len(target) != len(q.CASES) or len(target) != 18 or before.keys() != target.keys() or after != target:
    raise SystemExit("policy outcome mismatch")

def label(step):
    return "allow" if step == "test_first" else "block"

rows = [
    dict(id=key, expect=label(step), before=label(before[key]), after=label(after[key]))
    for key, step in target.items()
]
saved = json.loads(Path("docs/verification/KIT-750-policy4-eval.json").read_text("utf8"))
if saved["cases"] != rows:
    raise SystemExit("trial cases differ")
missed = sum(r["expect"] == "block" and r["before"] == "allow" for r in rows)
blocked = sum(r["expect"] == "allow" and r["before"] == "block" for r in rows)
allowed = sum(r["after"] == "allow" for r in rows)
if (missed, blocked, allowed) != (9, 0, 5):
    raise SystemExit("comparison mismatch")
print(len(rows), missed, blocked, allowed, len(rows) - allowed)
```

3. 对比 `8c46246` 和本次实现。初版误放 9 组、误拒 0 组。本次 5 组允许从关联测试开始，13 组先阻止局部起步，逐项结果应与[试验记录](KIT-750-policy4-eval.json)一致。发现新增误放、误拒或去向错误即暂停，保留失败输入。
4. 另在当前提交运行 `python -B -m unittest discover -s tests -p test_evolution.py -v` 和 `python -B -m unittest discover -s tests -p test_frontier.py -v`。按[项目改进循环](../../templates/LIFECYCLE.md#项目改进循环)核实已登记回执、临时观察、历史决定与当前证据。通过测试后仍需履行完整门禁。

## 复用与回退

当结果为 consult 时才参考该实践。出现 recheck、resolve、失效原件或错误前驱，先停止复用并核实变更。超过 90 天或依据变化时，恢复可信输入，重新试验并独立审核。需要停用时按[撤回步骤](../../templates/LIFECYCLE.md#从试验到撤回)关联最新决定。不得删除旧记录或将过渡修订当作一次新采纳。

结果仅覆盖合成项目的验证范围选择，不证明技术页面仍然适用、真实用户节省工时或可以发布。

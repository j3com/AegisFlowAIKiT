# TEST-115 · 路径接口变更后如何选择起步测试

[上一笔实践](KIT-750-policy6-practice.md)保留。候选 f4e5435 在[七项辅助输入](../../EVOLUTION_INPUTS.json)中修改了交接和交付的路径判断，原依据出现 basis_changed。先暂停复用，在相同样本上重做对照。

1. 在可信的完整检出运行 `python -B templates/lifecycle.py evolve --input docs/verification/KIT-771-policy-scope.json`。此处指定原策略任务只为复核 TEST-115 的输入命中。另对实际累计差异执行 L3 全范围检查，包括相邻文件。
2. 从根目录运行以下本地对照。只用工具内置的合成 Web 项目，改变样式与验证配置，比较历史 8c46246 和当前实现。逐条核对实际去向，不能把另一种拒绝当作匹配。

```python
import json
from pathlib import Path
import sys
sys.path.insert(0, "tools")
import replay_current as guard
cases, before, current, differences = guard.policy_results()
summary = guard.compare(cases, before, current)
saved = json.loads(Path("docs/verification/KIT-771-policy-eval.json").read_text("utf8"))
if differences or cases != saved["cases"] or current != [row["after"] for row in cases]:
    raise SystemExit("policy results differ")
print(summary, current.count("allow"), current.count("block"))
```

3. 18 组中初版误放 9 组，误拒 0 组。当前 5 组允许从关联测试开始，13 组须先做完整验证、复核策略或排除输入问题。出现任一偏差，保留失败输入并停止复用。另验 test_evolution.py、test_frontier.py 及非归档完整回归。
4. 仅在本套件得到 consult 时参考该提示。任何阶段都保留全量门禁。出现 recheck、resolve、超出 90 天或依据漂移时重新评估并独立审核。需停用时按[撤回步骤](../../templates/LIFECYCLE.md#从试验到撤回)关联最新决定，保留历史。

这组对照只反映验证范围的选择。真实效率、其他项目的采纳与发布均需单独验证。

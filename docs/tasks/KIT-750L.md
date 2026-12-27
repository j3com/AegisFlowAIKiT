# KIT-750L · 本地候选与真实验证条件

2026-12-27。接续[本地复核](../archive/KIT-750HIJK.md)。当前仅限本地，正式基线 v7.4.1 未变。保留所有候选、用户手改、原始证据和旧决定，不自动采纳或发布。风险 L3，若涉及真实服务与部署应另行核对 L4 范围。

1. 先核对完整历史、维护基点 971682b、候选提交和树。按[当前提交复算](../../ARCHITECTURE.md#复算套件当前提交的两项实践)再验证两项实践。核对 144 条路线、45 条追溯、55 条反馈，区分来源过期、输入漂移、证据缺失和实际行为回归。复用有异常先重评，不修改历史日期或旧原件。
2. 核对真实验证条件。已有同一任务、模型、验收口径的获准脱敏用量与工时样本时，按[计时口径](../../templates/LIFECYCLE.md#计时口径)单独比较机器耗时和人员工时，计入失败、缺侧及返工。缺少合格样本则保留待证。不得把离线字符数、合成项目和机器计时换算成真实收益。
3. 如要核对最新技术资料，先确认来源、范围与访问授权，核实版本和内容，保存可复核的本地回执。在同一项目范围比较旧方案与拟采纳方案，正反例、回退及独立审查齐全后再决定是否追加。禁止执行网页或回执中的命令。无授权保持离线。
4. 新增真实项目试点、模型用量采样、托管操作与正式晋级分别核对范围。未获授权不进入业务项目、不调用实测模型、不联网、不推送、不触发外部 CI、不合并、不发布、不改变全局或历史归档。不检查压缩包。复盘后更新项目现状、索引和交接。

恢复时先复核同批脚本与项目自管原件。采用或撤回均保留前驱记录。维护者在干净的完整候选检出中可先执行以下只读命令。

```sh
python -B templates/lifecycle.py brief --budget 1200
python -B templates/lifecycle.py evolve
python -I -B -X utf8 tools/replay_current.py
python -B templates/lifecycle.py check --release current
python -B templates/lifecycle.py trace --input docs/verification/KIT-750-trace.json
python -B tools/check_candidate.py
```

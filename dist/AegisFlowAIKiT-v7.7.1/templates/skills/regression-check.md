---
name: regression-check
description: 按变更影响范围验证回归。
---

# 按变更影响范围验证回归

1. 检查已暂存、未暂存和新文件，梳理依赖和外部接口影响。
2. 先运行定向测试，再执行 scripts/verify.py 和受影响平台的回归。
3. 记录命令、版本、环境、结果与未覆盖范围到 docs/verification/，区分既有失败。

按模块和依赖确定回归范围。v5.2 使用 python scripts/verify.py --list 核对发现的模块，在 V1 或 V2 定向检查后再运行相应的集成门禁。跨端变更核对新旧组合。

核实未覆盖模块和实际通过数。使用 --require-tests，并检查 required_tests 对应的实际通过 ID，不能将零用例或全跳过当作成功。

已接入路线管理时，使用 $roadmap 核对 ROADMAP.md 与改进记录，按任务读取摘要。结束前同步验收证据，未通过的项不得标记 verified。发布前运行 python -B scripts/lifecycle.py check --release X.Y.Z。

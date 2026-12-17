# KIT-530C 默认基线保护

用户要求防止开发代码误写真实项目。L3，沿用 Python 和 Git。候选 5.3.1，保留 main 与现用全局。套件本身没有生成项目的 deploy/quality_gate.py 或 scripts/verify.py，使用自己的回归入口。

- AC-C1 在 common/environment.py 统一检查写入入口。允许已确认的 main，拒绝开发、分离头、未同步提交、发布范围变更或版本冲突，双作用域在写入前检查。只读诊断可用。
- AC-C2 历史发布副本按记录校验，提示核对同级 dist，拒绝覆盖或自动切换。仅临时测试目标允许开发代码。
- AC-C3 运行 python -B -X utf8 tools/test_publish_dist.py 和 tests/run_without_archives.py，验证正常接入、拒绝零写入和回退。失败时保留现用 main 和原历史版。

已完成对应验收，详见[结果与边界](../verification/KIT-530CD.md)和[设计决定](../decisions/ADR-530C.md)。

# KIT-741C · v7.4.1 发布与归档

[源码发布](../verification/BASELINE-7.4.1.md)使用 PR #34 的正式提交。归档只追加本次核验的目录并更新维护记录。[维护追溯](../verification/KIT-741C-trace.json)从本次源码发布起算，四条路线沿用发布前验证的实现提交。

## KIT-741D · 发布后复核

在归档后的完整 main 检出依次执行以下检查。核对正式提交、19 个版本共 2432 份文件、当版清单和四条继承路线。出现差异时先保留记录并核实来源，禁止覆盖历史目录。

~~~sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-741C-trace.json
~~~

# KIT-740C · v7.4.0 发布与归档

[源码发布](../verification/BASELINE-7.4.0.md)使用 PR #32 的正式提交。项目内归档只追加本次核验的目录和维护记录，保留历史原件。[维护追溯](../verification/KIT-740C-trace.json)从本次源码发布起算，六条路线沿用发布前已验证的实现提交。

## KIT-740D · 发布后复核

在归档后的完整 main 检出依次执行以下检查。核对正式提交、18 个版本共 2299 份文件、当版清单和六条继承路线。出现差异时先保留记录并核实来源，禁止覆盖历史目录。

~~~sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-740C-trace.json
~~~

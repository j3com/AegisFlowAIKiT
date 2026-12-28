# KIT-750P · v7.5.0 发布与归档

[源码发布](../verification/BASELINE-7.5.0.md)对应 PR #36。归档只追加本次核验的目录并更新维护记录。[维护追溯](../verification/KIT-750P-trace.json)从本次源码发布起算，52 条路线分别引用发布时实现文件最后一次非合并提交，逐一核对文件对象。

## KIT-750Q · 发布后复核

在归档后的完整 main 检出依次执行以下检查。核对正式提交、20 个版本共 2570 份文件、当版清单和 52 条继承路线。出现差异时先保留记录并核实来源，不覆盖历史目录。

~~~sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-750P-trace.json
~~~

原始发布提交保留候选交接，归档检出记录正式源码。已有项目按[升级与迁移](../../README_AI_KIT.md#v750-项目改进迁移)另行预览，保留手改。

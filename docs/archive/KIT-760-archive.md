# KIT-760C · v7.6.0 发布与归档

[源码发布](../verification/BASELINE-7.6.0.md)对应 PR #38。归档追加本版原件及清单，保留历史字节和模式。[维护追溯](../verification/KIT-760C-trace.json)从本次源码发布起算，五条路线分别指向发布时实现文件最后一次非合并提交。

## KIT-760D · 发布后复核

在归档后的完整 main 检出依次执行以下检查。核对正式提交、21 个版本共 2709 份文件、当版清单和五条继承路线。出现差异时先保全记录并核实来源，禁止覆盖历史目录。

~~~sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-760C-trace.json
~~~

原始发布提交保留候选交接。已有项目按[升级与迁移](../../README_AI_KIT.md#v760-站点签收迁移)另行预览。启用严格模式前核实名单、时间回执和登记结果，保留手改。

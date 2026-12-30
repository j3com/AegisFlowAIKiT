# KIT-770G · v7.7.0 发布与归档

[源码发布](../verification/BASELINE-7.7.0.md)对应 PR #40。归档追加本版原件及清单，历史内容和文件模式保持不变。[维护追溯](../verification/KIT-770G-trace.json)从本次源码发布起算，逐条引用实现文件截至发布时的最后一次非合并提交。

## KIT-770H · 发布后复核

在归档后的完整 main 检出依次执行以下检查。核对正式提交、22 个版本共 2861 份文件、当版清单和 82 条继承路线。若有差异，保留证据并停止切换，禁止覆盖历史目录。

~~~sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-770G-trace.json
~~~

原始发布提交保留候选交接。仅在获准的临时旧项目按[使用说明](../../README_AI_KIT.md)验证更新。核对正式来源、版本、缓存和授权，下载后逐项对照清单，确认项目文件与原登记不变。项目升级、文档登记和全局切换各自需要授权及独立恢复验证。

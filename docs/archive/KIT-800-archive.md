# KIT-800B · v8.0.0 发布与归档

[源码](../verification/BASELINE-8.0.0.md)与[初始追溯](../verification/KIT-800-trace.json)保持不变。[归档追溯](../verification/KIT-800B-trace.json)以正式提交为基准，继承最后一次功能提交的 15 条原始路线。

## KIT-800C · 发布后复核

在归档合并后的完整 main 中核对 26 个版本共 3477 份原件、Git 模式与清单。按[工作区复核](KIT-781E.md)使用独立留存的摘要。切换前保护后续手改，并核对副本恢复及项目登记。核验失败停止操作，禁止覆盖历史。

~~~sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-800B-trace.json
~~~

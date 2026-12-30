# KIT-771C · v7.7.1 发布与归档

[源码发布](../verification/BASELINE-7.7.1.md)对应 PR #42。归档追加本版原件及清单，历史字节和模式保持不变。[维护追溯](../verification/KIT-771C-trace.json)从本次源码发布起算，六条均继承实现文件截至发布时的最后一次非合并提交 750562b。保留[原始发布追溯](../verification/KIT-771-trace.json)。

## KIT-771D · 发布后复核

在归档后的完整 main 检出依次执行以下检查。核对正式源码、23 版共 3014 份文件、当版清单和六条继承路线。出现差异时先保留原件和证据，停止切换，禁止覆盖历史目录。

~~~sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-771C-trace.json
~~~

原始发布提交保留候选交接。安装前核对[升级和恢复](../../README_AI_KIT.md#v771-路径兼容)，在副本检验登记、手改保留及快照恢复。现有项目升级和全局切换分别核对授权。

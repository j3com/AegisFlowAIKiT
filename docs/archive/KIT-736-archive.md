# KIT-736D · v7.3.6 发布和项目内归档

[源码发布](../verification/BASELINE-7.3.6.md)使用 PR #30 的正式提交。项目内归档只追加本次已核验的目录和维护记录。历史原件保留，旧项目不会自动迁移。[维护追溯](../verification/KIT-736D-trace.json)从本次源码发布起算，沿用 README.md 与 README_AI_KIT.md 各自最近一次实现提交。

## KIT-736E · 发布后复核

在归档后的完整 main 检出执行以下只读检查。核对发布提交、17 个版本共 2166 份文件、当版清单和两条继承路线。出现差异应保留记录并核实来源，不得覆盖历史目录。

```sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-736D-trace.json
```

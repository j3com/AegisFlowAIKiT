# KIT-530A 统一维护目录与版本发布

2026-12-17 · Windows · Python 3.11.9 · Git 2.55.0.windows.2

按用户指定的英文名和路径统一维护与交付入口。风险为 L2，本轮只增加本地维护工具和文档，在隔离副本验证发布。现有套件接口、发布基线、全局配置和远端均不改动。

## 实现与复核

- 新维护仓库从本地 v5.3.0 main 独立检出，保留原候选分支，未配置远端。起点 `b51df025bc80818b1bec3a19cf08f354e0e8cbb8`，Git 树 `75d1f46fb1e8c1a5bc1c5e388feb7b0a15260a91`。
- 对照本机历史记录 `../v5.2.4/docs/verification/KIT-524T.json` 的 files 和 preserved，原版、新工作区及 Git 提交的 114 份发布文件 SHA-256 逐一匹配。
- 本地复核 [导出脚本](../../tools/publish_dist.py) 与 [隔离测试](../../tools/test_publish_dist.py) 的来源、路径和覆盖保护。工具及维护文档在发布清单外。具体流程见 [目录说明](../../ARCHITECTURE.md) 和 [决策](../decisions/ADR-530A.md)。

## 验证

- `python -B -X utf8 tools/publish_dist.py --dry-run` 预览 114 个文件，版本来自当前提交的 VERSION。正式的同级 dist 保持空目录。
- `python -B -X utf8 tools/test_publish_dist.py` 通过 4/4。临时副本验证预览、导出、校验、两个测试版本独立保留、同名拒绝覆盖、排除维护资料、非法版本、未提交修改、篡改、缺失及额外文件和目录。
- 隔离发布副本内，用 `init_ai_kit.py --stack backend --governance standard --skill-policy local --all` 对临时项目先预览再初始化。预览零写入。执行 `manage_ai_kit.py --registration --json` 返回 PASS，登记 87 份文件，关键项 12/12。重复升级预览零计划，90 份项目文件摘要不变，套件副本再校验通过。
- `python -B -X utf8 tests/run_without_archives.py` 在隔离环境启用原生钩子和浏览器，Windows 164/164，耗时 305.097 秒，退出码 0，无跳过。逐项比对 KIT-524T 的 full.ids，无遗漏或新增。原始本地日志 `build/layout-regression.log` 的 SHA-256 为 `5a1d855e0d31174106c19c47c218f748f8dd220baa3f1d98739f1d844eee2d02`。

## 边界

本轮无正式版本构建、安装、默认基线切换或远端发布。仅在 Windows 做本地目录验证，未重跑 Linux 或托管 CI。按约定排除三项归档场景。真机、现场与性能验收不适用于本次目录调整。

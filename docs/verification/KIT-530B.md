# KIT-530B 验证记录

2026-12-17 · Windows · Python 3.11.9 · Git 2.55.0.windows.2

1. 切换前比对 KIT-524T 发布清单、原版、新维护工作区和 Git HEAD，114/114 份 SHA-256 匹配。维护仓库 `git fsck --full --no-dangling` 通过。原仓库全量检查报告 origin/HEAD 指向已不存在的远端跟踪分支。原始元数据按现状保留。指定 main 和 kit-524s/candidate-v5.3.0 两分支检查通过。迁移前后两份仓库的分支引用、9 个提交和 163 个可达对象一致。
2. 全局 AGENTS.md 按字节核对，仅套件路径变化。清单、22 份受管技能及用户独立 code-review 摘要不变。`python -B -X utf8 manage_ai_kit.py --scope global --upgrade --dry-run --json` 切换前提示路径不一致，切换后零待写入，仍按约定提示保留 code-review。
3. 旧目录被进程占用，首次整目录移动失败后已恢复 .git 并核对原文件。再次按已核验的条目迁移。原 .git 备份逐文件一致。运行 `python -B -X utf8 tools/publish_dist.py --verify` 通过，历史目录与提交 `b51df025bc80818b1bec3a19cf08f354e0e8cbb8` 的发布内容一致。
4. `python -B -X utf8 tools/test_publish_dist.py` 通过 4/4。从新入口在临时目录以 backend、standard、local 和 --all 预览及初始化。预览零写入。新入口和历史版分别执行 --registration 及 --upgrade --dry-run，两者均登记 87 份文件、关键项 12/12、升级零计划，90 份项目文件摘要不变。
5. 本轮未修改套件脚本或模板，按路径影响执行上述专项回归。未重跑完整非归档套件或 Linux。未检查 ZIP，未构建新版本、重装技能、推送、触发外部 CI 或改动业务项目。设备、现场和性能验收不适用。

## 2026-12-17 旧目录清理复核

原 v5.3.0 空目录首次重试因占用失败。确认路径安全并完成清理后，复核旧路径已不存在。历史版 114 份文件、Git 备份、全局清单与 22 份受管技能均与迁移记录一致。全局升级预览零待写入，独立 code-review 保留。此次仅清理空目录和同步文档，未更改发布代码。

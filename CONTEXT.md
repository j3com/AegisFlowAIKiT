# AegisFlowAIKiT 项目现状

AegisFlowAIKiT 是 AI 工程开发与项目交付全生命周期治理套件。初始化、升级、恢复和登记诊断见 [套件使用说明](README_AI_KIT.md)。推荐 Python 3.10+ 和 Git 2.30+。核心脚本和本地发布工具使用 Python 标准库。集成回归另需 Node、npm、Playwright、Chromium 及原生 Git 钩子运行环境。

## 2026-12-17 默认入口与历史版本

- 本目录是唯一维护源，起点为 v5.3.0 的 main 提交 `b51df025bc80818b1bec3a19cf08f354e0e8cbb8`，对应 [PR #4](https://github.com/j3com/AegisFlowAIKiT/pull/4)。本地独立检出保留原候选分支。远端 origin 指向 [j3com/AegisFlowAIKiT](https://github.com/j3com/AegisFlowAIKiT)。推送前核对最新 main。维护工具与文档纳入版本控制，build/ 下的缓存和回归日志由 .gitignore 排除。
- [KIT-530B](docs/archive/KIT-530B.md) 已将本机默认入口切换到本目录 AegisFlowAIKiT。正式版本号仍为 5.3.0。历史源码在 `../dist/AegisFlowAIKiT-v5.3.0`。原 v5.3.0 空目录已清理。指定候选 v5.2.1 保留。未修改受管技能和清单，无新依赖或持久环境变量。
- [ADR-530B](docs/decisions/ADR-530B.md) 取代 ADR-530A 的旧路径保留约定。此前切换记录现存于 `../版本备份/v5.2.4/docs/decisions/ADR-524T.md`，阅读历史记录时需对照新位置。
- [ADR-530A](docs/decisions/ADR-530A.md) 将迭代与版本发布分开。新版本在同级 `dist` 中各占一个目录。此调整没有引入运行依赖或持久环境变量。
- [维护与发布命令](ARCHITECTURE.md) · [维护目录建立记录](docs/archive/KIT-530A.md) · [下一步](TASK_CONTEXT.md)

# AegisFlowAIKiT

AegisFlowAIKiT 是面向已有代码库的 AI 工程治理套件。它把项目规则、任务交接、测试和交付证据放进仓库，帮助开发者与 AI 代理在换人、换会话或换工具时接着做同一件事。

[版本能力演进](版本说明.md#版本能力演进) · [使用手册](README_AI_KIT.md) · [升级与恢复](README_AI_KIT.md#六升级恢复和卸载) · [Apache-2.0](LICENSE)

## 能用它做什么

| 场景 | 做法 |
| --- | --- |
| 接手任务 | 从任务索引和交接摘要定位当前工作，按需展开规则、任务卡和审批原件。 |
| 开发与评审 | 把需求、实现、测试和提交关联起来，用本地检查和 CI 发现漏测或证据冲突。 |
| 发布与交付 | 分开记录构建、部署、恢复和验收，保留审核人确认的依据。 |
| 持续改进 | 将复发问题沉淀为回归用例，用可比样本复核 Token 用量、工时和返工。 |

适用于通用、Web、Android、机器人、后端和嵌入式项目。套件生成治理文件和脚本。业务工程、编译环境、模型服务和生产授权由项目方提供。

## 快速体验

准备 Python 3.10+。使用源码时建议 Git 2.30+。核心命令仅依赖 Python 标准库。在可信的已批准 main 检出或完整正式发布目录中运行。使用发布目录时跳过前两行。

```sh
git clone https://github.com/j3com/AegisFlowAIKiT.git
cd AegisFlowAIKiT
python -B -X utf8 doctor_release.py doctor --mode kit --strict
python -B -X utf8 init_ai_kit.py --project-root "../demo" --stack general --governance standard --skill-policy local --all --backup --dry-run
```

先确认 `../demo` 指向可用的试验目录。预览只列出计划。若体检失败或出现冲突，先看[常见问题](README_AI_KIT.md#常见问题)。确认后仅去掉最后一行的 `--dry-run` 再执行，保存快照号。下面的命令在套件目录检查登记结果。

```sh
python -B -X utf8 manage_ai_kit.py --scope project --project-root "../demo" --registration
```

全新完整安装应显示 `PASS`。打开目标目录的 `AGENTS.md` 和 `TASK_CONTEXT.md`，用[首个任务示例](README_AI_KIT.md#完成第一个任务)开始。已有登记的项目请走[升级流程](README_AI_KIT.md#六升级恢复和卸载)。项目操作不会切换全局配置。

## 按需查阅

- [登记差异与退出码](REGISTRATION.md) · [配置测试和必测项](专项验证配置.md)
- [路线、交接和效率计量](templates/LIFECYCLE.md) · [多工具同步](README_AI_KIT.md#五多工具同步)
- [生产放行](templates/deploy/GOVERNANCE.md) · [现场实施与恢复](templates/deploy/README_DEPLOY.md)

## 参与和联系

通过 [Issues](https://github.com/j3com/AegisFlowAIKiT/issues) 提供版本、平台、脱敏复现步骤和预期结果。提交 PR 时说明影响、兼容性及[验证结果](README_AI_KIT.md#九验证套件自身)。请勿公开凭据、私有项目内容或快照。安全问题请先私下联系维护者。

维护者 [j3com](https://github.com/j3com) · [j3com@sina.com](mailto:j3com@sina.com) · [Apache License 2.0](LICENSE)

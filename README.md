# AegisFlowAIKiT

AegisFlowAIKiT 是面向已有代码库的 AI 工程治理套件。它把项目规则、任务交接、测试和交付证据放进仓库，帮助开发者与 AI 代理在换人、换会话或换工具时接着做同一件事。

[版本能力演进](版本说明.md#版本能力演进) · [使用手册](README_AI_KIT.md) · [升级与恢复](README_AI_KIT.md#六升级恢复和卸载) · [Apache-2.0](LICENSE)

## 能用它做什么

| 场景 | 做法 |
| --- | --- |
| [范围核对](README_AI_KIT.md#v810-迭代范围核对) | Git 项目可选核对暂存、未暂存及新增路径，遗漏时先补清单，再按实际风险决定阅读和测试范围。 |
| [项目迭代](README_AI_KIT.md#v800-项目迭代) | 按项目风险安排阅读与测试。用同一条反馈关联修订选择、复验与独立审查，遇到复发重新评估。 |
| [任务自评](README_AI_KIT.md#v780-任务自评) | 开工和验收时优先提示一项风险。确认方案后再修订，复测并独立审核。 |
| [产品交付文档](README_AI_KIT.md#v770-产品交付文档) | 按变更定位受影响章节，按受众编制与验读离线交付中心，复核后冻结目录。 |
| [稳定版提醒](README_AI_KIT.md#稳定版提醒与下载) | 经同意后在编码任务开始时检查 GitHub。当前窗口确认具体版本后，自动下载到项目私有缓存并核验。 |
| 接手任务 | 从任务索引和交接摘要定位当前工作，按需展开规则、任务卡和审批原件。 |
| 开发与评审 | 把需求、实现、测试和提交关联起来，用本地检查和 CI 发现漏测或证据冲突。 |
| 发布与交付 | 分开记录构建、部署、恢复和验收，保留审核人确认的依据。 |
| 持续改进 | 按[项目风险和反馈](README_AI_KIT.md#v750-项目改进迁移)选择试验，复测后复用经验，[跨会话核对技术来源](templates/LIFECYCLE.md#跨会话保留来源回执)，跟踪 Token、工时和返工。 |

适用于通用、Web、Android、机器人、后端和嵌入式项目。套件生成治理文件和脚本。业务工程、编译环境、模型服务和生产授权由项目方提供。

## 快速体验

准备 Python 3.10+。使用源码时建议 Git 2.30+。核心命令仅依赖 Python 标准库。在可信的已批准 main 检出或完整正式发布目录中运行。使用发布目录时跳过前两行。

以下命令使用当前用户主目录下的 `AegisFlow-demo`，由套件展开 `~`。从源码根目录、仓库内版本目录或独立离线副本运行都指向同一位置。请用空目录，并确认它在套件和归档目录之外。若已有同名目录，两条命令都改用另一个空目录的绝对路径。

```sh
git clone https://github.com/j3com/AegisFlowAIKiT.git
cd AegisFlowAIKiT
python -B -X utf8 doctor_release.py doctor --mode kit --strict
python -B -X utf8 init_ai_kit.py --project-root "~/AegisFlow-demo" --stack general --governance standard --skill-policy local --all --backup --dry-run
```

核对预览列出的绝对路径，预览不会写入。若体检失败或出现冲突，先看[常见问题](README_AI_KIT.md#常见问题)。确认后仅去掉最后一行的 `--dry-run` 再执行，保存快照号。下面的命令在套件目录检查登记结果。

```sh
python -B -X utf8 manage_ai_kit.py --scope project --project-root "~/AegisFlow-demo" --registration
```

全新完整安装应显示 `PASS`。打开目标目录的 `AGENTS.md` 和 `TASK_CONTEXT.md`，用[首个任务示例](README_AI_KIT.md#完成第一个任务)开始。已有登记的项目请走[升级流程](README_AI_KIT.md#六升级恢复和卸载)。项目操作不会切换全局配置。

曾用旧示例的用户请先[找回原项目并备份](README_AI_KIT.md#v736-快速体验目录迁移)。

## 按需查阅

[站点签收迁移](README_AI_KIT.md#v760-站点签收迁移)说明如何核对跨日和离线补录的日期依据。

[回执校验与迁移](README_AI_KIT.md#v742-回执校验迁移)说明如何复核阶段状态、测试统计、签收原件和 npm 旧清单。

[计时口径](README_AI_KIT.md#v741-计时口径迁移)说明如何分开核算机器耗时和人员工时，避免合计时混用两类记录。

[精细计时与读取计划](README_AI_KIT.md#v740-计量和读取计划迁移)说明如何核算失败成本，以及为什么本次需要完整阅读。

- [登记差异与退出码](REGISTRATION.md) · [配置测试和必测项](专项验证配置.md)
- [路线、交接和效率计量](templates/LIFECYCLE.md) · [多工具同步](README_AI_KIT.md#五多工具同步)
- [生产放行](templates/deploy/GOVERNANCE.md) · [现场实施与恢复](templates/deploy/README_DEPLOY.md)

## 参与和联系

通过 [Issues](https://github.com/j3com/AegisFlowAIKiT/issues) 提供版本、平台、脱敏复现步骤和预期结果。提交 PR 时说明影响、兼容性及[验证结果](README_AI_KIT.md#九验证套件自身)。请勿公开凭据、私有项目内容或快照。安全问题请先私下联系维护者。

维护者 [j3com](https://github.com/j3com) · [j3com@sina.com](mailto:j3com@sina.com) · [Apache License 2.0](LICENSE)

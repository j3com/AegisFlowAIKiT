# KIT-700H · 干净检出后的团队接入复核

2026-12-20，Windows，功能提交 1898321。验证从同一个本地 Git 提交拿到的文件能否支撑路线技能和反馈流程。只用可信临时项目，不向仓库添加私有登记、备份或凭据。

## 接入步骤

1. 维护者检查计划共享的派生文件和项目技能，确认没有个人配置、敏感内容或禁止分发的材料。参照[同步说明](../../README_AI_KIT.md#在本地提交后检查团队共享范围)从完整工作副本执行 `--check-shared`，仅选择按需目标。记录返回的本地提交编号。缺项先查忽略策略，不自动添加文件。
2. 在干净的本地独立检出中核对相同提交。完整 v7 项目逐一检查下列十份文件是否已随提交提供、可读、非空。核对项目自己的治理文件和脚本来源，不能为通过检查而补空表或覆盖已有路线。旧项目先按实际接入范围复核。
   - 项目规则与交接包括 AGENTS.md、CONTEXT.md、TASK_INDEX.md、TASK_CONTEXT.md、ARCHITECTURE.md。
   - 路线与反馈包括 ROADMAP.md、LIFECYCLE.md。
   - 运行入口包括 scripts/context_check.py、scripts/lifecycle.py、scripts/portfolio.py。
3. 在受信项目根目录执行下列只读命令，核对各自退出码、交接焦点和路线条目。根摘要仅用于定位，阅读适用规则和技能原文。新项目可初始化为空路线。已有项目应额外核对需求、验证记录和反馈证据是否完整。

```powershell
python -B scripts/context_check.py --strict --json
python -B scripts/lifecycle.py check
python -B scripts/lifecycle.py status
python -B scripts/lifecycle.py brief --budget 1200
```

4. 从使用的工具入口实际打开引用的路线技能。若只共享三种工具的原生分文件，新检出缺少 .agents/ 时，维护者的重新渲染检查不能直接作为消费方检查。不得上传私有登记或复制个人技能来凑齐结果。
5. 开发检查通过后，仍应运行项目要求的构建和回归。发布另行核对真实目标版本与审批记录。初次对照误用了 `check --release current`，六份新检出均没有 VERSION，命令拒绝。保留该结果并按生成项目工作流改用日常 `check`。有 VERSION 时才可用 current，空路线不能发布。

## 实测

用临时分发副本安装七种完整配置，启用本地技能和全部按需目标。各创建一次本地提交，再分别以 LF、CRLF 检出到含中文及空格的独立路径。通用及机器人使用 Git SHA-256 仓库，另五个使用 SHA-1。无仓库与空仓库检查均拒绝。14/14 新检出未携带 .ai-kit，十份文件均可读，按需共享、交接、日常路线、状态和摘要命令成功，检查后工作区干净。未连接外部客户端。

通用项目另测三种提交各两种换行。完整共享时五种入口都能定位路线技能。忽略 .agents/ 时只有三种原生分文件可用，五目标联合核对失败。仅忽略 ROADMAP.md 时，五种技能可达且共享核对通过，但 check 和 brief 拒绝。以上均不改变工作区。

再从完整通用项目逐项排除文件，每次只排除一份。技能及入口核对六次均通过。下表区分工具主动拒绝和脚本本身无法运行。

|提交缺项|交接检查|check|brief|status|
|---|---|---|---|---|
|LIFECYCLE.md|通过|通过|通过|通过|
|ARCHITECTURE.md|通过|通过|通过|通过|
|TASK_CONTEXT.md|拒绝|通过|拒绝|拒绝|
|scripts/portfolio.py|通过|通过|通过|失败|
|scripts/lifecycle.py|通过|无法启动|无法启动|无法启动|
|scripts/context_check.py|无法启动|通过|失败|失败|

ARCHITECTURE.md 允许在部分项目中缺省。LIFECYCLE.md 是路线技能引用的反馈说明。完整项目漏交这两份文件时，需额外检查。现有共享核对仅检查规则与技能，不能据此签署完整接入或自动批准发布。下一步见 [KIT-700I](../tasks/KIT-700I.md)。

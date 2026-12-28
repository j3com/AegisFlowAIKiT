# AegisFlowAIKiT 维护规范

先读 [项目现状](CONTEXT.md)、[任务索引](TASK_INDEX.md)、[当前交接](TASK_CONTEXT.md) 和 [目录与发布流程](ARCHITECTURE.md)。

- 仅在本目录 `脚本\AegisFlowAIKiT` 维护源码、测试、工具和维护文档。保留历史目录和已发布内容。任何修订回到本目录完成。
- 本目录也是本机默认基线入口。接入项目时先确认当前检出为已批准的 main 版本，核对 VERSION 和发布范围内的变更。若在开发分支或存在未确认的发布差异，改用 dist 中经核验的对应正式版。禁止自动切换分支或丢弃改动。
- 新版输出到项目内 `dist/AegisFlowAIKiT-vX.Y.Z`。正式发布并核验后，另用独立分支提交该版本的全部原件和清单。运行 `python -B tools/check_dist.py` 复核历史。不得提交压缩包或临时产物。版本来自已提交的 `VERSION`。禁止在版本目录继续开发、覆盖旧版或复制整个工作区交付。
- `main` 保留最新已确认的基准版。开发和候选使用独立分支。发布目录、合并到 main、切换本机默认基线是独立操作，执行前分别核实范围和授权。
- 保留用户手改。只在临时项目中验证初始化、升级和恢复，隔离 CODEX_HOME 与 Git 配置。未经授权不改真实全局、业务仓库或远端，不触发外部 CI。不检查 ZIP。
- 脚本修改后按 [测试说明](README_AI_KIT.md) 启用原生钩子和浏览器，运行 `python -B -X utf8 tests/run_without_archives.py`。发布工具另跑 `python -B -X utf8 tools/test_publish_dist.py`。报告失败和跳过项。
- 用 [路线技能](templates/skills/roadmap.md) 维护 [ROADMAP.md](ROADMAP.md)。先用 python -B templates/lifecycle.py brief 定位任务，检查用 python -B templates/lifecycle.py check --release current。摘要只辅助定位，根文档和授权要求保持有效。按 [项目改进流程](templates/LIFECYCLE.md#项目改进循环) 在任务开始与复盘时执行 python -B templates/lifecycle.py evolve，独立审查后再记录建议。
- 双亲合并前按 [合并核对](docs/archive/KIT-700P.md) 固定本次追溯区间、双亲、树和完整消息，执行 tools/merge_guard.py 预演。合并后以实际 main 对象加 --actual 复核。维护专项另跑 python -B -X utf8 tools/test_merge_guard.py。
- 每次正式迭代由发布维护者更新[版本能力演进](版本说明.md#版本能力演进)。准备候选时拟好一行用户可感知的变化，正式晋级前核对 VERSION、迁移说明、验收结果和首页入口，随版本提交。正式发布后按 main 首次引入该版本的提交复查，每个正式版本只保留一行，未单发的修订归入实际交付版本。维护提交不新增版本，禁止回写历史 dist。
- 阶段结束同步上下文和任务索引，在 [当前交接](TASK_CONTEXT.md) 保留一个下一步。发布结果与安装、验收分开记录。

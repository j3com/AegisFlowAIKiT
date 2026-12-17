# KIT-530C 与 KIT-530D 验证记录

2026-12-17 · v5.3.1 候选 · 起点 db439f0 · 代码及工作流提交 603104a37b14a3c95b940605a08cc5fdcf0cb00b

## AC-C1 / AC-C2 来源保护

修改前，在独立开发分支对空的临时项目执行通用初始化，产生 84 个计划项且写入清单。修改后对另一空路径执行相同调用，退出 1，提示核对 main 和 dist，未创建目标目录。

运行 `python -B -X utf8 tools/test_publish_dist.py`。Windows 本机 10/10，含已确认 main 写入、只读诊断、开发分支及分离头、未跟踪与暂存变更、提交漂移、版本与摘要变化、隔离目录越界、双作用域、候选禁止正式导出、版本共存及同名保护。仅在临时克隆模拟已确认的 main，不写真实全局。发布预览为 117 份文件，含来源记录。

## AC-C3 本地非归档回归

Windows，Python 3.11.9。开启原生钩子及浏览器后运行 `python -B -X utf8 tests/run_without_archives.py`。

| 轮次 | 结果 | 本机日志 |
| --- | --- | --- |
| 首轮 | 163/164，test_manifest_guard_numbers 失败 | build/guard1.log |
| 修订后 | 164/164，无跳过，298.569 秒 | build/guard2.log |
| 发布专项 | 10/10，20.894 秒 | build/publish2.log |

原测试固定把 5.3.1 当成高版本，候选升到此版本后不再满足测试条件。改为当前补丁号加一，保留拒写和文件不变断言。全部 164 个测试 ID 与此前非归档清单一致。日志为忽略的本机文件。

## AC-D1 / AC-D2 GitHub Actions

[分支 push 运行 50054865195](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50054865195) 与上述提交逐字核对。工作流权限为 contents 只读。两端均用 Python 3.11、Node 22，准备 Playwright 后运行发布预览、发布专项及非归档回归。下表来自各作业的 unittest 汇总和步骤状态。

| 作业 | 发布专项 | 非归档回归 |
| --- | --- | --- |
| [Ubuntu](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50054865195/job/154310369283) | 10/10，2.299 秒 | 164/164，84.366 秒 |
| [Windows](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50054865195/job/154310369613) | 10/10，11.974 秒 | 164/164，365.868 秒 |

实际验证了 push。面向 main 的 pull_request 仅核对配置，未创建 PR 或修改分支保护。未检查 ZIP、发布正式目录、改业务项目、安装真实全局或触发设备与现场验收。运行时长仅作记录。

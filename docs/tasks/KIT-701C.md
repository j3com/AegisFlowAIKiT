# KIT-701C · 再修订候选托管决策

先核对 [KIT-701B 本地结果](../verification/KIT-701B.md)。正式 v7.0.0 与 4c64dda 保留。没有新授权时只读复核本地，不推送、不建 PR、不触发 CI。

1. 确认候选分支、最终提交与干净工作区。以 [追溯输入](../verification/KIT-701-trace.json) 中的 35ae33c 为基点，逐项核对 5 个本版要求。用独立保存的反馈摘要运行以下命令。
2. 另行确认是否允许在目标仓库推送新独立分支、创建不合并 PR 和双平台验证。若获准，先核对远端主线和分支占用。基点、提交、树或范围漂移时重新预演和验证。
3. 核对 Windows 和 Ubuntu 的实际检出与日志，分别核对 267 项非归档、17 项发布、13 项合并专项及全部 46 条路线。后续合并参考 [KIT-700P](../archive/KIT-700P.md)，使用本次基点、树与完整消息。合并、发布、切换全局分别核实授权。

```powershell
python -B templates/context_check.py --strict --expect-phase candidate --expect-version 7.0.1 --json
python -B templates/lifecycle.py check --release current --expect-feedback-sha256 ed656adafd4f6e421a6037571f4ef4a7ffba02f7ebddc6cc5df7ddedf5f0fc3f
python -B templates/lifecycle.py trace --input docs/verification/KIT-701-trace.json
```

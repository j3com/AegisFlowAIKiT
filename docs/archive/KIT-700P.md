# KIT-700P · 维护合并核对

目标为阻止缺少类型和任务编号的合并消息再次进入正式历史。L3。依据 REQ-11 / TEST-11、REQ-18 / TEST-18。维护工具单独测试，保持 131 份交付文件不变。不得替换旧版追溯输入、修改历史或重发。

- AC-1 用正式版本原始输入复核 105d813 的 commit_policy 失败，保留父提交及历史证据。
- AC-2 合并前以完整历史、固定双亲和预期树预演严格 trace。任务、消息、范围、树或来源不符均拒绝。
- AC-3 合并后核对真实 SHA、实际消息、双亲、目录树和逐条追溯。预演结果不能替代真实结果。
- AC-4 执行维护专项、发布专项及非归档回归，核实两平台。维护资料保留 source，不声明读者本机已安装。

## 操作与复核

在已审查的维护检出执行 [merge_guard.py](../../tools/merge_guard.py)。输入须来自完整历史和独立审查记录。仅支持目标为候选祖先的双亲合并。若目标前进，更新分支、追溯输入与固定点，重新审查并重跑。工具不推送、合并或查询托管平台。工作流仅运行 [隔离反例](../../tools/test_merge_guard.py)，不能替代下列步骤。

1. 复核目标分支、候选 SHA 和 PR 临时合并树，要求目标与审核基点一致，候选树等于通过双平台检查的预期树。核对 [本次维护输入](../verification/KIT-700P-trace.json) 的 base、check 和版本，41 项均显式继承 105d813 之前已验证的实现。逐条检查来源、文件内容和区间内变更。原始 [发布输入](../verification/KIT-700-trace.json) 保持原判。
2. 在完整本地对象库中运行以下命令。示例使用 PowerShell，变量分别绑定独立核对的候选提交、预期树和合并后的实际 main 提交，均使用完整对象 ID。标题按提交规则并包含准确任务 ID。使用平台合并接口时显式传入相同标题和正文，并锁定候选 SHA。

```powershell
$check = @(
  '--base', '105d81341cd9148bc2e5e9864f29f8960c67ed44',
  '--head', $candidate, '--tree', $expectedTree, '--task', 'KIT-700P',
  '--source', 'docs/verification/KIT-700P-trace.json',
  '--title', 'chore: KIT-700P guard merges and synchronize v7.0.0 handoff',
  '--body', 'Verify the maintenance range and retain the original release trace result.'
)
python -B -X utf8 tools/merge_guard.py @check
```

3. 预检在临时克隆中生成合并对象，核对完整消息、双亲顺序、树、路线和严格追溯。只接受退出码 0 和 mode=preview。合并前再次核对远端与授权，防止目标漂移。平台仍可能并发更新目标。
4. 实际合并后独立核对 PR 返回值与远端 main 完全一致，取回真实对象，再执行 `python -B -X utf8 tools/merge_guard.py @check --actual $actualMain`。确认退出码 0、mode=actual、revision 与 main 相同，另核对 main 双平台实际日志。失败时停止同步与晋级，保留失败记录并按新授权追加修订，不改写历史。

回归命令为 `python -B -X utf8 tools/test_merge_guard.py`。覆盖平台默认标题、任务前缀碰撞、缺类型、正文差异、双亲、树、浅历史、目标漂移、错误输入、用例缺失和区间内已有不合规提交。仅本地测试通过不代表托管合并成功。

# KIT-700L · 完整 Git 项目交接与发布预演清单

适用于启用共享反馈约定、有 VERSION 的完整 v7 项目。应在隔离、受信的完整检出上执行。仅做本地复核。每次交接和发布前分别执行，失败、工具过旧或输入缺失即停止，不得删去参数重试。

1. 由审核方在项目外核对目标修订、版本、反馈原件及所引用证据。通过独立渠道取得完整提交号、版本和原件 SHA-256。禁止从待验文件、同一 PR 或执行日志临时生成预期。保留审核来源与适用范围。确认无并发写入、稀疏检出、忽略的替代文件或隐藏索引变更。
2. 核对受信套件来源、发布清单与脚本版本。预演时用已经核验的隔离分发。下例使用 PowerShell 7，需 Git 和 Python。在受信目录运行，固定套件、项目根目录和三项独立预期。保持证据和记录原始字节。控制台输出需按项目要求脱敏。
3. 在受信环境定义下列函数，再调用 `Test-KitReviewedFeedback -Kit $Kit -Project $Project -Commit $Commit -Version $Version -ReviewedDigest $ReviewedDigest`。捕获异常的调用方须将失败传递到外层。项目 scripts/lifecycle.py 或 deploy/quality_gate.py 与受信模板逐字节不符（包括自动换行或用户手改）立即停下，保留原件，在副本比对、迁移与重审，禁止覆盖。仅执行套件侧的检查器。

```powershell
function Test-KitReviewedFeedback {
    param([string]$Kit, [string]$Project, [string]$Commit,
          [string]$Version, [string]$ReviewedDigest)
    $ErrorActionPreference = 'Stop'
    if ($ReviewedDigest -cnotmatch '\A[0-9a-f]{64}\z' -or
        $Commit -cnotmatch '\A(?:[0-9a-f]{40}|[0-9a-f]{64})\z' -or
        $Version -cnotmatch '\A[0-9]+\.[0-9]+\.[0-9]+\z') { throw 'invalid_input' }
    $Kit = (Resolve-Path -LiteralPath $Kit).Path
    $Project = (Resolve-Path -LiteralPath $Project).Path
    $head = git -C $Project rev-parse --verify HEAD
    if ($LASTEXITCODE -ne 0 -or $head -cne $Commit) { throw 'wrong_commit' }
    $changes = git -C $Project status --porcelain --untracked-files=all
    if ($LASTEXITCODE -ne 0 -or $changes) { throw 'dirty_checkout' }
    if ((Get-Content -Raw -LiteralPath "$Project/VERSION").Trim() -cne $Version) { throw 'wrong_version' }
    python -B "$Kit/sync_ai_rules.py" --project-root $Project --check-project --json
    if ($LASTEXITCODE -ne 0) { throw 'materials' }
    python -B "$Kit/templates/context_check.py" --project-root $Project --strict --json
    if ($LASTEXITCODE -ne 0) { throw 'context' }
    $trusted = "$Kit/templates/lifecycle.py"
    if ((Get-FileHash -LiteralPath $trusted -Algorithm SHA256).Hash -cne
        (Get-FileHash -LiteralPath "$Project/scripts/lifecycle.py" -Algorithm SHA256).Hash) {
        throw 'review_installed_script'
    }
    if ((Get-FileHash -LiteralPath "$Kit/templates/deploy/quality_gate.py" -Algorithm SHA256).Hash -cne
        (Get-FileHash -LiteralPath "$Project/deploy/quality_gate.py" -Algorithm SHA256).Hash) {
        throw 'review_production_gate'
    }
    python -B $trusted check --root $Project --release $Version --expect-feedback-sha256 $ReviewedDigest
    if ($LASTEXITCODE -ne 0) { throw 'feedback' }
}
```

4. 迁移已有项目时先独立备份，再在副本运行 manage_ai_kit.py --upgrade --backup --dry-run，核对警告和文件差异。手改的旧门禁会保留，LIFECYCLE.md 也可能保留旧说明。核实脚本和文档后再按授权迁移并复测。用 --restore 加备份编号在副本验证回退。
5. 通过只覆盖该版本及更早版本。保留命令退出码、提交、版本、环境及待办结论。普通 check 允许 open 和 review，不能代替上述检查。记录或证据内容、提交、版本变化后重新独立审核。该函数没有验证审核人身份、Git 隐藏标志或本地环境可信性，也不会自动执行集成、准备审批或签发版本。
6. 未启用反馈的普通项目继续按其约定检查资料、上下文、路线及发布条件。反馈不可共享时，原授权环境独立核查原件及证据，向接收方仅传获准的结论、目标和阻塞状态。接收方不得用空数组或缺文件证明无阻塞。需要审核结果却未取得时停止晋级。
7. 另核对同一提交的风险范围、测试 ID、集成证明、人工检查、审批、回退点、部署和签收条件。参考[覆盖与实测](KIT-700L.md)。共享项目不得把反馈原件、审核人私有配置或未脱敏日志随意写入工作流和产物。

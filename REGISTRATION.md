# KIT-524Q · 项目登记状态诊断实验版

本目录从 v5.2.4 基准提交 84d4e9d 派生。仅用于只读评估，保留原 VERSION。不要把本目录设为用户默认安装来源。

在本目录运行以下 PowerShell 命令。项目路径应指向已经获准检查的本地目录。

```powershell
$Project = (Resolve-Path -LiteralPath (Read-Host "项目根目录") -ErrorAction Stop).Path
python -B -X utf8 .\manage_ai_kit.py --registration --project-root "$Project" --json
$LASTEXITCODE
```

去掉 --json 查看文本输出。诊断不触发安装、备份、升级或项目命令。支持 --dry-run，拒绝 --backup、--force 及非项目作用域。请保管好私有清单，不要上传。

## 单独安装的组件

仅安装交接、UI 验证或同时安装这两项时，汇总为 components_only。components 列出本机组件，covered 和 required 只统计对应技能、脚本和 AGENTS.md。交接为 2 项，UI 验证为 4 项，组合为 5 项。AGENTS.md 只按组件规则块核对模板，保留其余项目内容。独立组件未包含完整项目门禁，因此完整匹配也会显示 WARN 并退出 0。关键项未登记、缺失、组件模板不同或标记重复则 FAIL，退出 1。项目配置损坏或混有其他登记路径时不会改用组件模式。

## 如何判断

JSON 第一行对象为汇总（数组的第一个元素）。命令正常返回时先看 status，再看 registration。输出 FAIL 时退出 1，WARN 和 PASS 退出 0。命令行语法错误由 argparse 处理。读取失败或结构错误可能只有 FAIL 和 message。

- absent 表示缺少本机清单，无法确定项目配置。
- empty 表示已有项目配置，登记文件数为零。
- partial 表示已登记部分文件，关键项覆盖不全。
- covered 只表示 12 个关键路径均有登记。即使 covered，文件缺失或模板变化仍会报 FAIL。

其余行仅列出差异。record 对照本机登记摘要，template 对照本工具根据清单中的项目配置生成的内容。match 表示一致，eol 表示将磁盘 CRLF 还原为 LF 后一致，missing 表示缺少文件。unregistered 表示无登记，changed 表示与登记摘要不同，different 表示与当前模板不同，unchecked 表示该路径只做登记核对。内容差异可能来自旧版、定制或手改，需人工确认。

完整项目的关键项为 .githooks 下的 commit-msg、pre-commit、check.py，scripts 下的 install-git-hooks.py、ci_check.py、verify.py，GitHub 的 ci-quality-gate.yml，以及 deploy 下的 config/governance.json、quality_gate.py、risk.py、test_counts.py、kit_core.py。缺登记、缺文件、模板不同或钩子非 LF 均会阻断。普通 CRLF 仅提示。非关键项只比对现有登记，未登记的其他路径不在推断范围。项目笔记等既有内容变化通常只需复核 WARN。

## 处理建议

对照维护者审核过的项目提交。若缺少登记，由保有原清单的维护者执行升级预览并核对差异，再按团队流程同步修改。不要借用他人的清单、直接改摘要或强制接管。此诊断无法证明清单来源可信、项目测试通过或远端 CI 已生效。

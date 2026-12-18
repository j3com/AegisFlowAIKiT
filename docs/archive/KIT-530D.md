# KIT-530D 套件自身的自动回归

L3，依赖 KIT-530C、GitHub Actions、Python、Node、Git 和 Playwright。用户仅授权推送独立分支并验证 CI，不合并、不改保护规则、标签、业务仓库或全局。

- AC-D1 在 .github/workflows 中添加只读工作流，分支推送及面向 main 的 PR 运行套件非归档测试与发布工具专项。失败或跳过要退出非零，不检查 ZIP。
- AC-D2 本地验证后核对远端提交和实际运行结果，保留失败记录。正式基线不变，出现问题仅修订试验分支。

已完成对应验收，详见[结果与边界](../verification/KIT-530CD.md)和[设计决定](../decisions/ADR-530C.md)。

---
name: doc-check
description: 复核产品分册、章节和已编制的本地首页，区分内容检查、交付与现场签收。
---

先从受信套件执行 manage_ai_kit.py --project-root PROJECT --registration --require-docs --json。无登记先核对受控来源和工具，禁止直接执行不可信项目脚本。选择获准受众，在项目根执行 python -B scripts/documents/main.py audit --audience customer。清点缺项、草稿、未适用依据和工具变化。

对已编制的同一构建执行 python -B scripts/documents/main.py check --release RELEASE_DIR --type customer --audience customer，再以 open 代替 check 查看首页路径。缺失或漂移应停止。预览不启动浏览器。缺技能的 CI 可直接运行同样的命令。

人工检查链接、岗位、截图、敏感内容和独立审批原件。按 $delivery 核验五类交付要求与两项外部摘要。分列资料检查、软件测试、部署、现场和客户签收。不得自批或将 PLAN 当成验收。

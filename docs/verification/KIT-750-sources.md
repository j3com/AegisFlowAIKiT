# KIT-750 · 如何选择项目改进试验

2026-12-26 复核。以下资料用于设计约束。公开入口的可用性、正文理解和项目回归分别评价。

|一手资料|可验证的做法|边界|
|---|---|---|
|[Anthropic 的代理评估方法](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)，2026-01-09|把能力探索与稳定回归分开。试验同时包含应允许和应阻断的例子，保留前后结果|不将一次过关外推到全部任务或人员工时|
|[OpenAI 的 Harness engineering](https://openai.com/index/harness-engineering/)，2026-02-11|将反复出现的问题转为局部、可执行的检查。以签收解析为例，将新发现的误判沉淀为独立回归|实践适用性须在本地证明。页面摘要只用于发现变化|
|[NIST SSDF v1.1](https://csrc.nist.gov/pubs/sp/800/218/final)，2022-02-03，及[项目页](https://csrc.nist.gov/projects/ssdf)|按风险决定验证范围，保存根因、复发、修复和复核记录|没有进行认证或全量符合性评估|

[固定目录](../../templates/frontier.py)还提供 AndroidX、Chrome、PostgreSQL、ROS 2 Control 和 Zephyr 的官方入口。按项目声明推荐，产品和实际依赖版本须另行核对。机器人项目也可能没有使用 ROS。来源目录不覆盖所有技术栈，不自动下载或执行示例。

最初的资料调查中八个入口可读。独立直连工具试验有五处成功，AndroidX、Chrome 和 Zephyr 超时。离线回归用可控响应测试限制和失败分支。本地复核不重试联网。已知的动态内容会导致摘要变化，必须人工检查原文和版本差异。不得将超时计作未变或将摘要声明当作权威签名。

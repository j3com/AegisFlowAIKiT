# v7.0.0 发布事实

2026-12-21。[PR #13](https://github.com/j3com/AegisFlowAIKiT/pull/13) 发布提交为 105d81341cd9148bc2e5e9864f29f8960c67ed44，双亲为 f8c371e2ca2ada68cab1aaca2474de6e36ba4f67 与 7acc06e1c6ab2219f4b1360e503c8e5293e08146，树为 36ac7ed6b397aea93c58eea3ca39307af4430557。

[候选分支](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50718566125)、[PR](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50718617000) 及 [main](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50728053158) 各有 Ubuntu、Windows 两个成功作业。各通过 16 项临时发布专项与 259 项非归档回归。候选与正式提交的树一致。版本目录包含 131 份源文件及 BASELINE.json，原始清单 SHA-256 为 cd60f874b54e6c416d23d0fad9c79c915e4c5da9bf3dce360882cff44d07736a。请在完整历史的独立检出中固定发布提交再核验。后续维护提交的清单将不同。此记录不证明任何读者已经安装。

## 保留的历史失败

[原追溯输入](KIT-700-trace.json) 从 f8c371e 起检查。候选通过 41 项。正式提交的合并消息缺类型前缀和任务编号，严格 trace 返回 commit_policy。主工作流的 check --release current 不检查提交格式。后续提交不会消除这次失败，禁止改写历史、关闭检查或将维护区间的结果记为原版本通过。

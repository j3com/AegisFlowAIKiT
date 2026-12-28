# TEST-115 · Windows 临时路径复审

两名只读审查者分别核对 9ddae05 至 c71567f。6461b88 仅规范化维护工具创建的临时根目录，保留项目路径、链接、快照和完整门禁。七项辅助输入中仅 tools/replay_policy.py 改变，原依据暂停复用。

- Spec 由 review750o_spec 复核。同一目录的长路径与真实 8.3 别名下，历史修订、6461b88 与当前观察各 18 组逐项匹配。两条新增回归在两种路径下均通过。
- Standards 由 review750o_standards 复核。真实短路径下独立重放，核对六笔原决定、前驱 5afc5c67 和新依据 8c8c4f44。错误依据和前驱均被拒绝。

两人均确认[实践](KIT-750-policy6-practice.md)、[评估](KIT-750-policy6-eval.json)与[提案](KIT-750-policy6-trial.json)一致。初版策略误放 9 组、误拒 0 组，当前允许 5 组从关联测试开始，阻止 13 组局部起步。仅同意追加[套件内后继提醒](KIT-750-policy6-decision.json)。完整变更范围仍需独立核对相邻文件，审查不包含发布批准。

# KIT-750D · 原候选隔离复现

对照 8c46246。所有输入均为合成项目或已授权的套件内记录，未联网。

- Web 任务仅改 src/view.css。没有 quality.json 时把 quality.example.json 从 standard/L0 改为 strict/L4，或新增匹配 src/** 的 L4 规则，建议仍为 L1、targeted、consult。独立复核发现开发门禁已采用示例中的高风险配置。重复字段也被遗漏。
- 四组临时项目的增强检查均为 PASS 17/17。web + backend、android + robot、robot + android、embedded + robot 的建议均缺少叠加栈来源。原有声明只记录了主栈和最低风险。
- 将此前不存在的 src/AGENTS.md 替换为同名目录，已采纳记录仍返回 consult。含 NUL 的实现、用例及指令，或非 UTF-8 的指令只改变原始摘要，在旧建议存在时返回 recheck，材料本身未被拒绝。
- 仅含 BOM 和空白的实践在引用摘要吻合时返回 consult。verdict 第一行为 test_view PASS，第二行为 FAIL，同样被采纳。
- 原接口只允许手工输入来源摘要。单独提供超时回执的 source_reports 字段得到 evolution_request。这是新增的离线交接能力，旧入口没有宣称支持该字段。

保留旧候选用于复算。建议仅供参考，未发现此次差异会取消正式门禁。

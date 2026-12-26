# KIT-750E · 策略实践独立复核

2026-12-26。两名 gpt-6.3-astra 高推理档只读审查代理复核 0ef7708 至 51d325f，随后独立复核 76fd5db 和累计差异。技术结论仅限套件项目中的回归提醒，不授权发布、部署或替其他项目采纳。

## Standards

review750d_standards 在首次复算后发现输入检查只比较普通文件。删除 quality.json 同名空目录后仍能通过原对照。修订后复跑该反例得到 fixture_changed，五项工具专项通过。18 组旧版误放 9、误拒 0，修订后残余 0。原件、来源和前驱符合要求，同意追加本地查阅实践。

## Spec

review750d_spec 独立检查两版 36 次调用并复现空目录遗漏。修订后删除、替换、新增目录和新增目录内容均触发 fixture_changed。未改动的目录按预期回退。原始试验、当前依据及空前驱一致，同意追加本地查阅实践。独立复核中硬链接仅模拟了链接数。

两轴均同意按[原提案](KIT-750-policy-trial.json)追加[本地决定](KIT-750-policy-decision.json)。工具只执行受信本地 Git 中的固定原件，不能用任意外部仓库替代。另在两种换行检出各核对 15 项，固定摘要的文件保持 LF。普通来源台账按每个检出自身的原始字节核对前后，跨检出核对内容。历史决定及外部来源原件保留。

## 固定原件

- tools/replay_policy.py `415001955acf2313211492da1b8211cebdf59762c961154a041f10bce10268b5`
- tools/test_candidate.py `df5e1942cf9b1137bfde0e653dd5a7102c8f96b23781339fa86576f36582d388`
- docs/verification/KIT-750-policy-eval.json `dd7f2d327d88c23c55d398b0504705f7f011baa9b51777aa0ad0347c5f454886`
- docs/verification/KIT-750-policy-practice.md `053c521ee81a5a7f2c170051246fe47ccb7dd01316c3faa37c35cb88640ddc5e`
- docs/verification/KIT-750-policy-trial.json `7ec91eb8a946fba6ced2f36c7c86f1f50db36bd2063b6a481a3c58e3b3630a9d`
- docs/verification/KIT-750-policy-decision.json `fe5aa3b5c4f6ce3b780f6442e45d849011f7a71d90e6e753aed766afd8b56877`

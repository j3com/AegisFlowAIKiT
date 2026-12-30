# v7.7.1 发布事实

<!-- project-version: 7.7.1 -->
<!-- release-commit: d28d805593f56b256295792d378a732c170f1a43 -->

2026-12-30，[PR #42](https://github.com/j3com/AegisFlowAIKiT/pull/42) 发布提交为 d28d805593f56b256295792d378a732c170f1a43，双亲为 e389ed85b13e976bad619288339d913d4c2e0680 和 d5c0bc54903040a1f46393f4db46be07f5567a84，树为 e70dc47fec3a5714eaabc789215b992264219b30。实际消息、双亲、树及[六条新增追溯](KIT-771-trace.json)已核验。

[候选分支](https://github.com/j3com/AegisFlowAIKiT/actions/runs/52729351489)、[PR](https://github.com/j3com/AegisFlowAIKiT/actions/runs/52729381384) 和 [main](https://github.com/j3com/AegisFlowAIKiT/actions/runs/52742568391) 的 Windows 和 Ubuntu 检查均通过。每个作业非归档 474/474、候选 37/37、合并保护 14/14、发布 36/36，覆盖 244 条路线。

[正式目录](../../dist/AegisFlowAIKiT-v7.7.1/)含 152 份原件和 BASELINE.json。清单 SHA-256 为 4cb21385988f73f8ed38bd41d1259e206c2a2ad8c4b8e0322cee9b5cf87f4062。见[归档核验步骤](../archive/KIT-771-archive.md)。

本版修复严格警告设置下的路径检查。交接证据遵循宿主规则，交付路径统一校验 Windows 保留名。Python 3.15 尚未实跑。升级前请[预览并备份](../../README_AI_KIT.md#v771-路径兼容)，不要覆盖用户手改。发布不会自动升级业务项目。

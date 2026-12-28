# KIT-750F · 原缺陷与修订对照

本机临时项目。六个原始测试在旧实现全部失败。追加联合署名及路径大小写对照出现两个失败和一个无信号错误。配套协议测试在保护加入前也先失败。补修后按同一组断言运行，以下九项通过。

- test_dependency_basis PASS
- test_dependency_boundaries PASS
- test_dependency_scope PASS
- test_practice_reviewers PASS
- test_unmapped_neighbor PASS
- test_claims PASS
- test_evolution_exchange PASS
- test_review_names PASS
- test_review_pairing PASS

原 13 组盲测中的五组无效审核现被拒绝，未映射的同目录变化变为 recheck，另七组保持原行为。辅助文件、祖先规则、声明增删均可使旧依据失效。跨目录共用输入只读一次，未读无关辅助文件正文。显式输入只影响建议，仍保留正式门禁。

两个涉及的命令分别替换入口或助手，四组配套漂移均返回 review_upgrade_required。四组 brief 正常。无效声明停止，先从可信副本核对三份脚本和项目自管输入，重新登记，旧决定保留，验证后另行复核。

# KIT-750N · 计量回归

实现 71b2e73。按仓库测试入口在 Windows 的 Python 3.11.9、3.12.14、3.14.6 中分别复跑原有十四项及新增八项。三次结果一致，均无跳过。

- test_strict_cohort PASS
- test_study_cohort PASS
- test_audit_receipts PASS
- test_audit_partition PASS
- test_audit_windows PASS
- test_audit_precision PASS
- test_audit_boundaries PASS
- test_audit_cli PASS

256 种失败、缺侧及批次组合与独立计算一致。两个工作段和两个暂停段共 14,400 组，与逐单位集合运算一致。5,583 种有效，8,817 种因暂停落在工作范围外拒绝。正常样例为 170 Token，显式传 -1 或 1200 作为对账读取预算均拒绝。未验证真实收益。

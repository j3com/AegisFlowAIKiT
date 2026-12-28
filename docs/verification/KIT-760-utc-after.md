# KIT-760 · UTC 整秒复核

9ff8ad3 在解析前检查时分秒范围，保留原 24:00:00 拒绝用例并补 23:60:00、23:59:60 和午夜前后一秒对照。Python 3.11.9、3.12.14、3.14.6 在本机临时生成项目各通过六项，无跳过。原 85 组计数样本独立复算无偏差。

- test_clock_contract PASS
- test_clock_calendar PASS
- test_clock_binding PASS
- test_clock_compatibility PASS
- test_registration_signoff PASS
- test_signoff_rate_counts PASS

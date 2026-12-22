# EV-14 原版对照

在 v7.2.0 维护提交 ecf1a24 上仅加入本轮恢复用例。运行 python -B -X utf8 -m unittest discover -s tests -p test_lifecycle.py -k recovery -v，4 项中原项通过，新增 3 项共 36 个子例失败。

- 时钟 3 例，包括未来一微秒、跨时区实际未来和未来一秒，未抛出 drill_time。
- 用途 30 例，包括非完成标记、空值和类型错误，未抛出 recovery_purpose。
- 命令行 3 例，未来时间与单侧计划返回成功。合成记录仅用于验证检查器。

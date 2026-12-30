# KIT-780 · 原门槛复验

Windows Python 3.11.9。eee9f88 精简项目规则后读取 2195 个字符。7607093 以原始两字段失败 JSON 和退出码 1 拒绝输入，建议另送标准错误。未改旧断言，运行以下命令，三项原回归与十七项新增专项通过。

~~~sh
python -B -X utf8 -m unittest discover -s tests -p test_lifecycle.py -k efficiency_rules -k retirement_commands -k stage_receipt_commands -v
python -B -X utf8 -m unittest discover -s tests -p test_advice.py -v
~~~

- test_efficiency_rules PASS
- test_retirement_commands PASS
- test_stage_receipt_commands PASS
- test_gate_priority PASS

另在 Python 3.11、3.12、3.14 各跑十七项，严格弃用警告下通过。只验证本地候选，不替代完整回归和发布前复核。

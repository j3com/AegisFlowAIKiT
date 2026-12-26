# 交付签收变更时同时检查漏判和误拒

适用于套件内签收判定变更。来源见[技术评估](KIT-750-sources.md)。把新的边界问题写成旧版失败的正反样例，在下一次调整解析规则时优先执行。人工核对验收标准和原始记录，禁止通过改写原件取得通过。

1. 在可信候选检出执行 `python -B templates/lifecycle.py evolve`。要定位本项，可把 `{"task":"KIT-750","files":["templates/deploy/acceptance.py"],"limit":30}` 放入项目内临时输入，用 evolve --input 给出相对路径。核对 TEST-108 及 FIX-750-108。consult 才可参考本条。若为 recheck，先复算并复核依据。
2. 在隔离环境执行 `python -B -m unittest discover -s tests -p test_validation.py -k test_signoff_rate_counts -v`。对照版本为 847fa49。向其同名测试目录仅复制新测试文件，在独立副本中执行同一命令。旧版应报告 45 个偏差。逐项结果按 [测试文件](../../tests/test_validation.py) 中 reject 和 accept 两组的次序核对。每次修复同时保留应拒和应放案例，增加相邻字段、分隔符和计数单位交叉对照。
3. 对比变更前后的误拒和漏判。若任一原先正确的行为退化，停止采纳并保留失败输入。用现有恢复流程在副本切回旧版，继续人工核对原件。出现复发时登记新运行并暂停旧建议，重评或独立审核撤回。执行完整非归档回归和原有门禁。

适用边界为约定的签收计数和明确否定。不得据此判断任意自然语言、实际完成日期或现场交付。原始客户材料不进入复用台账。

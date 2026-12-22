# KIT-730 · 历史行为

在 v7.2.1 的 348de6e 用六阶段合成事件及真实临时 Git 仓复现。测试集为 TEST-55 至 TEST-57。撤权附件改为 purpose=plan 或 result=FAIL 后按原件计算摘要，status 均进入 retire，带事件且 check=true 的 trace 仍 PASS。发布检查仍拒绝退役版本。综合回执与四份合格凭据为对照。

旧 system 忽略试验字段 rollback_mode=online。两仓从 1.1.0 逆序回退至 1.0.0，旧消费者仅接受 1.0.0 时中途不兼容，仅接受 1.1.0 时终点不兼容。两组均返回顺序。原功能未承诺在线兼容。旧 dependencies 对含 packages 的输入忽略试验字段 format=python。未发现绕过既有 npm 审批。

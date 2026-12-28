# KIT-750F · 审核标识与实践依赖的独立技术审查

2026-12-26。对照 3b4e2b0，审查路径为 dea147f、4afe124、5ee5b48。两位只读审查代理分开复核。首轮和补修后分别保留证据。见[初始反例](KIT-750-inputs-before.md)、[混用反例](KIT-750-pairing-before.md)、[首轮回归](KIT-750-inputs-after.md)和[验收条件](../tasks/KIT-750F.md)。

## Standards

review750d_standards 首轮查出孤立 U+0345 被大小写折叠成字母。另有 Windows 文件拼写漂移，可使 MotorControl.py 由 L4 降至 L2。补修后检查每个成员折叠前的内容和文件真实拼写，拒绝目录和文件大小写别名。复验实际风险为 L4/full，仅改上级规则触发重新核对。硬链接拒绝路径在独立审查中以模拟链接数覆盖，维护者另用真实临时硬链接复测。evolve 的职责仍较集中，属于维护性建议。末轮九项专项和十二组混用验证通过，同意关闭四条反馈。

## Spec

review750d_spec 查出联合署名只有单侧空格时可混入作者，单改祖先规则、删除清单项未提示受影响实践，Windows 同一文件大小写变化可能误报未映射的邻项。复验合规邮箱别名保留，规则与清单增删正确重评，旧反馈标识有效。二轮另发现两份中间候选沿用同一协议编号时可漏掉检查。末轮独立混用三版旧脚本，十二组请求均拒绝，十二组 brief 正常。同批脚本可以读取辅助项及正常审核。另五项专项通过，同意关闭四条反馈。

## 自验与范围

首轮复审新增的反例产生五个断言失败和一次缺少信号的索引错误。修订后九项专项和二十四项扩展验证通过。对旧协议 1 添加测试，先确认旧行为未拦截，再提升至协议 2。固定实现 5ee5b48，以下原件按 SHA-256 核对。十二组单文件替换和九项专项通过。待审状态下发布检查返回 unresolved_feedback。保留之前的三十九项反馈及原始证据。

本次只关闭 FIX-750-122、123、126、127。技术复核不证明人员真实身份，也不批准新的实践或正式发布。未新增第三方依赖或持久变量。

- templates/lifecycle.py `4402d91f56501bbb0cadf707c09a7f012b8081ab9fa0fcf5a2cbd192e3099e82`
- templates/evolution.py `97a4e0ebad4b74124a515abe4612685a9c3c9ff1f2a9df04ad852cd119769fc6`
- templates/portfolio.py `baeb13a8d642cb497f02dbc855d18b80c4a915f0eda4a0ff30a6e2500b4676b7`
- tests/test_lifecycle.py `a6e220bc49f87188dfeddde14721499f284212079d71ad67433ea1e0408f74f8`
- tests/test_evolution.py `849b385a856a02119502986d22086b023f8c1af0c96c2f9fe988c98fcb8ccce6`
- tests/run_without_archives.py `670f15d4f4b138e32bff7bb7bcfe4a5309d55a894d1df5f5991ec21f89200dba`

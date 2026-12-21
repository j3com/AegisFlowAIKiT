# KIT-701B · 修订前

2026-12-21，在 4c64dda 仅加测试和任务材料，执行[专项命令](../tasks/KIT-701B.md)和 tools/test_merge_guard.py -k evidence_guard -v。当时 4 个测试方法累计 31 次断言失败、9 次异常，合并标题另有一次异常。后续补充正例和辅助脚本测试，不用扩展后的数量替代首次记录。

- EV-01，PASS=0 以及先 PASS 后 NOT TESTED 均被接受并生成临时审批草稿。
- EV-02，对象和重复清单被视为覆盖并生成草稿。部分元素类型引发 KeyError 或 TypeError。
- EV-03，Git 和 SVN XML 均把 TASK-7.1 算给 TASK-7，反而漏掉完整子任务。合并标题句号误入编号。

没有正式审批或部署。

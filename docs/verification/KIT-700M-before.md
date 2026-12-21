# KIT-700M · 2026-12-21 修订前复现

Windows，b54123b，隔离 Git 项目。分别从工作区移除已提交的未关闭反馈和空事件历史，执行 production --prepare，两次均返回 DRAFT，期望均为拒绝。--finalize 均因工作区变更被拒绝。

test_committed_lifecycle_deletion FAIL

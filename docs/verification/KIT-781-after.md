# KIT-781 · 更新助手复验

功能提交 61c6aa8，Windows Python 3.11.9。严格弃用警告下更新专项 18 项通过。新增四项均在完整非归档回归中通过。

- test_update_missing_publication PASS
- test_update_incomplete_registration PASS
- test_update_publication_retry PASS
- test_update_unverified_fallback PASS

三棵历史树的离线响应在候选安装副本上复跑 39 组。对比 v7.8.0，只有 7 组的提示不同，其中 6 组使用归档前的登记，1 组使用去掉正式依据的登记。所有状态、退出码、请求序列及复用结果相同。错误回执仍只有 status 和 hint，未发下载票据。第 21599 秒复用，第 21600 秒重查，未核验后可立即重试。另测收到下载授权后登记变化，重新验证拒绝且票据失效，第二次使用未发请求，两次均无下载。

四个临时项目逐个恢复，按相对路径及 SHA-256 核对 108、127、127、108 份。手改保留，冲突助手拒绝登记且未执行。无冲突时更新助手登记 16/16，组合登记 19/19 或 29/29，重复升级零计划，快照后的新改动阻止恢复。

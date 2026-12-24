## Android
- 按 MVVM 分离 ViewModel、Repository 和 Compose 页面。用不可变 StateFlow 暴露状态，页面通过 collectAsStateWithLifecycle 收集。可取消协程绑定生命周期，禁止主线程阻塞 I/O。
- 最小权限原则，覆盖拒绝、永久拒绝、进程重建、后台恢复。密钥及签名材料不得写入仓库。
- 使用项目 Gradle Wrapper。分别记录单测、Lint、Debug 构建和实机验证。横屏、平板、分屏按可用宽度适配，检查 WindowInsets、放大字体与深浅主题。

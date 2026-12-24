# Android 应用

## 编码约束

遵循单向数据流，UiState 不持有 Activity、View 或导航控制器。协程不得吞掉 CancellationException，耗时操作使用可替换调度器。Compose 状态提升，列表提供稳定 key，避免重组中触发 I/O。

## 架构

UI 事件 → ViewModel → UseCase → Repository → 本地或远端数据源，状态按相反方向返回。明确 feature 和 core 的依赖、一次性事件消费、缓存权威来源和过期策略。关键标识用 SavedStateHandle 或适合的持久层恢复。

## 最小链路

先为一个事件写 ViewModel 状态序列测试，替换调度器和数据源，接通一条读取和回显路径。验证加载、空、拒绝、离线、恢复及过期响应。

## 诊断

对齐 Logcat、ANR 栈、重组计数、Flow 取消与订阅次数、Room 迁移结果。Release 独有故障对比 R8 映射和序列化字段，禁止关闭混淆充当修复。

## 验收

进程重建、权限撤回、前后台和旋转、数据库跨版本迁移、混淆后序列化、Compose 交互和系统栏适配。

## 单点验证

按实际变体选择测试任务，设备用例须先确认授权目标。分开记录 JVM、模拟器、Debug 和 Release 结果。

```text
./gradlew :<模块>:testDebugUnitTest --tests '<类名>.<方法>'
./gradlew :<模块>:compileDebugKotlin :<模块>:lintDebug
./gradlew :app:connectedDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=<测试类>
```

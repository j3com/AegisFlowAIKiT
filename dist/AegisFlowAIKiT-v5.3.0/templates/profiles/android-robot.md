# Android 机器人

## 编码约束

纯 Kotlin 协议和状态机不依赖 Android 或 JNI。按协议验证长度、字节序、CRC 和异常输入。禁止假定一次读取即完整帧。遥测快照可合并，告警与任务事件需可靠保序和去重，日志设容量上限。

## 架构

Transport 接口连接模拟器、回放器或设备适配器 → 增量解析 → 状态机 → 只读遥测 → UI。隔离通信、媒体和推理资源。维护合法迁移表，保存进度和版本，重启先核对设备状态。手动接管、失联、低电与异常恢复须遵循项目批准的安全策略。

## 最小链路

脱敏采样 → 纯 JVM 帧解析 → 模拟状态迁移 → UI 回读。覆盖黏包、半包、错帧、乱序、重复、过期和重启。校验异常输入不会引起重复执行或自动恢复动作。

## 诊断

按时间源比对原始帧、解析结果、事件序号、队列深度、设备回读与界面时间。视频按 RTSP、WebRTC 或 WHEP 实际链路区分信令、首包、解码和 Surface 呈现。检查 MediaCodec、PeerConnection、JNI 缓冲和音轨的释放。

## 验收

状态迁移表、帧样本与预期、背压与告警完整性、断流重连、主子码流及多路切换、推理并发、首帧和延迟分位数、掉帧、温度和长时内存趋势。记录软件、设备和现场差异。

## 单点验证

根据 JVM 或 Android 模块选择实际 Gradle 任务。调用 $hardware-validation 核对设备证据，$media-performance 核对资源预算。监控画面正常不能推断控制链路可用。

```text
./gradlew :<协议模块>:test --tests '*ProtocolCodecTest*'
./gradlew :<业务模块>:testDebugUnitTest --tests '*MissionStateMachineTest*'
adb -s <已授权序列号> shell dumpsys meminfo <包名>
```

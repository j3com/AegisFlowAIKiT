# 嵌入式固件

## 编码约束

协议、算法和状态机保持宿主机可测，核心层禁止直接依赖厂商 SDK。ISR 禁止阻塞，volatile 不保证原子性或同步。按实时性选择静态分配、固定池或受限动态内存。看门狗依据关键任务健康情况管理。

## 架构

应用装配 BSP → HAL 接口 ← 核心逻辑。按目标板记录时钟、引脚、任务与中断优先级、栈水位和最坏时延。明确 DMA 缓冲所有权，依据目标芯片手册处理 Cache 一致性和对齐。

## 最小链路

先为协议和状态机编写宿主机失败测试，用 Fake HAL 验证边界与超时，再接入 BSP 交叉编译，检查 map 和预算。经授权后执行硬件在环验证。

## 诊断

保存 HardFault 寄存器、对应 ELF、复位原因与任务栈水位。对照时间线排查越界、DMA 与 Cache、并发和总线时序，按板卡记录勘误，避免盲目增加延时。

## 验收

宿主机 ASan/UBSan、静态分析、交叉编译、Flash/RAM 实测、掉电与复位、计数器回绕、升级恢复和 HIL 证据。

## 单点验证

先核对项目 Host 选项、交叉工具链与目标内存布局。预算示例仅适用于 Berkeley size 口径，最终以链接脚本和 map 为准。硬件在环需明确设备和授权，CI 不执行烧录。

```text
cmake -S . -B build-host -DBUILD_HOST_TESTS=ON
ctest --test-dir build-host -R <用例> --output-on-failure
cmake --build build-target
python scripts/firmware_budget.py --config scripts/firmware.json
```

---
name: ui-verify
description: 验收 Web 或 Android 真实界面，核查截图、交互、运行错误和深浅色适配。
---

# UI 验收

先确认目标页面、预期交互、可使用的测试数据及已授权设备。不使用生产账户执行写操作。

## Web
1. 缺少 scripts/ui_audit.mjs 时使用套件 install_ui_verify_skill.py --scope project 安装。先检查项目的 Playwright 与 Chromium，经确认再补装依赖。
2. 按项目命令启动本地服务，运行 node scripts/ui_audit.mjs http://localhost:3000/目标路径 。需要时用 --steps 指定测试步骤，--baseline 对照既有截图。只停止本轮启动的服务。
3. 阅读 .ui-audit/audit-report.json 和六张截图，核对主题确实切换、信息可读、导航折叠、真实数据和溢出。未提供交互步骤时标明交互未验收。不得自动更新基线以消除失败。

## Android
1. 优先运行项目已有 verifyRoborazziDebug 或 verifyPaparazziDebug，查看结果。只有 Preview 时不可宣称已完成截图测试。
2. 通过 adb devices -l 确认设备，明确授权安装的目标序列号、APK 与 Activity。运行 python scripts/android_audit.py --serial SERIAL --activity 包名/Activity ，需要安装时才传 --apk 文件。脚本保留现有日志，读取本次拉起后的 AndroidRuntime 日志。
3. 在设备上分别切换深浅色和横竖屏，检查平板、字体缩放、系统栏与输入法遮挡，在每种状态传入不同 --label 保存截图。结束时恢复设备设置，报告未验证项。

对每项写明证据、失败与阻塞，区分自动检查、人工视觉判断和实际设备验收。

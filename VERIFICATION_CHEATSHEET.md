# 通用软件项目 (Python / Node / Go / Rust 等) 验证

运行 `python scripts/verify.py`。找不到检查命令时请补充实际构建和测试命令。
Web 需安装锁定的依赖，Android 请核对 JDK、SDK 与 Gradle 变体，ROS 2 先加载工作环境，嵌入式需项目工具链。
CI 使用项目实际的依赖管理器、版本与构建参数，按需调整 .github/workflows/ci-quality-gate.yml。
对代码、测试、构建、部署、真机、现场性能分别记录证据，未执行的项目标明原因。

在项目根目录运行 `python scripts/verify.py --list`，按 docs/engineering/WORKFLOW.md 选择 V0 至 V5。

---
name: release-build
description: 用户要求构建正式版本、签名 Release APK 或 AAB、编译冻结版本或归档可分发二进制时使用。仅检查发版条件用 release-check。
---

# 正式版本构建

1. 查看项目构建文件、发布流水线、版本来源、目标平台和变体。优先沿用经过验证的正式构建方式。若有 deploy/release_build.py，阅读同目录的 README_DEPLOY.md，核对 config/build.example.json，将项目实际构建命令和产物白名单写到 config/build.json。不要把密码或签名材料写进配置。
2. 核对 VERSION、Git 提交和版本标签、平台原生版本、签名来源。无授权不修改版本或提交。确认目标范围内的测试、构建依赖和阻塞。先运行 `python deploy/release_build.py --dry-run`，再按授权构建。仅当明确要求归档已有文件时用 `--stage development --collect`，报告其来源。
3. Android 核验 applicationId、versionCode、versionName、ABI、是否可调试和签名指纹。区分 APK 与 AAB。其他平台按实际项目核对架构、启动入口和运行依赖。不能把未签名或未知来源的文件称为已签名正式包。
4. 输出版本、提交、产物路径、SHA256、构建日志位置和未验证内容。打包本身不授权上传或部署。

## v5 发布条件
先用 `python deploy/quality_gate.py --stage production --version X.Y.Z` 确认风险与基准。需要审核时执行 `--prepare` 生成待审核表，保留真实审核人、风险和证据路径。审批不完整时不修改门禁或改走开发包。--collect 仅用于开发归档。正式构建核实产物都在本次刷新，核对清单中的验证编号与版本。

v5.2 所有生产构建均须按 GOVERNANCE.md 第 3 节先通过同提交 staging。审核人核对证据后用 --finalize --staging-id 和 --staging-sha256 定稿。放行方独立核对摘要，传 --approval-sha256。遇到证据变化应重新审核。

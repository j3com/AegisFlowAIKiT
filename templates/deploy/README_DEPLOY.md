# 项目发版与现场实施

工具使用 Python 3.10+ 标准库，离开 Codex 也可执行。构建工具、应用依赖、平台 SDK、OpenSSH、Docker 和 Python 运行时由项目或现场提供。先在测试环境演练。只有项目源码中的 deploy 目录包含打包脚本，客户包中使用 03_一键部署工具。以下示例默认在对应目录执行。

## 执行顺序

先阅读同目录的[工程治理与放行手册](GOVERNANCE.md)。安装后，检查命令默认以项目根目录为工作目录，本文以下命令以 deploy 目录为工作目录。正式构建须先完成评审记录并通过自动检查。生产部署设置 stage 为 production，核实独立可信的 manifest_sha256 或显式传入 --manifest-sha256，同时配置服务检查。开发示例和正式交付不能混用。

## 1. 核对构建配置

脚本优先读取 config/build.json、config/quality.json、config/deploy.json、config/delivery.json，缺失时使用同名 .example.json。可用 --config 传入单个命令对应的配置。保留示例作参考，将现场私有配置存放到包外。命令数组会运行本地程序，请先检查来源与参数。使用系统凭据和 CI 受保护变量，禁止把密码或私钥放进 JSON、日志或交付包。

初始化时根据栈和项目文件选择预设。presets.json 列出 Android、Web、Python、Maven、Gradle、.NET、CMake、ROS 2、嵌入式、Docker、Go、Rust 和自定义示例。请按实际模块、平台、构建变体、架构和交付路径调整。预设不自动安装依赖。多组件可顺序配置多条命令，使用不同 prefix 分隔输出。示例为 Web 静态资源与后端服务归档。

```json
{
  "product": "patrol",
  "commands": [["npm", "run", "build"], ["{python}", "tools/package_service.py"]],
  "artifacts": [
    {"pattern": "dist", "prefix": "web"},
    {"pattern": "build/service/*.jar", "prefix": "service"}
  ]
}
```

pattern 相对项目根目录。目录会收集所有普通文件，单文件和通配符只保留文件名。目录内应只有本次正式产物。不要传入仓库根目录、源文件或现场配置。禁止软链接。构建目录须在 Git 忽略规则中。生成的 .ai-output 已加入忽略规则。项目有 Git 时先处理现有改动，核实当前提交和预期版本。--version、VERSION、package.json 和 HEAD 的版本标签须一致，没有版本文件时显式传 X.Y.Z。

执行生产命令前按 GOVERNANCE.md 第 3 节完成集成和审批定稿。以下在 deploy 目录运行。

```powershell
$Approval = Read-Host "审批定稿 approval_sha256"
python quality_gate.py --version 1.2.3 --run --approval-sha256 $Approval
python release_build.py --version 1.2.3 --dry-run
python release_build.py --version 1.2.3 --approval-sha256 $Approval
```

新构建会拒绝未刷新的产物。确认可复用的已有文件只可用 --stage development --collect，报告将标明收集模式。生产输出在项目 .ai-output/releases/产品-版本，其他阶段写入 .ai-output/releases/阶段/产品-版本，包括 payload、manifest.json 和 SHA256SUMS.txt。构建日志只保存在 .ai-output/logs，可能含敏感信息。已存在版本不会覆盖。

- Android 默认运行 app 的 assembleRelease 和 bundleRelease。只需 APK 时删去 AAB 命令参数和匹配项。用项目自己的正式签名配置，将 apksigner、aapt、keytool 和 jarsigner 加入 PATH。设置 application_id、certificate_sha256 以约束签名。APK 核对版本、包名、ABI、是否可调试和签名。AAB 默认检查基础归档结构、签名和证书。正式 AAB 必须在 build.json 用 bundletool 指向本机受信的 bundletool-all.jar 以执行 validate 并核对版本及已配置的包名。开发环境没有该工具时报告 bundletool_verified 为 false。AAB 不能直接安装，发布前仍需复核应用商店签名与版本。
- Python 的 build、Gradle、CMake、ROS、嵌入式等需相应工具链。ROS 2 使用非符号链接安装。嵌入式只归档产物，不烧录。Docker 预设仅导出镜像，离线现场需经确认另行导入。目录或压缩包内的保密内容与许可证须人工复核。

## 2. 配置站点

每个环境有独立的 type 和 product。product 必须与构建清单一致。以下路径为示例，请换成独立的绝对空目录。Windows 路径可以使用正斜杠。原有应用目录不允许直接接管。现场配置存放在站点 config/ 或外部配置管理系统，程序应从外部读取，不在 current/payload 内写日志、数据库或配置。

```json
{
  "environments": {
    "test": {
      "type": "files",
      "stage": "staging",
      "product": "patrol",
      "root": "D:/sites/patrol-test",
      "protected": true,
      "checks": [{"type": "file", "path": "web/index.html"}]
    }
  }
}
```

根据实际环境在 config/deploy.json 的 environments 下配置站点，参考 config/adapters.example.json。默认仅预览。--apply 允许执行，受保护目标、ADB、SSH、卸载和 production/prod 还需 --confirm 重复环境名。所有命令都需要现场授权，确认参数不会授予额外权限。部署不执行数据库迁移、硬件动作或固件烧录。

```text
python check_environment.py --env test --release ../.ai-output/releases/patrol-1.2.3
python deploy.py --env test --release ../.ai-output/releases/patrol-1.2.3 --dry-run
python deploy.py --env test --release ../.ai-output/releases/patrol-1.2.3 --apply --confirm test
python health_check.py --env test --release ../.ai-output/releases/patrol-1.2.3
```

启用产品分册的目录交付需要来自独立渠道的两个摘要。核实工具来源后，在 03_一键部署工具 运行 python -B verify_package.py --docs-sha256 DOC_SHA --sums-sha256 SUMS_SHA。成功后从 06_使用说明书/交付中心/README.html 进入。不要将核验结果当作现场签收。

普通交付在干净的客户包中先运行 `python -B verify_package.py` 核对全部文件。Windows 可以双击 deploy.cmd，按提示输入配置文件与环境名，核对预览后再次输入环境名确认。客户包从 01_安装程序 自动定位版本，省略 --release。也可运行 Windows 的 .\deploy.ps1 或 Linux 的 sh deploy.sh 并传入同样的参数。首次实施先核对来自可信渠道的 SHA256，再执行包内代码。可把独立保存的 manifest.json 摘要传给 --manifest-sha256。预览仅检查配置、版本、文件和本机工具，不访问实际远端。系统服务需事先配置启动入口、权限与运行环境。

| type | 具体行为与先决条件 |
|---|---|
| files | 将校验过的制品放入站点 current/payload，不注册服务、不运行安装程序。适合离线分发、Windows 免安装目录、静态文件。 |
| systemd | 使用 systemctl 切换已配置的 unit 并检查 is-active。适用于 Linux、Jetson、ROS 2。启动入口应指向 current/payload，现场负责运行用户、环境变量和数据目录。 |
| nginx | 检查 nginx -t 并重新加载已有服务，站点根目录应预设到 current/payload 或其子目录。卸载仅撤下站点文件，不关闭其他站点。 |
| compose | 使用固定 project 和 payload 内的 compose_file。切换时 docker compose down，不删除卷；启动用 up -d --wait --pull never --no-build，镜像须预装。配置 services 可核对必需服务名。 |
| adb | 明确 serial、application_id 和 SHA256 证书指纹。只允许唯一匹配 APK，可用 apk 指定清单内路径。需要 adb、aapt 与 apksigner，执行 install -r 后通过 dumpsys package 回读版本。集成和生产还用 pm path 和 sha256sum 核对单一设备 APK 与本地已验签 APK 完全相同，无法读取或分包时阻断并记录现场状态。不会启动应用、清数据、自动降级或卸载。 |
| ssh | SSH 主机别名须预先核对主机密钥并配置非交互认证。远端 Linux 预装同版本工具及现场配置。设置 host、script、config 绝对路径和 environment。安装时使用 scp 上传 payload 和清单到独立临时目录，复检不上传，核对远端阶段与清单摘要，校验摘要后调用远端 Python。报告记录临时路径，现场按保留策略清理。禁止多跳递归部署。 |

## 3. 验收、恢复和卸载

checks 可添加 file 的 path、tcp 的 host 与 port、process 的 name、http 的 url 和可选 status、contains。只使用安全的只读健康接口。attempts 控制重试次数，上限 10。health_check.py 会执行实际检查，使用 --dry-run 可仅预览。未提供业务检查时只证明已配置的检查通过。上面的 test 示例只验证文件，不能用于正式交付证明。请根据业务增加服务或设备检查后重新部署或复检。应用通信、动作、用户体验和性能需单独现场验收。

执行记录默认保存到 .ai-output/reports 下的独立 JSON 和最近一次 DEPLOYMENT_REPORT.md，可用 --report-dir 指定包外目录。预览不写报告。失败返回非零。现场切换前将原 current 移到 history/backup-时间戳；验收失败时隔离失败版本并尝试恢复旧版和重验。首次失败没有上一版。若原版也未通过检查，按报告核对现场，不继续扩大实施。仅在确认没有进程占用后处理遗留 .deploy.lock。

```text
python rollback.py --env test --dry-run
python rollback.py --env test --apply --confirm test
python uninstall.py --env test --apply --confirm test
```

当前版本校验失败时，常规升级、卸载和回滚会停止。先停用相关服务并保全证据，人工将损坏的 current 隔离到站点外，再确认 history 内备份完整，指定 --backup-id 执行恢复并复验。不要直接删除损坏目录。

rollback 默认取最近备份，可用 --backup-id backup-时间戳 选择。uninstall 将活动版本移入历史，保留站点配置、历史文件和外部数据。文件回滚不会撤销数据库迁移、恢复卷、恢复外部服务设置或自动回退设备系统。ADB 恢复需要经审批的设备专项方案。

## 4. 离线交付

原有交付命令适用于未启用分册的项目。启用时先从项目根运行 scripts/documents/main.py 的 build 和 check，再以 archive --dry-run 核对资料和独立复核范围。三个动作均传入相同的 --release、--type 和 --audience。archive 同时按需提供 --report 和 --config，正式归档另传 --review 与 --review-sha256。独立复核后冻结目录，保留原有阶段和附件要求。

```text
python delivery.py --type offline --report ../.ai-output/reports/实际时间戳.json --release ../.ai-output/releases/patrol-1.2.3 --dry-run
python delivery.py --type offline --report ../.ai-output/reports/实际时间戳.json --release ../.ai-output/releases/patrol-1.2.3
python delivery.py --verify 解压后的产品目录
```

config/delivery.json 的 dependencies、examples、manuals、evidence、changes 只接受相对项目的文件列表。缺少必要类别会阻止交付，非必需空类别在 manifest.json 标明。打包前审查每个附件，手工排查归档内部的源码、密钥、用户数据和日志。工具仅能识别常见扩展名和部分明文特征，不承担完整的机密审计。输出在 .ai-output/delivery 下。优先核对 ZIP 外部 SHA256，在未修改的解压目录上执行清单校验。独立运行需要可用的 Python 与相应平台工具，缺少现场依赖时不能宣称完全离线可交付。


### 5.2 兼容与恢复

启用 scripts/firmware.json 后，构建白名单中应包括唯一的最终 .elf，按项目需要另列 .bin。系统复测归档 ELF 并记录摘要，转换成二进制的步骤由项目核验。ELF 可能含符号与内部信息，交付前应核对可分发范围。站点锁内再次核实当前版本、目标清单与备份选择。遇到状态变化应重新预检。

旧版正式制品缺少 5.2 的集成与审批关联。生产升级前保留历史工具与经核对的恢复材料，在隔离站点验证恢复路径。新工具不会自动改写历史清单来补充证据。

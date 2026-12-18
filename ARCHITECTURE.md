# 维护目录与版本发布

```text
脚本/
├── AegisFlowAIKiT/           唯一维护源和本机默认入口
│   ├── VERSION               版本原文 X.Y.Z
│   ├── common/               初始化与管理入口共享逻辑
│   ├── templates/            生成项目所需模板
│   ├── tests/                套件回归
│   ├── tools/                套件自身的发布工具与测试
│   ├── docs/                 维护记录
│   └── build/                忽略的本地测试输出
├── dist/                     独立版本目录
│   ├── AegisFlowAIKiT-v5.3.0/  已归档的历史源码
│   └── AegisFlowAIKiT-vX.Y.Z/  后续按版本号发布
└── 版本备份/                 本机历史记录与原 Git 元数据
```

例如，若以后批准的版本号为 `5.3.1`，输出为 `脚本\dist\AegisFlowAIKiT-v5.3.1`。示例不代表已立项或已发布。

## 默认入口与稳定版本

本机从 AegisFlowAIKiT 接入新项目，实际版本取决于当前检出。默认入口必须与已确认的 main 基准版及用户全局声明一致。开发或候选分支上的改动可能直接影响本机初始化工具。接入前核对分支、提交、工作区和 VERSION。若有差异，使用已验证的对应正式版本目录。历史源码和旧 Git 元数据的保留位置见 [ADR-530B](docs/decisions/ADR-530B.md)。

## v5.3.1 候选的保护范围

命令行先执行 [来源检查](common/baseline.py)。Git 入口使用本地 origin/main 作为正式提交记录。独立发布目录另附 BASELINE.json。使用前核实来源和远端新鲜度，见 [ADR-530C](docs/decisions/ADR-530C.md)。发布预览可以在干净的候选提交上运行，正式导出要求 main 与本地 origin/main 已对齐。

[套件自身 CI](.github/workflows/kit-regression.yml) 独立于 templates/workflows 中面向生成项目的模板。CI 只读检出，在系统临时目录准备 Playwright，先运行发布预览与专项，再运行非归档回归。任何一端失败都需要核对对应作业日志。

## 在 AegisFlowAIKiT 根目录操作

1. 确认新版范围后在独立分支维护代码、版本说明和 `VERSION`。核对 [发布清单](common/baseline.py) 中的 `FILES` 和 `FOLDERS`。新增根文件或目录要明确是否交付。综合回归按 [AGENTS.md](AGENTS.md) 执行。
2. 审核并提交待发布内容后执行以下命令。工具测试会创建和清理本目录 `build` 下的临时仓库。预览只输出提交、数量和目标路径。

```powershell
python -B -X utf8 tools/test_publish_dist.py
python -B -X utf8 tools/publish_dist.py --dry-run
```

3. 核对预览结果与批准的版本和提交一致后，才可执行本地发布。保持同一提交，发布成功后立即校验。

```powershell
python -B -X utf8 tools/publish_dist.py --publish
python -B -X utf8 tools/publish_dist.py --verify
```

发布工具默认仅预览。它从 Git HEAD 读取发布文件，若发布范围有未提交内容则停止。发布时先写入同级 dist 下的临时目录，核对目录、文件集合和 SHA-256 后改名。遇到同名目录停止，保留现有文件。校验以当前 HEAD 为准，复核历史版本时需对应原提交。

套件发布与接入项目的 `doctor_release.py release` 用途不同。此工具不会提交、推送、打标签、安装或切换全局默认目录。

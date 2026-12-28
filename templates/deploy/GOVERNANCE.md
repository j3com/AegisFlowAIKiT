# 工程治理与放行手册

先按本文核对风险、审批和证据。进入实施阶段后改用[部署实施手册](README_DEPLOY.md)，注意命令执行目录的变化。

本文命令在生成后的项目根目录执行。治理强度、风险等级和发布环境分别控制项目文档、必要检查和制品用途。先阅读项目受控的检查和构建命令，确保有权运行。套件不自动安装依赖、不自动部署、不替人审批。

## 1. 初始化与分级

| 维度 | 选择方式 | 实际效果 |
|---|---|---|
| 项目治理 | 初始化 --governance light、standard、strict | light 在核心文档上增加需求和测试，standard 再加架构、风险、安全、性能、发版、部署和验收模板，strict 增加运维与事故复盘并要求性能、审查和安全检查 |
| 界面场景 | --ui-profile auto、admin、consumer、industrial-control、robot-remote、dashboard、chat | 在项目规则中增加相应的布局、状态、可读性和交互验收重点，与 --theme 配色独立 |
| 变更风险 | --risk L0 至 L4、minimum_risk | 根据路径、配置和显式参数取最高值。机器人、嵌入式默认至少 L3 |
| 环境 | --stage development、staging、production | 构建和检查默认 production。部署从站点配置读取 stage，省略时按 production。prod、production 不允许降级 |

```text
python deploy/quality_gate.py --stage development
python deploy/quality_gate.py --stage staging --run
python deploy/quality_gate.py --stage production --version 1.2.3 --base v1.2.2
```

不加 --run 只输出计划。显式 --base 必须是 HEAD 的严格祖先。默认从 HEAD 第一父提交及其祖先可达的版本标签中取最高版本号（支持 1.2.3 和 v1.2.3）。无标签时检查全部登记文件、所有可达提交中已删除的路径（含迁移前路径）、相对 HEAD 的工作区变化及历史 Compose 修改。两种范围都包含未忽略的新文件。没有可识别的变化时默认 L2。未建立发布基准前，已删除的高风险路径可能继续要求专项。核对完整历史和真实发布起点，切勿为降低等级随意新建标签。浅克隆、无提交或基准无法确认时停止正式流程。路径无法推断全部业务风险，可用 --risk 上调。

生成工作流用 scripts/ci_check.py --github-event --export-risk 将已校验的事件写入本次作业的 GITHUB_ENV。后续 --require-event 强制要求范围。Actions 中的门禁会重新解析原始事件并核对全部四个字段。分支更新补充前后端点差异（含非快进），PR 补充共同祖先至来源提交的差异，合并检出再加目标至合并结果的差异。初推补充当前全树。标签保留发布检查，删除引用有独立作业。事件只扩大范围。升级时同步更新工作流与脚本，禁止用空范围替代缺失历史。

门禁报告和审批中的 scope 记录来源、基准、事件及去重排序路径的 SHA-256。跨机器时先从可信渠道核实 staging 原始报告、摘要、提交和完整历史。若报告的 scope.event 非空，仅在本次受控进程内将该对象序列化为单行 JSON 传给 AI_KIT_RISK_EVENT。保留 mode、base、head、checkout 四个字段，确保 Git 对象存在。无事件的本地流程保持该变量未设置。不可跨项目持久保存。doctor --json 和 staging --ready 可对照 scope。若事件、检出、基准或路径集合不同，重新集成并审批。旧格式审批须先归档，不得手填范围补签。

| 等级 | 常见范围 | 检查名 |
|---|---|---|
| L0 | 说明文档 | 开发时人工核对文档，集成和生产仍需 test |
| L1 | 样式、资源与局部界面 | visual，实际 UI 业务代码可按 L2 以上处理 |
| L2 | 普通逻辑 | test |
| L3 | 接口、迁移、协议和部署代码 | test、integration、compatibility、recovery |
| L4 | 高风险设备行为、生产配置 | L3 加 authorization、simulation |

同一变更同时包含 L1 资源和更高风险代码时保留 visual 检查。正式构建总是要求 test、review、security。严格项目或启用了 performance_required 时增加 performance。实际生产操作还须确认目标、授权和回退条件。注意 --risk 是源码变更风险下限，不代表站点操作授权。

## 2. 配置项目验证

v5.2 项目先运行 `python scripts/verify.py --list` 查看模块与命令。参考 scripts/verification.example.json 选择专项检查，按需创建 scripts/verification.json。按 deploy/config/checks.example.json 核对项目所需的真实命令。`python deploy/quality_gate.py --stage staging --ready` 只检查配置并列出缺项。CONFIGURED 不代表测试或审批通过。

TSX、JSX、Vue、典型页面文件、部分界面目录、Android 布局资源和 Kotlin 的 @Composable 变动也会要求 visual，保留逻辑测试。可用 visual_paths 增加路径模式。配置 scripts/firmware.json 后自动执行独立目标构建和固件预算检查，firmware-budget 为保留名。

将 deploy/config/governance.json 一并提交。它声明技术栈、验证入口摘要与治理下限。实际值低于下限时即使文件保留，执行也会阻断。移植自定义 verify 逻辑请使用 scripts/verification.json 或独立检查脚本，保留 v5.2 生成的主入口。

默认 test 使用完整模块检查。quality.json 可指定 required_tests 数组，取本次通过的 ids，例如 .:test_sample.Case.test_case。不同框架 ID 可能不同，以实际输出为准。自定义 test 和 extra 的 test 类型须能证明有真实通过用例。自定义 test 必须在标准输出独立一行输出 AI_KIT_TEST_RESULT= 后紧跟 JSON 对象，含 passed 正整数、failed 零及可选 ids 字符串数组。数量须来自本次执行的报告，失败时仍须返回非零。缺少统计、全部跳过、必测项未通过均会阻断。直接运行 pytest 或 unittest 的专项检查会核实本次统计并拒绝跳过。其余专项按命令退出码和人工证据审核。

Python 项目先用 `python scripts/ci_check.py --python-plan` 查看依赖选择，再用 `python scripts/ci_check.py --check-python` 核对环境和测试索引。根 uv.lock 优先于 requirements.txt。scripts/verification.json 支持 `"python": {"groups":["dev"],"extras":["gui"]}`，须符合项目实际依赖组。主入口对未说明的跳过返回非零。如确有平台例外，在 python.allow_skipped 对象中按模块限定的用例 ID 填写非空原因。例外项仍不能满足 required_tests。

CI 在安装后用本次解释器核对包依赖。uv 锁项目使用 uv pip check，普通 pip 安装使用 python -I -m pip check。预检及普通集成运行不会自动安装软件。请对实际环境另行执行 --check-python 并复核 dependency_check。未受管的系统解释器可能跳过包检查。

### 可选的 Python 原生运行检查

将配置合并到项目的 `scripts/verification.json`。下例使用 Python 自带的 SQLite 在内存中执行一次查询，适合先验证工具链。接入实际项目时换成该项目需要的动态库、编解码器或离线模型，保留能证明结果正确的断言。

```json
{
  "python": {
    "native_tests": {
      ".:probe_sqlite.Database.test_query": 15
    }
  }
}
```

在对应模块的 `native_checks/probe_sqlite.py` 中创建用例。

```python
import sqlite3
import unittest
from contextlib import closing


class Database(unittest.TestCase):
    def test_query(self):
        with closing(sqlite3.connect(":memory:")) as db:
            self.assertEqual(db.execute("SELECT 6 * 7").fetchone(), (42,))
```

- 每个键使用 `模块:probe_文件名.测试类.test_方法`。根模块写 `.`，子模块可写 `apps/api`。文件名省略 .py。路径固定在模块的 native_checks 下，不接受命令、任意文件路径或链接。每项超时为 1 至 300 的整数秒。用例使用 unittest.TestCase，异步用例使用 unittest.IsolatedAsyncioTestCase。把配置与用例一起提交。
- `--list` 和集成 `--ready` 仅检查配置及文件。V0 不运行。V1 可用 `python -B scripts/verify.py --level V1 --module . --case probe_sqlite.Database.test_query`。普通用例和原生用例共存时，请按上述完整用例名精确选择，避免其他测试框架因无匹配而失败。V2 通过 `python -B scripts/verify.py --require-tests` 汇总全部选定用例。每项启动独立 Python 进程，工作目录为模块根目录。隔离模式忽略用户站点与 PYTHONPATH，依赖须在所选解释器内可用。
- 用例须由项目审核，独立进程不具备系统沙箱功能。限离线、无硬件副作用的测试，避免派生后台进程，超时仅终止直接子进程。子进程原始输出不转发，按失败 ID 在隔离副本中单独诊断。未执行、跳过、超时、异常退出或通过 ID 不符均失败。native_tests 不接受 allow_skipped 例外。
- 集成和生产门禁复核配置里的全部 ID，原 required_tests 继续生效。请保留默认主测试入口，显式配置时用 `["{python}", "-B", "scripts/verify.py", "--require-tests"]`。其他自定义测试可加到 extra。没有配置 native_tests 的项目不改变主入口选择。


复制 deploy/config/quality.example.json 为 deploy/config/quality.json 并纳入版本控制。项目自定义文件优先于示例，升级不会重写。修改示例不会改变已经存在的自定义配置。以下命令仅示意，请先实现对应的项目测试。

```json
{
  "mode": "standard",
  "minimum_risk": "L2",
  "performance_required": false,
  "commands": {
    "test": ["{python}", "-B", "scripts/verify.py", "--require-tests"],
    "integration": ["{python}", "-m", "unittest", "tests.test_integration"],
    "compatibility": ["{python}", "-m", "unittest", "tests.test_compatibility"],
    "recovery": ["{python}", "-m", "unittest", "tests.test_recovery"]
  }
}
```

commands 的每项均执行。不要将密钥放到参数中。没有显式 test 时自动识别项目测试命令。Python 无 pytest 时可执行 unittest。自定义命令必须在无用例、关键用例跳过、断言失败或阈值超标时返回非零。退出码只能证明命令报告的结果，不能证明覆盖范围和测试质量。CI 的 staging 需要所有适用项有可运行命令，例如 L3 项目先配置集成、兼容和恢复测试，严格模式还需配置审查、安全和性能检查。无法自动验证的项目须在受控流程中形成可检查的结果，切勿把缺项替换为恒成功命令。

开发阶段允许缺项并标记 INCOMPLETE，已执行的检查失败会阻断。集成阶段须有 Git 提交、干净工作区和必要自动化检查。生产阶段重新执行测试和已配置的检查，同时要求版本审批。证据与日志在 .ai-output/gates，可能含内部信息，仅分享审核过的摘要。GitHub Actions 上传检查摘要，有效期 14 天。未启用分支保护时本地脚本无法强制所有提交经过 CI。

每次门禁启动时会在同一输出目录独占一个 VERIFY 编号。遇到同一时刻、时钟回拨、已有报告或孤立日志，编号从该目录已用的最大时间戳向后递增。编号反映分配顺序，不能用作精确耗时。进程中断或发布失败可能留下 .pending 占位文件，后续运行会跳过已占编号。占位文件不能用于审批。不要在门禁运行期间清理输出目录。若目标文件在执行期间出现，门禁会报错并保留已有内容。非 Windows 环境的门禁输出目录需要支持同目录硬链接。

不同项目、检出目录或运行器仍可能生成相同编号。汇总证据时按来源分别保存，保留实际检出提交、VERIFY 编号及报告原始字节的 SHA-256。不要按文件名直接合并。

## 3. 追溯与正式构建

1. 将需求、验收条件、设计取舍、任务和测试用例分别记录到 docs/requirements、decisions、tasks、testing，更新 TASK_INDEX.md。明确本次版本范围，并核对关联编号。
2. 确认 build.json 的 product、构建命令、签名、文件清单与受控版本一致。将构建目录加入忽略规则，避免污染提交。必要时先用 doctor_release.py release 管理版本记录。本地 --tag 在版本提交完成后、打标前对新提交执行集成检查，失败则尝试回退本次变更。版本变更会产生新提交，正式证据必须对应最终提交。
3. 按 deploy/config/trace.example.json 建立受控的 deploy/config/trace.json，提交后再集成。示例不会自动启用。format 为 1，product 和 version 必须与本次门禁一致，trace 填写下方示例中的完整范围。每个条件列出 REQ、TASK、TEST、验收标准及可选 ADR。同一需求有多条条件时，每条都填全表唯一的 AC。由审核人逐项核对需求原文，工具只能检查已登记范围。版本变动时先完成版本提交，再同步登记并对最终提交重新集成，勿对仍携带旧版本登记的提交直接使用 --tag。
4. 清单 tests 的键须与 trace 中的 TEST 集合完全相同。自动项如 `"TEST-028":{"ids":[".:test_sample.Case.test_case"]}`，以本次完整运行输出为准。所有映射 ID 均追加为必测，计数或跳过不能替代。人工项改为 `"TEST-028":{"manual":true}`，在审批表 manual 对应条目据实填写 reviewer、result 和项目内 evidence 文件。未审保留 NOT_RUN。人工项不能免除项目自动化测试。定稿锁定证据摘要，构建复核。门禁仅保存映射摘要与数量，按同一提交的登记定位实测 ID。
5. 无登记可执行普通 staging，但不能作为生产审批依据。此前无追溯证明的审批和报告保留原件，重新登记、集成与审批。历史制品验证和回滚仍按原契约执行。在干净的源码提交上执行下列命令，准备人工审核记录。

每步应单独核对退出码和状态。失败即停止。集成记录来自同一最终提交的受控检查，跨机器时把审核过的 VERIFY 对应 JSON 原样放在 .ai-output/gates/，按可信渠道核对文件 SHA256。不要改编码、换行或将控制台 JSON 另存作证据。

```powershell
python deploy/quality_gate.py --stage staging --ready
python deploy/quality_gate.py --stage staging --version 1.2.3 --run
python deploy/quality_gate.py --version 1.2.3 --prepare
# 审核人核对集成报告和原始证据，填写待审表，再输入受控渠道确认的编号与摘要
$StageId = Read-Host "集成记录 id"
$StageHash = Read-Host "集成记录 staging_sha256"
python deploy/quality_gate.py --version 1.2.3 --finalize --staging-id $StageId --staging-sha256 $StageHash
# 放行方独立核对定稿结果
$Approval = Read-Host "审批定稿 approval_sha256"
python deploy/quality_gate.py --version 1.2.3 --run --approval-sha256 $Approval
python deploy/release_build.py --version 1.2.3 --dry-run
python deploy/release_build.py --version 1.2.3 --approval-sha256 $Approval
```

定稿会向审批表写入证据摘要和集成记录引用，不得替未执行的检查补签。生产门禁复核提交、基准、风险、产品、版本、配置、检查集合、通过数量和每份证据。构建归档前再核对一次。若同提交存在更新的失败集成记录，应先重新集成并归档旧审批，再重新审核。跨机器的完整检查历史、可信来源、时间同步和独立审批仍依赖受保护的 CI 与组织流程。若使用 CLI --version，集成时也要传入同一版本。旧审批不能直接沿用。

审核表位于 .ai-output/approvals/提交哈希.json。保留生成的产品、版本、提交、风险、比较基准和配置摘要。若显式指定 --risk、--base、--config，所有相关调用须一致。配置或范围变化后将旧记录归档，重新生成并审核。审核人填写 reviewer，trace 是非空数组。每个适用的非测试审核项须提供 result 和项目内真实非空 evidence 文件。未执行保留 NOT_RUN。下列仅示意字段格式，不得直接作为验收结论。

```json
{
  "trace": [
    {"criterion":"AC-001","requirement":"REQ-001","decision":"ADR-003","task":"TASK-015","test":"TEST-028","acceptance":"断线后状态显示离线，重连后只显示新回读"}
  ],
  "checks": {
    "review":{"result":"NOT_RUN","evidence":".ai-output/reviews/review.md"},
    "security":{"result":"NOT_RUN","evidence":".ai-output/reviews/security.md"}
  },
  "metrics":[{"name":"latency-p95","environment":"lab A, 1000 samples","unit":"ms","direction":"max","baseline":150,"actual":112,"limit":120}]
}
```

生产性能验收要求非空可比较指标，max 为上限，min 为下限。保留同条件的样本、仪器与方法。审核记录的风险分析、独立性、证据真实性由受控审查流程保证，工具校验格式、摘要及阈值。普通 JSON 不是数字签名。不要在 trace 中填写个人敏感信息，编号和验收条件会进入制品及客户清单。

正式构建将 VERIFY 编号、Git 提交、审批及检查摘要、需求追溯和文件摘要写入 manifest.json。构建拒绝目录中未刷新的旧文件。复制保留历史时间戳的合法资源也可能被拦截，请使用独立清洁输出及明确的发布暂存步骤，避免修改历史文件的时间冒充构建。--collect 仅允许 --stage development，禁止将开发包直接改为生产包。正式 Android 需要配置 application_id、certificate_sha256。AAB 还须配置 bundletool。

## 4. 部署与交付

站点配置示例见 README_DEPLOY.md。开发包仅允许明确配置 development 的非生产站点。推荐正式制品先在 staging 部署验收，再将同一清单交付现场。生产站点使用受控配置中的 manifest_sha256 或 --manifest-sha256，必须由独立可信渠道得到。生产回滚仅允许 rollback_sha256 数组内的历史清单。文件安装之外至少应有一项进程、端口或 HTTP 检查，ADB、SSH 按各自适配器检查。端口通不等于业务可用。生产回滚需要同样的质量门禁与已核实的备份。

| --type | 最低制品阶段 | 必需附件类别 |
|---|---|---|
| internal | development | 无，仅内部使用 |
| demo | staging | manuals |
| customer（默认） | production | manuals、evidence、changes |
| offline | production | dependencies、examples、manuals、evidence、changes |
| upgrade | production | manuals、examples、evidence、changes |

后三种交付还要传 --report，关联该清单对应的集成或生产安装/复检 JSON。报告必须有文件以外的成功检查。只传经过脱敏的客户附件，不要将原始审批、日志和完整现场配置加入包中。清单完整不保证附件的内容满足合同，仍需人工审核和离线复验。

```text
python deploy/delivery.py --type offline --release .ai-output/releases/patrol-1.2.3 --report .ai-output/reports/实际时间戳.json --dry-run
python deploy/acceptance.py --release .ai-output/releases/patrol-1.2.3 --report .ai-output/reports/生产报告.json --record 现场签收记录.json
```

真实签收后才执行 acceptance.py。date 按 YYYY-MM-DD 填写有效日期。PASS 须提供可复核的正向证据引用，避免填写历史失败说明。明显矛盾的状态词如 NOT_RUN、FAIL 或未执行会被拒绝。工具无法鉴别自由文本的真实性。记录中提供 deployment_id、manifest_sha256、accepted_by、date、results。同一需求有多条条件时，每行指定全表唯一的 criterion（AC- 开头），results 以各条件编号为键。单条件需求未填 criterion 时沿用 REQ 编号，值形如 `{"status":"NOT_RUN","evidence":"尚未进行现场测试"}`。FAIL 或 NOT_RUN 会保存 INCOMPLETE 并返回失败，全部通过才保存 ACCEPTED。输出位于 .ai-output/acceptance，其中包含从需求到验收的完整关联，妥善保护签收记录。验收工具不校验签名身份，不会自动触发实际设备动作。

### 严格站点日期核验

仅在项目明确要求并取得独立授权依据后启用。签收单仍写现场实际签收日。授权核验人先核实站点、部署、签收原件和时钟来源，制作独立 UTF-8 JSON 时间回执。下例是结构示意，三个摘要须换成真实的小写 SHA-256。另从授权渠道取得时间回执本身的小写 SHA-256，仅通过 --site-clock-sha256 传入。保留回执原件和授权记录，不在代码库保存客户资料。

```json
{
  "purpose": "signoff-time-v1",
  "site": "LAB",
  "source": "clock-1",
  "authorized_by": "QA-1",
  "verified_utc": "2026-12-28T16:30:00Z",
  "utc_offset": "+08:00",
  "deployment_id": "DEPLOY-LAB",
  "manifest_sha256": "发布清单原件摘要",
  "report_sha256": "生产部署或复检报告原件摘要",
  "record_sha256": "签收单原件摘要"
}
```

- 字段必须与上例完全一致。站点、来源、核验人及部署用项目标识，限 1 至 81 个 ASCII 字母、数字、点、下划线和短横线，以字母或数字开头，不能以点结尾或用系统保留名。部署与清单须对应报告。三份输入各自拒绝重复键。
- 核验人给出 UTC 整秒时刻（00:00:00 至 23:59:59，次日零点写次日 00:00:00）及该时刻站点的实际偏移，含当时的夏令时。偏移按 ±HH:MM，范围 -12:00 至 +14:00，零用 +00:00，拒绝未知值 -00:00。脚本不查时区数据库。上例当地为 12 月 29 日 00:30，允许签收日为 29 日或更早。若核验地为 -08:00，当地仍为 28 日，29 日会被拒绝。离线补录须核实历史原件及补录核验时的偏移。
- 从独立、受控的审批渠道取得预期站点与回执原件摘要。禁止直接取待验文件的自算摘要充当授权。摘要只能证明字节与预期相符，不能证明时间准确、身份、授权或现场结果。核验人须排除伪造时间、过期或已撤销的依据，不得把报告生成时间、执行机日期或签收单内的自报时间当作替代。
- 以下示例由操作者提供受控变量。先预览，确认通过并获得实际写入授权后才去掉 `--dry-run`。三个新增选项必须各提供一次。缺项、错误绑定或未来日期返回失败且不写签收文件。

```powershell
python -B deploy/acceptance.py --release "$Release" --report "$Report" --record "$Record" --require-site-clock "$Site" --site-clock "$ClockFile" --site-clock-sha256 "$ApprovedDigest" --dry-run
```

预览只产生 PLAN，未通过项仍需核查。正式输出须核对退出码、顶层 ACCEPTED、站点、原件摘要及顶层 `site_clock` 内的 site、site_date、verified_utc、utc_offset、sha256。不要采信 record 里的同名扩展字段。未全通过时仍保存 INCOMPLETE 并失败。旧命令省略全部新选项时没有站点核验，受控流程须锁定完整命令并拒绝缺少该依据的输出。

## 5. 运维与退役

维护服务指标、告警阈值、值班责任人、保留期限、备份与还原演练。事故先保留现场、区分临时止损和根因修复，再将复盘结论关联到下一项需求与回归。下线前核对兼容期限、客户通知、数据迁移与验收、凭据撤销和归档。监控平台、依赖扫描、SBOM、代码托管保护规则及企业身份审批由项目实际工具链提供。

### 证据保管与事故复核

GitHub 的 14 天仅为集成报告取回窗口。项目自行确定长期保管人、授权读者、脱敏办法和留存期限。到期前由保管人按仓库、运行编号和提交核实来源，保留原始 VERIFY 报告字节、生产清单及独立渠道确认的摘要。原始日志、审批、现场配置和私人索引留在受控存储中。每次恢复演练记录隔离环境、实际恢复时间、数据损失及结论。复盘负责人核实纠正任务和回归证据再决定是否关闭。

在生成项目根目录执行 `python -B deploy/evidence_review.py --manifest <生产清单> --staging <原始集成报告> --record <私有索引>`。索引为 JSON 对象，字段如下。

| 字段 | 内容 |
| --- | --- |
| commit、manifest_sha256 | 清单中的完整提交和清单原始文件 SHA-256。工具同时比较生产门禁关联的集成编号与原件摘要。 |
| owner、task、regression_ids | 责任人、TASK- 开头的纠正任务和非空的回归 ID 字符串数组。每项必须出现在该版集成和生产门禁的实测映射中，按逐项摘要比对。后续修复请用修复版本的清单与报告复核，旧报告缺少映射摘要时转人工核实。 |
| evidence_ref、recovery_ref | 组织内可解析的证据和演练引用，如 vault:team/incident-17 和 vault:team/drill-23。限英文字母或数字开头，可含点、下划线、冒号、斜线、短横线。切勿填写密钥或带令牌的链接。 |
| retain_until、recovery_date、recovery_result | 按本机日期核对 YYYY-MM-DD，留存含截止日。演练日期不能在未来，结果须为 PASS。 |

INDEX_MATCH 只表示所提供的索引与两个文件相符。程序不联网、不读取引用目标、不复验产物内容或重跑回归。缺字段、过期、演练未通过或摘要漂移时返回非零并提示待复核。保留失败记录，先向保管人取回原件或补做演练。旧项目可由保管人从现有台账导出索引，无需迁移平台。

## 验收阻塞与登记预检

签收项还可用 BLOCKED、SKIPPED、NOT_APPLICABLE。填写具体原因和证据，以上状态均保留在 outstanding 清单中，实际签收返回 INCOMPLETE。确需改变范围时重新审核需求。不得直接改写为 PASS。旧版正向证据引用仍兼容，签收原件与身份须独立核对。

staging --ready 在存在 trace.json 时检查已提交内容、产品、版本及登记格式，缺席时普通集成仍可预检。正式审批始终要求登记。版本与目标不同时 --tag 及预览会停止，先完成不打标的版本更新，人工同步登记并提交后再集成。

## 变更影响与风险路径

在 deploy/config/quality.json 中按实际项目合并以下可选字段，保留原有 mode、minimum_risk 和 commands。示例 TEST-028 必须已在本版本 trace.json 登记。

```json
{
  "risk_paths": {
    "L4": ["**/DriveController*.kt", "src/control/*"],
    "L3": ["**/AccountRepository*.java"]
  },
  "impact_paths": {
    "TEST-028": ["src/control/*", "**/DriveController*.kt"]
  }
}
```

- risk_paths 接受 L1 至 L4 的非空路径模式数组，取所有命中项、内置规则、治理下限和显式风险的最高值。L1 或界面文件要求 visual，即使同时命中 L4。L4 增加授权和仿真检查，执行动作仍需明确授权。自动识别新增 MotorControl、RobotCommand、AuthService、Dao 等常见命名，仍需检查实际调用方。
- 使用仓库相对路径和正斜杠，匹配忽略大小写。沿用 Python fnmatch 语义，星号可跨目录，开头 **/ 同时允许零层目录。检查范围包括改名旧路径和事件补充路径。风险设置的变化会改变策略摘要，重新集成和审批。
- 执行 `python -B deploy/quality_gate.py --stage staging --impact`。可选 --base 指向历史祖先，比较口径与正式门禁一致。报告 paths 逐路径列出自动风险、配置命中与 TEST。trace 给出关联编号，tests 保留用例 ID 或人工项。unmapped 需人工核实，缺少映射不代表无需回归。影响报告会拒绝引用未登记的 TEST。登记缺席且没有映射时只显示路径和风险。
- 报告仅供规划，不执行自动测试，不写入验收或审批，不改变门禁要求。报告可能含内部路径及测试 ID，留在受控环境。取回历史证据时按原提交校验，不把旧审批用于新提交。

## 原始回执复核

AI_KIT_TEST_RESULT 的 JSON 和签收 --record 在解码时逐层拒绝同名字段，包括同值和转义后同名的字段。保留原件，请出具人修正并重新生成。配置文件读取策略不变。

逐项核对 PASS 与实际证据。明确否定、零通过数和错误结论（例如 NOT OK、验收不通过、PASS=0、ERROR）会阻断签收。0 次失败和无阻塞可以使用。未完成的项目按真实状态记录。关键词检查不能代替人工核实原件、实际完成日期与现场结果。

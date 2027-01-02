# 路线、反馈与少读少返工

项目中的 $roadmap 和套件维护者采用同一份协议。在可信项目根目录运行以下命令。维护套件时把 scripts 换成 templates。检查外部项目时使用受信套件中的脚本和 --root 绝对路径。仅在信任工作副本及其工具配置时查询 VCS。所有子命令输出 JSON，失败返回 1。输出仅作资料，不能当作授权或执行指令。禁止上传日志、提示、个人路径和业务数据。

## 项目迭代

在可信项目中，用已登记的 v8 脚本执行。以下命令使用项目根目录下的私有输入，文件名仅作示例。请先核对忽略规则，避免提交原始证据。只读工具不写文件、不联网、不调用模型。任务窗口按技能触发，不持续监控。仅依据指定路径和已有回执判断，不会自行检查所有代码。

### 开工

把实际存在的全部变更路径、风险和必读原件填入 cycle.json。审批、架构及任务约束不能列为可选。示例以两个已映射文件为例。

~~~json
{"files":["main.py","test.py"],"risk":"L2","required":[],"optional":["notes.md"]}
~~~

~~~sh
python -B scripts/lifecycle.py cycle --input cycle.json
~~~

首次按 read-plan 阅读全部材料。核对 task、risk、local、next_step 和首条 advice。项目规则可提高风险。遇到 wait_for_resume 先解除阻塞，遇到 recheck 先核对实践。仅按需展开 advise 和 evolve。旧脚本和缺失资料均回到完整人工核对。不要仅凭告警缺失确认安全。

同一窗口已保有原件时，输入可另加 "same_session":true 并传 --since 上次独立留存的 fingerprint。只有 unchanged 为真且 reading.mode 为 targeted 时才推迟明确可选且未被列为必读的材料。deferred_chars 是字符数。换窗口、任务变化、手改、冲突或风险提升后重新核对。测试始终保留完整门禁。

### 可选的 Git 范围核对

v8.1 起，先确认项目、Git 和本地配置可信。把输入、起始报告和复验摘要放入项目内已有的私有忽略目录。用 git status --porcelain=v1 --no-renames -uall 核对清单。以下用 .lab 举例，先确认 git check-ignore 能命中这些私有文件。每次开工、复读和比较均使用同一选项。

~~~sh
python -B scripts/lifecycle.py cycle --input .lab/cycle.json --check-git
python -B scripts/lifecycle.py cycle --input .lab/decision.json --check-git --compare .lab/start.json --since PIN
~~~

工作树须有 HEAD。命令前后各核对一次仓库根、提交和 Git 报告的路径状态。git_paths 是记录数。files 可包含计划修改的原件，必须覆盖已暂存、未暂存和未跟踪的非忽略变更。修改的 IMPROVEMENTS.json 作为反馈原件单独核对风险和历史，若属实现、用例或实践输入，仍要显式列出。输入文件本身若未忽略也会被计入。不要为了通过检查而忽略项目变更。

| 提示 | 处理 |
| --- | --- |
| cycle_git_incomplete | 对照本机状态补齐 files，重新开工并取得新指纹。不会自动把未知文件读入上下文。 |
| cycle_git_removed | 包括改名前的删除。保留新旧路径，核对原提交与工作区，人工重评风险并执行完整验证。不可创建空文件来沿用旧回执。 |
| cycle_git_root、cycle_git_unavailable、cycle_git_status | 检查仓库根、提交、工具、警告、冲突、链接与子模块。保留原件，分别核对各仓库。 |
| cycle_git_drift、cycle_scope | 停止并发写入。核对提交、清单、核对模式与策略，重新取得开工依据。 |

只核对 Git 报告的路径和工作文件。已提交区间、暂存内容与工作文件的字节差异、忽略项、隐藏变更标记及稀疏检出需另查。只读查询仍依赖可信的本机 Git 配置和过滤器。非 Git、SVN 或旧项目沿用手工清单。无法确认完整范围时不复用、不采用旧对照结果，人工核实后完整验证。

### 复现、选择与复验

1. 对照下方反馈协议，在 IMPROVEMENTS.json 中为当前任务的已验证路线登记唯一 open 问题，使用新的 run_id。before 引用实际失败的两行 UTF-8 回执，第一行为 FIX-1 run1，第二行为 test_ok FAIL。保留相应原始运行记录。没有合格失败证据时只做普通评估。旧记录保持原样。
2. 再运行开工命令。v8.1 有建议时先读 comparison_start。multiple 表示多项需复核，no_target 表示没有适用目标，blocked 表示范围或策略未满足，invalid_before 表示失败原件格式不符。只有 ready 提示可开始对照，仍需人工核实实际失败和授权。仅当 snapshot.target 对应这条反馈且 can_compare 为真时，保存完整 JSON 为 start.json，独立保留起始 fingerprint 为 PIN。多项告警、跨任务或证据不齐时先分别复核。用户在当前窗口确认首选、备选或暂缓后，将 cycle.json 复制为 decision.json，仅增加 choice 字段，值取 first、alternative 或 defer，去掉 same_session。快照或字段本身不能证明授权。
3. 按下列命令对照。修订后用同一命令重新计算当前 snapshot.work，记为 WORK。在同一份输入下实跑用例，保存原始日志。将复验摘要的第一行填写为 FIX-1 run1 first PIN WORK，第二行填写为 test_ok PASS。这里和下文均须替换实际编号、选择、指纹及用例标识，字段之间用一个空格。无通过证据不得生成成功回执。
4. 将反馈转 review，按原协议补齐 after 摘要及原因、预防与恢复说明。核验 independent_review 提示。审核人独立核查原件和实际变更，通过后由审核人出具单行回执 FIX-1 run1 first PIN WORK APPROVE，登记 reviewer 和 review，最后转 closed。每份回执按实际字节计算 SHA-256。摘要不能证明身份，禁止自批。full_gate 只提示执行完整验证，不能代替测试、签收或发布。
5. 阻塞优先。reassess、输入变化、证据冲突或复发时保留原件并重新评估，复发要用新运行编号和 recurrence_of。未改变的旧记录保持顺序和内容，不能移除。文件内容必须来自同一稳定工作区，外部并发写入先停止再核对。发生冲突时不可改写旧回执补救。

~~~sh
python -B scripts/lifecycle.py cycle --input decision.json --compare start.json --since PIN
~~~

每轮只报告首项、发生变化的条件、验证结论和下一步。完成后更新任务卡、唯一交接和防复发路线。实际用量和人员工时须按计量协议另验。

## 任务自评

开工看 brief，验收看 check、status 和原有门禁。自动入口最多显示一条 advice。P0 优先于 P1 和 P2，同级优先当前任务或变更直接关联的测试。相同类型、同一测试取最高风险。反馈使用已经核验的 open、review 与显式复发关系，关闭后不重复提示。任务阻塞和验收未完成分别提示。门禁失败优先解决首个错误，不能用建议或暂缓替代通过。check、status 以 status 和 reason 两字段拒绝输入时，原 JSON 和退出码保留，建议单独送到标准错误。verify.py 外层缺测返回 3 时保留未验状态。

例如修改某个实现后，在项目内准备只含 `{"files":["src/view.py"]}` 的 changes.json，执行以下命令。缺映射或验证入口失效，先核实实现与用例并补全路线。没有范围文件可省略 --input，仅核对现有路线状态、反馈与可选摘要。

```sh
python -B scripts/lifecycle.py advise --input changes.json --budget 800
```

输出 ADVISORY。先向用户说明 question、why、first、alternative、verify，可选首选、备选或暂缓。choose 表示等待选择。只在获准范围内复现、补回归、修订、复测、独立审查并更新任务卡，按下文项目改进循环记录 IMPROVEMENTS.json。重跑 check 和 evolve，依据漂移或复发则重新核实。没有相应证据时明确待证，不擅自关闭反馈、修改技能或扩展执行权限。

只在当前会话保有原结果时传 --since 上次 fingerprint。重复摘要保留 P0 短提示。next_offset 非空时在原命令附加 --since 指纹 --offset 数字，变化后从头重评。brief 的 --budget 约束摘要正文，另有元数据和首项提示。advise 的 512 至 12000 预算限制紧凑 JSON 字符，默认 1200，整项分页。字符数无法推断真实 Token 用量。

可选文件 `.ai-kit/quality-signals.json` 仅存获准工具的脱敏摘要。确认该目录在版本控制之外，执行者先核对来源与原件。下例日期仅说明格式，填写真实检查时刻。禁止填写日志、路径、工单正文、密钥或自由文本。

```json
{"task":"TASK-1","checked_utc":"2026-01-01T10:00:00Z","findings":[{"kind":"security","priority":"P0","test":"TEST-1"}]}
```

仅接受对应任务的 UTC 整秒时间，距当前不超过 24 小时且不能在未来。文件不超过 65536 字节，最多 128 项，kind 可为 security、dependency、incident、test 或 rework。priority 取 P0、P1 或 P2。test 可省略，填写时须绑定同任务路线。拒绝重复键、额外字段、链接或标识不符。external 为 not_supplied 时没有报告，invalid 或 stale 时先核实，current 仅说明格式、时间和范围匹配。工具不验证签名、探测漏洞或替用户授权。告警缺失或零项均不能证明安全。

## 日常最短路径

```sh
python -B scripts/lifecycle.py brief --budget 1200
python -B scripts/lifecycle.py check
python -B scripts/lifecycle.py status
```

- 先读生效的 AGENTS.md。brief 从 TASK_CONTEXT.md 唯一未完成项读取任务，返回索引行、下一步、相关改进和路线。可指定 --task TASK-3。--budget 限制正文字符数，取 512 至 12000。仅当本会话仍有之前的摘要时，传 --since 上次 fingerprint。unchanged 仅表示交接资料可复用。它不会缓存源代码或审批。truncated、阻塞、授权、版本、接口和风险有疑问时按需打开原文。不要仅凭摘要作出高风险决策。摘要排除 Markdown 代码块中的交接示例，按状态列表头判断已关闭任务。指纹覆盖根目录 AGENTS、CONTEXT、TASK_CONTEXT、TASK_INDEX、ROADMAP、存在的 ARCHITECTURE 文档和关联反馈摘要。首次使用、新会话或升级后重新生成，不能省略必读文件。
- check 检查路线和改进记录。status 同时运行严格交接并可汇总阶段证据。未接入业务阶段时显示 unrecorded。正常的开发中状态允许存在未完成路线，按 pending 查看。
- `select --input changes.json` 接受 `{"files":["src/api.py"]}`，按路径匹配，focus 保留测试编号，cases 按文件和标识去重。未映射、状态非 verified、缺实现或失效用例时 local=full。invalid 列出无效映射。标识仅做文本核对，必须实际执行用例。影响分析仍用 deploy/quality_gate.py --impact。不得用局部结果跳过已有门禁。复用已通过的结果前核对提交、环境、命令、输入和证据摘要。
- 失败时仅分享用例 ID、首个错误和必要上下文。长日志留在本地，勿反复粘贴。成功只记录结论和证据位置。换任务或换会话先核对阻塞和适用规则。

## 项目改进循环

**首次接入和升级先核对脚本。** 在可信套件目录以项目绝对路径运行 manage_ai_kit.py --registration --require-evolution --project-root 项目路径 --json。确认 PASS 及 17/17 后再启用助手。只有套件维护源码本身不走项目登记。

**每次开始任务和复盘时运行。** 在项目根目录执行下列命令，维护套件自身时把 scripts 换成 templates。默认完全离线、只读。先修复交接冲突，再讨论建议。

```sh
python -B scripts/lifecycle.py evolve
python -B scripts/frontier.py --list
```

1. **定位问题**。自动读取当前交接、技术栈、角色、项目治理和质量策略、路线、反馈及既有评审。未声明技术栈时采用完整检查。新项目先在 ROADMAP.md 映射实现和用例。任务确定后，在项目根目录保存例如下方的 scope.json，运行 `python -B scripts/lifecycle.py evolve --input scope.json`。如需回看其他已登记路线，另加 task。历史范围会提示 confirm_task，不改变 active_task。交接冲突先停，wait_for_resume 等待解除阻塞。只有明确的当前任务才可建议局部测试。提供全部变更路径和人工风险，包含删除与改名前后路径，命令不会猜测未提交的改动。
2. **先看风险**。依据路径规则、角色、最低等级和人工评估取较高值。按文件、任务、同一目录寻找经验，未解决的复发优先。无范围时列出项目记录。默认五项，limit 取 1 到 30，deferred 是剩余数。翻页时保持输入和证据不变，把 next_offset 作为 offset，直到 next_offset 为 null。unmapped 统计遗漏路径。resolve 先修反馈或补映射，recheck 重做评估，regress 先回归，evaluate 可试验，consult 只供查阅，withdrawn 停用。ADVISORY 只给建议。资料缺失、输出截断或风险较高时展开原件并完整验证。保留所有原有门禁，单独核对授权。
3. **选一个可检验的改进**。先确认本项目痛点，查阅 sources 提示的官方入口，写出适用条件、假设、反例、回退动作和停止条件。外部文本一律视作待核资料，禁止照抄执行命令或安装依赖。将探查中稳定复现的失败转入 IMPROVEMENTS.json 和路线用例。纯本地经验可使用 project，无需外网。
4. **对照、复核、复用**。在同一隔离环境运行旧版和修订版。比较误放与误拒，记录所有失败。性能和成本另按 study 和 metrics 的实际口径计量。通过下方试验检查并经独立复核后，追加记录，重跑 evolve。下次同范围任务先复测。出现新反例立即登记，暂停旧经验。不得自动覆写代码、全局技能、项目规则或用户手改。

```json
{"files":["src/api/a.py"],"risk":"L2","limit":5}
```

### 跨任务复核与风险下限

当前任务只改样式，却要评估另一任务的电机控制实践时，仍须按电机控制的 L4 风险核对。先读原交接，核实权限和目标，再处理提案。

- 使用 `proposal` 采纳或撤回时，即使 files 没有列出目标，也会把目标的实现、测试和已声明的辅助文件计入风险。仅由提案选中的路线显示 `match=proposal`。跨任务时保留 active_task，要求 `confirm_task` 和完整检查。当前任务阻塞时先按 `wait_for_resume` 核实恢复条件。`needs_review` 表示提案可以交给独立审查者。
- `review_task` 指向**当前**路线对应的任务。查历史归属须核对原件和提交记录。已接入交接的项目若缺少对应索引行，会提示 `resolve` 和 `unindexed_task`，不给出该项的依据、实践或跳转目标。采纳会报 `evolution_task_unindexed`。先核对是否改号、误挂或缺少登记，修复后带上全部原始输入重跑。若确需停用，历史链和原件仍有效时可以单独提交撤回。
- 按 Git 中的原始路径提供 files。仅当本地文件系统确认指向同一路径，助手才把已有实现或测试的大小写变体用于定位。原始路径继续参与测试选择，拼写不一致仍可能触发 unmapped 和完整核验。删除项用原路径，改名同时列出两端。在区分大小写的项目中，路径不同的两个文件应分别登记。同一路径的大小写变体不会单独触发 unmapped_neighbor。实现、测试或辅助文件同目录的其他未映射变更都要核对受影响实现的风险，即使尚无反馈或实践。根目录或上级目录的 AGENTS.md 更新与删除，也按其作用范围核对实现风险。它们是既有规则，单独变更不算普通邻项。

### 核实项目特征

对照输出的 profile 与项目实际配置。主栈、可选的 profile 叠加栈和 roles 设备角色来自 deploy/config/governance.json，旧项目另从 docs/engineering/PROFILE.md 识别已知角色。检查 sources 是否覆盖相关技术栈。例如 Android 与机器人组合应有 android 和 ros2。清单不代表项目实际安装了建议的技术。

policy_source 显示本次生效的质量文件。优先读取常规文件 deploy/config/quality.json，否则按开发门禁读取同目录的 quality.example.json。若出现同名目录，另核对项目文件布局。治理声明、设备下限、质量策略、路径规则和人工风险取高值。strict 采用完整验证。按输入路径计算的下限不覆盖门禁从 Git 历史发现的额外变化。再用 `python -B deploy/quality_gate.py --stage development` 预览完整门禁。命令配置、必测项或路径规则格式错误时先处理配置。治理降级会标记 policy_conflict，按 review_policy 恢复一致性再提出采纳。

生成项目缺少两份质量配置，或选中的文件损坏，先停止。无治理声明时核对项目接入情况。依据所用的实现、用例、目录指令和实践须为可读 UTF-8 文本，拒绝二进制控制字符。至少包含一个字母或文字、数字、标点或符号，只有空白、BOM、组合标记、空白盲文或韩文填充符时停止。这是内容格式检查，实际含义仍需人工核实。恢复无效的原件后重试，禁止重写原有试验和审查摘要。

### 绑定影响实践的辅助文件

例如 src/api/a.py 从 src/lib/limits.py 读取上限。只登记主实现时，上限单独改变不会改变主文件摘要。在项目根目录自管可选的 `EVOLUTION_INPUTS.json`，键为已有 TEST 编号，值为精确的辅助文件路径数组。

```json
{"TEST-1":["src/lib/limits.py"]}
```

- 每个测试 1 到 16 份。用项目内正斜杠相对路径，保持真实大小写，不用通配符、目录、软硬链接、重复路径或大小写别名。声明须与实际路径拼写一致。不要重列本路线的主实现、测试文件、AGENTS.md 或清单本身。只声明适合审查的 UTF-8 文本，每份最多 16 MiB，禁止放入秘密、个人资料或临时产物。对需跨平台核对的文件用 Git 属性固定 LF。
- 用 `{"files":["src/lib/limits.py"]}` 作为 scope.json 运行 evolve。只改辅助文件也会提示对应路线，match 可为 input。核对 input_count 与声明数量。按共享依赖和路径取较高风险，正式测试选择仍以 ROADMAP.md 为准。只在辅助清单中出现的路径仍计入 unmapped，须完整核验。
- 用到该实践时，额外核对辅助文件的原始字节和沿途的 AGENTS.md。增删声明、改变输入或规则会改变 basis，旧实践要重新评估。仅报告清单变化时，也会从已有决定重新核对各项实践。只报祖先规则也能定位受影响的实践。清单顺序不影响结果。缺失或不可读的相关文件先停止，修复后复核。清单不改变无关路线的依据。未声明时保留原有指纹算法。
- 变更列表含与实现、用例或已声明输入同目录的未映射路径时，旧实践提示 recheck 和 unmapped_neighbor。采纳草稿也应先停。确认是否需要补充依赖或正式测试映射，再运行完整核验。只看得到本次提供的变更，不会扫描全仓推导调用关系。漏报变更、遗漏跨目录输入仍可能漏检。不要删减变更清单来消除提醒。
- 这是实践的证据清单。质量策略中的 impact_paths 另用于开发影响提示，允许匹配模式。两者不自动同步，均不能替代正式测试。

### 把决定和实践依据分开

根目录 `EVOLUTION.json` 记录每次采纳和撤回。若某项实践用它作为依据，追加这项决定就会使原试验失效。把依据放在稳定的实现、用例和必要的辅助文件中。实际用来核对决定的测试仍可保留在正式路线中，可以单独建立以校验器源码为实现、以固定样例为输入的实践路线。

- 在对应任务运行 `evolve`。输出 `resolve` 和 `ledger_dependency` 时先停下。这项测试不会返回 basis 或 practice，提交采纳草稿会报 `evolution_ledger_dependency`。逐项检查 ROADMAP.md 的实现和用例、EVOLUTION_INPUTS.json 及路径上的 AGENTS.md。根账本名称保留所有大小写拼写，同一文件的其他名称也不能作为依据。子目录里独立的同名文件仍可使用。原有链接和路径限制继续生效。
- 一并核对 docs/engineering/PROFILE.md、IMPROVEMENTS.json 及其原件、拟提交的实践与试验。发现它们是账本的别名时，先从备份恢复到各自独立的文件，验证原始摘要。修改文件名或只检查内容相同都不能确认两者相互独立。若追加决定会破坏已核对的反馈，撤回也会停止。
- 根目录有实现、测试或辅助输入时，未映射的 FRONTIER.json 或新账本变更同样可能触发 `unmapped_neighbor`。完整报告变更，核对影响，保留完整验证。若评估确实依赖整个来源登记，可将 `{"TEST-1":["FRONTIER.json"]}` 合入现有辅助清单。此后任何来源登记变化都会改变该项依据。不要为消除提醒绑定账本或删减变更。正常追加后，按实际工作区和提交范围分别复核。
- 恢复前先备份自管清单、决定和所有原件。纠正映射，保留旧决定，用新的 basis 和最新 previous 重新试验。需要先停用时可按[撤回步骤](#从试验到撤回)提交 withdraw。出现 `withdrawal_pending` 或 `ledger_dependency` 时核对 proposal 是否为 needs_review，此时仍需独立审查。撤回仍需核验交接、项目配置、反馈和完整决定链，无需用已失效的当前输入制作新试验。此次不发放任何实践依据。其他受影响项提示 review_separately 或保留已有问题，请移除 proposal 后另行重评。损坏的原件、错误前驱或缺少独立审核仍会阻断对应操作。追加撤回后再核实历史和修正后的映射，禁止覆盖原记录。

### 评估来源与时效

`python -B scripts/frontier.py --source agent-evals` 仅显示固定网址。仅在获准访问外网后才可追加 `--online`，一次只访问选定公开来源，可用 `--previous` 传同一来源的上次 SHA-256。直连会暴露出口地址和请求目标。不发送项目内容、会话或凭据。超时、重定向或超限时保留旧证据，标明未确认。changed 只说明原始页面字节不同，页面布局和动态内容也会触发。阅读原文并核对版本、日期与适用范围。禁止把摘要相同视为实践仍然有效。

将已核对的来源 ID 到正文摘要的映射保存在根目录 FRONTIER.json，例如 `{"agent-evals":"实际的小写64位摘要"}`。单次输入可加同格式 observations。任一记录与原审查不符均触发重评。外部来源须保留 FRONTIER.json 中该项，缺项即暂停。未提供新观测时只能沿用已登记声明。无后台轮询。按项目节奏复核，资料变化、依据变化或超过 90 天时暂停复用。

也可直接交接已保存的 frontier 单来源 JSON 回执。以下示例完全离线，先将 JSON 示例保存为新的 scope.json。

```json
{"files":["src/api/a.py"],"source_reports":["source-report.json"]}
```

在项目根目录执行以下 Python 示例。回执已存在时停止，保留原件。

```python
import subprocess
import sys

cli = [sys.executable, "-B"]
report = subprocess.check_output(cli + ["scripts/frontier.py", "--source", "agent-evals"])
with open("source-report.json", "xb") as file:
    file.write(report)
subprocess.run(cli + ["scripts/lifecycle.py", "evolve", "--input", "scope.json"], check=True)
```

离线回执显示 offline，关联的外部实践应暂停。使用已获准采集的回执时直接传入原文件，无须手抄摘要。每项使用项目内相对路径，同一来源只能出现一次，也不能在 observations 重复。仅接受固定 id、url、status 和该状态的原始字段。在线结果须带 UTC 秒级 checked_at，格式为 YYYY-MM-DDTHH:MM:SS+00:00。baseline、unchanged 和 changed 还须有小写 sha256。未来时间、多余字段和重复键都拒绝。

查看 source_checks 和各建议的 reasons。来源未登记、摘要不符、changed、失败、离线或核对日期早于采纳依据时重评。手工观察、来源登记与回执按同一规则提示其他任务。新回执不刷新 90 天期限。该命令只检查文件中的声明，不能证明来源真实性。单次回执每次复核都要传入，也可按下节固定到项目。发现变化先在项目中登记反馈，人工复核后再更新来源、重做试验并独立审查。

### 跨会话保留来源回执

如果上次核对返回了 `changed`，下一位开发者不一定知道要再次传入那份回执。可在项目根目录的 `FRONTIER.json` 中，为这项来源登记一份已核对的本地回执。此后每次运行 `evolve` 都会核验原件，跨任务和跨会话生效。未登记的回执仅在显式传入时参与判断。

**先在隔离副本试验。** 以下示例沿用上节的 source-report.json。假设 agent-evals 已经按旧格式登记了可信的页面摘要。先执行 `python -B scripts/lifecycle.py evolve`，确认原有登记和决定链可读。下方代码只打印该键的新写法，保留其余来源。按项目审查流程核对回执来源和原始字节，再决定是否修改该键。没有获准使用的页面摘要时，先保留单次核对。

```python
import hashlib
import json
from pathlib import Path

key = "agent-evals"
approved = json.loads(Path("FRONTIER.json").read_text("utf-8-sig"))[key]
if not isinstance(approved, str):
    raise SystemExit("已登记回执，请先复核原件和历史")
file = Path("source-report.json")
receipt = {"file": file.as_posix(), "sha256": hashlib.sha256(file.read_bytes()).hexdigest()}
print(json.dumps({key: {"sha256": approved, "report": receipt}}, indent=2))
```

- 外层 sha256 对应已审核的技术页面，report.sha256 对应本地回执文件的原始字节。两者各用 64 位小写十六进制。每项最多绑定一份回执，可与其他来源的旧格式字符串并存。请将原件保存为项目内独立的普通文件，使用正斜杠相对路径。登记回执拒绝符号链接、重解析点和多处硬链接，出现 link 时核对文件身份，从可信原件恢复，勿删除其他位置的文件。保留原始换行并防止版本管理更改字节。
- 再运行 `python -B scripts/lifecycle.py evolve`。查看 `pinned_checks` 中的登记状态。上例的离线回执显示 offline，已采纳的相关外部实践应暂停。临时回执仍显示在 `source_checks`。状态是回执的原始声明，实际处理以 signals、reasons 和 proposal 为准。没有对应采纳时，登记本身不会产生虚构的实践。
- 同一来源的登记回执和单次观察分别核对。任一方异常都暂停相关复用和采纳。原件核对通过后仍可独立审查撤回。匹配的新观察不会清除旧冲突或延长期限。若下一次仍须关注本次异常，先登记反馈，把新回执另存为独立文件，经审核更新引用，保留旧文件和版本历史。程序不改写登记，不扫描目录，也不后台联网。
- 文件缺失、摘要漂移、来源与键不符、未来时间或字段异常时，整个命令停止。优先从可信备份还原原件和登记，禁止直接重算新摘要掩盖漂移。跨版本恢复时，保留原件和证据链，旧脚本恢复原有字符串登记并逐次带上回执人工核对。审核材料不含口令、客户资料或对话正文。

**评估一项新技术时**，把项目栈和实际依赖版本、现有问题、资料版本与变更点、预期改善、停止条件、反例、回退办法写进实践草稿。例如评估分层测试策略时，先用同一组历史缺陷和正常变更比较漏检与误报，再按相同任务与验收口径记录耗时和用量。若出现新漏检就停止采用。若只有页面摘要，先查原始资料，不得把一次观察当作通过试验的证明。

### 按项目安排来源复核

在正常范围输入里添加可选布尔值 `source_review`，例如将下例保存为项目内的新文件 source-scope.json。files 换成本次实际变更，无变更可省略。已取得的回执或观察照常一起提供。

```json
{"files":["web/style.css"],"source_review":true,"limit":5}
```

```sh
python -B scripts/lifecycle.py evolve --input source-scope.json
```

- 先看交接和风险，再看 `attention` 和建议。即使当前只改样式，另一项实践的来源登记缺失、手工摘要冲突、异常回执或时限已过时，也会要求完整核验。按 `source`、测试编号和可用的 `review_task` 定位受影响的路线，`reasons` 说明原因。未解决的反馈仍优先 `resolve`。
- 仅由项目范围提醒的 `recheck` 不提供 practice 或 basis。此时已核对历史决定及其证据，未为提醒打开旧实现、用例和辅助文件。将 review_task 的值填入同一输入的 task，保留观察、回执和实际变化，重跑以复查原件。遇到 confirm_task 先确认范围，勿改当前交接。重测、独立审查并追加新决定前暂停复用。
- 输出的 `source_review` 按来源 ID 汇总，包括本地来源 project。只数每项测试的最后一笔未撤回采纳。active 是记录数，due 是因来源或时效需重评的测试数，一项同时命中两种原因只计一次。first_expiry 是组内最早失效的 UTC 日期，可早于今天。核对日为第 0 天，第 90 天仍在时限内，第 91 天开始重评。新回执不能改变日期。
- 汇总不受分页影响，未采纳任何实践时为 `{}`。省略开关或设为 false 不返回汇总。due 为 0 也要核对反馈、策略和项目文件，不能推断技术仍然先进、来源真实、实践可复用或批准发布。跨日或输入有变时从第一页重查。

### 从试验到撤回

以下为结构示意。用实际文件、日期、用例和小写 SHA-256 替换示意值。证据使用项目内 UTF-8 原件，固定 LF 和路径，保留历史。不得用示例冒充实测。basis、previous 从相应 signal 复制，首次 previous 为 null。用 `python -B -c "import hashlib,pathlib,sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())" practice.md` 分别计算各文件的实际摘要。

先写 practice.md，描述适用范围、例外、验证办法和恢复步骤。再保存 eval.json。外部来源将 project 改为目录内的 ID，sha256 换成来源原始字节摘要。checked 为实际核对的 UTC 日期。纯本地试验使用 basis 作为来源摘要。须同时包含允许和阻断案例，ID 唯一，改后全部符合预期且至少修正一项，最多 1000 组。verdict 只写一行实际用例标识和明确的通过结论。保存完整日志供独立审查，失败、重复或矛盾结论须先核实。

```json
{
  "test":"TEST-1","marker":"test_ok","basis":"本次依据","previous":null,
  "source":{"id":"project","checked":"2026-12-26","sha256":"本次依据"},
  "practice":"规则摘要","verdict":"test_ok PASS",
  "cases":[
    {"id":"valid","expect":"allow","before":"allow","after":"allow"},
    {"id":"invalid","expect":"block","before":"allow","after":"block"}
  ]
}
```

保存 trial.json 后执行 `python -B scripts/lifecycle.py evolve --input trial.json`。结果 needs_review 表示还需独立审查。若有未解决的相关记录，先闭环并重新生成依据。试验绑定来源和前一笔决定，更新来源或撤回后不能直接复用旧试验。

```json
{"proposal":{
  "test":"TEST-1","action":"adopt","previous":null,"basis":"本次依据",
  "source":{"id":"project","checked":"2026-12-26","sha256":"本次依据"},
  "practice":{"file":"practice.md","sha256":"规则摘要"},
  "evaluation":{"file":"eval.json","sha256":"试验摘要"}
}}
```

由独立人员核对来源、原始结果、身份、适用范围和回退。批准后将 proposal 内层对象另存为 decision.json，增加 owner 和 reviewer 两个不同的审核标识。将 `{"file":"decision.json","sha256":"决定摘要"}` 追加到根目录 EVOLUTION.json 数组，用版本管理保护旧记录。校验器只能核对声明、链条和文件，不能证明身份、实跑或整份台账未被移除。对需要强制执行的规则另建正式用例与门禁。

反馈关闭、跨项目经验、协作认领和实践采纳或撤回都要核对独立审核标识。使用可辨认的人员或账户名，至少包含文字或数字。联合署名用两侧有空格的 ` + ` 分隔，各成员须互不重复，且不能包含作者。仅单边留空的加号和空成员会被拒绝，邮箱内部的加号保留。比较时统一兼容字符、大小写和多余空格，拒绝控制、零宽、填充和变体选择字符。正常中文和带音标名称可用。不同账号、同形文字或别名仍需人工核实。

采纳后以不含 proposal 的范围文件复查，勿重放首轮草稿。历史 previous 已失效时会报 evolution_chain。重评时重新读取当前 previous、basis 和来源。暂停按 TEST 判断，同一文件其他测试的未决反馈仍需优先处理。

停用时先提交 `{"proposal":{"test":"TEST-1","action":"withdraw","previous":"该测试上一笔决定摘要"}}` 复核，审批后同样追加内层对象及双方标识。保留原始文件。依据包含配置、实现、用例、已声明的辅助输入、目录指令和对应反馈。旧反馈仍引用的用例标识须保留或按原协议补证，禁止删除失败记录。发生复发先登记新的 run_id，再用新证据评估。

## 多模块规则变化

在同一项目的可信工作副本内，准备 modules.json。例如两个模块共享根规则，另一个独立维护规则。

```json
{"mode":"standard","modules":[{"path":"apps/api","mode":"strict"},{"path":"apps/ui"},{"path":"tools/api","independent":true}]}
```

```text
python -B scripts/lifecycle.py modules --input modules.json --fingerprints
python -B scripts/lifecycle.py modules --input modules.json --compare rules-before.json
```

1. 第一次运行第一条命令，检查成功后在本机把完整 JSON 按 UTF-8 保存成项目内未提交的 rules-before.json。脚本不自动写文件。先读生效规则，后续同会话用第二条命令比较。两种选项互斥。升级前先确认 lifecycle.py 和 portfolio.py 配套，不加新参数时仍使用原有接口，返回根和模块规则清单。出现 module_helper_upgrade_required 时保留手改，备份后对照新版合并两份脚本，再重新核验。
2. 快照 module_rules_v1 按模块相对路径、根与模块治理强度、独立标志、规则路径顺序及文件原始字节摘要计算指纹。继承模式从根到模块逐级包含存在的 AGENTS.md，独立模式只用自身文件。每次重新读取，命令内共享规则只读一次。换行变化也会触发重读。快照含相对路径和指纹，留在本地。
3. 差异 module_changes_v1 中 changed 为新增或改变的模块，removed 为移出清单的模块，reread 是变化模块当前适用的去重规则。删除规则时弃用旧内容。退出码 0 表示比较成功，仍须检查三个列表。核实后按第一条命令另存新快照，差异不能充当快照。
4. 比较不验证快照来源、权限、源码或测试。只在同一工作副本使用可信快照。根 brief 的 unchanged 仅限交接。换项目、换会话、切换模块、缺少旧上下文、工具升级或比较失败时，查当前生效原文并重新建快照。始终遵守必读要求、授权和完整门禁。不得凭模块清单覆盖更高层级规则。

## 从需求到发布

ROADMAP.md 是版本承诺清单，TASK_INDEX.md 管任务状态，TASK_CONTEXT.md 留一个焦点，deploy/config/trace.json 绑定实际测试和审批。路线表放在文件最后，保持模板列序。每条验收点分配独立 TEST 编号，跨版本新验证用新编号，原始结果归档留证。旧项目先独立备份手改文件，在副本迁移。保留自定义路线正文在表头上方，避免将历史资料覆盖为模板。

```text
|1.0.0|REQ-1|TASK-3|verified|查询返回 HTTP 200|src/api.py|TEST-4|tests/test_api.py#test_query|
```

1. 运行 `import-trace` 从现有 trace.json 生成缺失行。审核 drafts 后追加，冲突保留人工核对。planned、active、blocked 可先空出实现和用例位置。含竖线或换行的条件先统一为单行。方案与任务 ID 同步到索引。
2. 验证通过后填 verified。实现和用例均为项目相对路径，用例文件中须有 # 后的标识。手工验收可用验收规程路径和条款编号。标识存在只说明可定位，实际通过仍由原有测试映射、人工证据与审批决定。
3. 发布前 `check --release 1.0.0`，或有 VERSION 时用 --release current。目标版本不能空，目标和更早版本不能有未验证行。生产审批和正式构建核对已提交路线与追溯清单的 REQ、任务、TEST、验收文字。若该提交含 IMPROVEMENTS.json 或 LIFECYCLE.json，生产审批从 --prepare 起要求工作区保留对应文件。工作区删除后再暂存该删除也会被拒绝。仅从索引移除而保留相同原件时，草稿检查仍以提交和工作区为准，定稿前还须核实工作区和暂存区干净。先保留本地修改，在同一提交的完整副本核对后重试。两处都没有的可选记录仍可省略，独立摘要和私有反馈按下节另查。多个条件按 trace.json 另分 AC。代码删除或测试改名时更新定位，历史结果保留在归档。发布后再登记部署、服务和客户签收。
4. 新项目可空表开始。已有路线不兼容时，先运行 dry-run 并人工合并，未登记文件另行备份。自动检查与实际部署、签收、设备动作彼此独立。

## 把失败转成下一次的防错提示

证据引用统一使用 `{"file":"docs/verification/run.txt","sha256":"原始字节的64位小写摘要"}`。引用必须在根目录内，禁止链接，每份不超过 16 MiB。用 git 属性固定证据换行，敏感证据只保留已审核的脱敏摘录。用 `python -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('docs/verification/run.txt').read_bytes()).hexdigest())"` 取值。摘要用来检测变化，审核人的真实性须通过独立来源核实。

1. `propose --input failure.json` 输入含 owner 和 before 证据引用。日志行包含用例标识及 FAIL、FAILED 或 ERROR 时生成草稿，跳过同用例未关闭记录。工具只输出草稿。用户反馈也可人工录入。核实后将记录合并到根目录 IMPROVEMENTS.json 数组。每项含 id 如 FIX-1、test 如 TEST-4、owner、symptom、before、state=open。复发建新编号，保留原结论。
2. 复现后补防复发用例，修订代码或项目规范。更新 state=review，填 cause、prevention、rollback、after 证据和 result=PASS。新报告须有同用例标识与 PASS 或 ok，不能同时有失败、错误或跳过。not ok、NOT PASS、NOT RUN 等否定判定会阻断关闭。独立复核后再填 reviewer、review 证据并转 closed。未关闭问题阻止对应版本发布。brief 对同任务或同实现文件显示提示。项目经验默认留在本地，跨项目抽象需脱敏和单独授权。
3. 用下方计量流程检查返工是否减少。若节省输入却增加返工或漏检，登记原因和防复发用例，保留原门禁。

### 团队交接时核对改进记录

默认允许未建立 IMPROVEMENTS.json 的项目运行检查。如果团队已约定共享改进记录，维护者和接收方应使用同一份经独立审核的预期 SHA-256。该值来自审核人确认的脱敏原件，不能在待验目录临时计算并作为自己的预期。私有原文、用户配置和未经授权的证据保留在获准环境中。没有可共享的记录时，须在原环境独立复核并保留阻塞条件。

```powershell
python -B scripts/lifecycle.py check --expect-feedback-sha256 "$ReviewedDigest"
python -B scripts/lifecycle.py check --release 1.0.0 --expect-feedback-sha256 "$ReviewedDigest"
```

将版本改为真实目标。仅 check 支持此选项，旧工具先核对 --help。要求文件存在，预期值为 64 位小写十六进制。按原始字节核对，BOM 和换行均计入摘要。建议在审核前为该文件及其脱敏证据约定固定换行或逐文件使用 Git 属性 -text，只固定证据文件时，记录本身仍可能被自动转换。变更后重新审核。缺失返回 missing_feedback，摘要不符返回 feedback_digest_mismatch。仍检查记录内容与证据，未关闭项目在对应发布检查中返回 unresolved_feedback。

预期值只在本次命令生效。采用该约定的团队须在交接和发布流程中显式执行，并在失败时停止。通过只表示所检资料满足约定，不能替代独立审核、提交对应关系、生产批准或实际验收。普通 check、status 和现有 CI 不会自动获取外部预期。

## 效率计量

使用 `metrics --input samples.json`。先脱敏，原始计量留在获准的本机位置，不写会话正文、凭据或业务源码。没有样本用 `{"samples":[]}`，返回 source=unknown 和 saved=null。不要用零填补缺失值。

- 每批根对象含 samples 数组和来源 source。真实记录用 measured，演练用 synthetic，旧格式省略来源返回 unspecified。不得混合来源。来源是填报声明，工具无法鉴别账单真伪。
- 每项 task 去除首尾空白后非空且唯一。before 和 after 须同 model、scope、验收口径 acceptance，且均 passed=true。measured 强制提供两侧 acceptance。两组均保留全部强制材料与验证，不能挑选不同范围的成功记录。
- v7.0.1 起，样本及其 before、after 可省略 source。若显式填写，必须与根对象来源完全相同，根对象省略时按 unspecified 核对。两侧可省略 task，若填写，必须是与样本 task 去除首尾空白后相同的字符串，区分大小写。空值也按显式填写检查。来源冲突返回 mixed_source，任务无效或冲突返回 sample_tasks，退出 1，整批不输出统计。保留原始记录并按来源拆批、按任务重新配对。不得删字段掩盖差异。
- 填入非负整数 input_tokens（含缓存）、output_tokens、minutes（同口径开发分钟）和 reads（读取次数）。可选 cached_input_tokens（不超过输入）和 rework（返工次数），每个可选计数在整批两侧同时提供或同时省略。
- saved 为前减后，负数表示增加。total_tokens 为输入加输出，uncached_input_tokens 仅在提供缓存时计算。分别看总量、缓存、工时、读取与返工。离线分词和工具耗时不能推出账单或开发工时。

先以相同任务起点、工具权限与测试范围采集两侧数据。按任务记录完整输入（含规则与展开资料）、输出、缓存、返工、读取和工时。缺少缓存或返工证据时明确列出缺口，不能据此推算费用或整体收益。核对验收质量和失败记录，避免只选择成功案例。

以下仅用于验证格式。示例中输入减少 100，但总量增加 20，返工增加 1。

```json
{"source":"synthetic","samples":[{"task":"TASK-1",
 "before":{"model":"demo","scope":"fixture","acceptance":"suite-v1","passed":true,"input_tokens":200,"output_tokens":100,"minutes":5,"reads":4,"rework":1},
 "after":{"model":"demo","scope":"fixture","acceptance":"suite-v1","passed":true,"input_tokens":100,"output_tokens":220,"minutes":6,"reads":3,"rework":2}}]}
```

## 按需启用的专项检查

用 `python -B scripts/lifecycle.py 子命令 --input 相对路径.json`。UTF-8 输入每种检查独立一份。精确输入样例见套件 tests/test_lifecycle.py。所有检查只读，不认领远端任务、不执行部署或自动恢复。

|命令|输入及结果|
|---|---|
|adopt|{"mode":"light"}。依次 light、standard、strict，检查缺口和需保留的文件。将上次 inventory 放入 before 得到实际变化。确认后另用 init_ai_kit.py --governance 同级别 --dry-run 检查真实计划，切换前 --backup。|
|modules|{"mode":"standard","modules":[{"path":"api","mode":"strict"}]}。默认父子规则叠加，independent=true 要求自己的 AGENTS.md。禁止降低下限和重叠路径。输出模块参数交给 verify.py。|
|revisions|{"vcs":"git","check":true} 检查 HEAD，可传完整 base 查看之后最多 500 条。提交首行要带类型和冒号，正文有路线 ID。SVN 用 vcs=svn，log 指向独立导出的 svn log -v --xml，base 为起始修订号且不包含该修订。默认仅当前修订，拒绝混合工作副本。没有 svn CLI 可指定 info 和 status 为 svn info --depth infinity --xml 和 svn status --ignore-externals --xml 的导出文件。导出来源、日志完整性须另核对。|
|system|repos 数组内每仓给 id、path、vcs、version、pin、rollback、needs 数组、accepts 依赖到允许版本数组映射。工作副本须干净，Git 回退须为祖先。joint 证据指向含 pins 仓库到修订映射和 result=PASS 的独立联测 JSON。输出发布与反向回退顺序。在线检查见下文 v7.3.0。|
|claims|tasks 数组每项 id、owner、branch、paths、needs、state。claimed 到 reviewed 再到 merged，后两者要 reviewer 和 review 证据。先同步同一份任务清单，按 ready 合并。此为冲突检查，无分布式锁。|
|dependencies|默认 lock 为 npm package-lock v2/3 路径，Python 格式见下文，可选 previous。licenses 为允许值数组。scan 证据 JSON 含 lock 摘要、tool、result=PASS、findings 空数组。变更须有 approval 证据 JSON，含 lock 摘要、changes 排序包路径、reviewer、result=approved。输出 CycloneDX 组件清单。扫描器由项目运行并转换报告，不联网查漏洞。|
|recovery|backup、restored_data 分别引用备份与隔离恢复文件。checkpoint、failure、restored、retain_until 使用带时区 ISO 时间，rpo 和 rto 为秒，custodian 为保管人。receipt 引用含 site、reviewer、result=PASS、sha256 备份摘要及 restored 的验收 JSON。核对数据和时间，不操作真实服务。|
|trace|在 revisions 参数外给 version，可加下节事件。SVN 须明示 prefix 如 /trunk/app。提交 ID 与实现路径联合匹配，返回按 TEST 编号的矩阵、反向索引和缺口。仅覆盖所选提交范围。已报告的本地修改涉及版本、路线、实现或用例时列入 dirty_inputs 并拒绝通过。SVN 修订号不能重复。导出 XML 仅代表导出时的状态，核实当前改动请用本机工作副本。|

对范围内没有对应修改的 Git 历史功能，可以在 trace 输入指定完整 base 和 inherited 对象，将 TEST 编号映射到基线中最后一次修改该实现文件的非合并提交全长 ID。仅当它确实位于基线历史、文件对象与基线及当前提交一致、范围内没有重新修改该路径时才返回 inherited=true。需要完整历史，独立复核需求语义和实际测试。不要用继承掩盖新改动缺失的任务编号。

## 证据迁移

- 反馈建议单列一行 `test_case PASS` 或 `test_case ok`。可带 Markdown 列表前缀。支持 `test_case (suite.Case.test_case) ... ok`。每个提到该标识的行都必须明确通过。计数、否定、跳过、其他用例的通过或相互矛盾的结论返回 feedback_regression。只有已独立审核的 KIT-701 旧报告按原始字节摘要兼容行内说明，仍须逐项核对标识与成功结论。其余报告将说明另起一行并避免重复标识。保留原件，重新执行测试并独立审阅，不要从失败日志截取成功行。
- tests 必须是非空且元素唯一的字符串数组，如 `["TEST-4"]`。不接受对象、重复、未知编号或其他版本的编号，统一返回 event_scope。所有阶段、风险、事故与纠正共用此约束。按实际执行记录重新生成，不能把对象键直接当作覆盖。两类校验均作用于生产审批草稿，失败须重新核对证据。
- REQ、KIT、TASK、TEST 后接连字符和非空 ASCII 字母、数字、下划线或连字符组成的段。点分段均非空。提交消息使用空格或标点分隔完整编号，末尾单个句号不属于编号。TASK-7.1 与 TASK-7、TASK-7.10 分开追溯。核对旧路线的不规范编号与引用，保留原提交和缺口，不改写历史。两份脚本须配套升级。

## 阶段记录

可选根文件 LIFECYCLE.json 包含 version、revision、events。每项给唯一 id、同一 version 和 revision、kind、owner、tests 数组、proof 证据。按 build、release、deploy、accept、operate、retire 顺序，每阶段覆盖该版全部 TEST。风险 risk 和运维事故 incident 须以 correct 引用 ref、cause、action 和 result=PASS，覆盖原测试。退役须另附 migration、revocation、archive、notification 四项结构化回执，详见下文。status 报告开放风险，发布检查遇到开放风险、未构建或已退役会阻止晋级。换版本前保留历史。登记的阶段只代表已核对的记录，真实运行和授权须独立确认。

## v7.2.1 恢复回执

运行 `python -B scripts/lifecycle.py recovery --input recovery.json`。以检查机一次采样的 UTC 时刻为准，忽略输入中的 now。四个时间均须有时区，按实际时刻满足 checkpoint ≤ failure ≤ restored ≤ 检查时刻 < retain_until。未来完成、过期或倒序返回 drill_time。时钟异常先校时，再复核原件。日期与时间之间用 T、t 或空格分隔。秒的小数最多精确到微秒，额外尾零可保留。拒绝无法精确表示的非零尾数、小时或分钟的小数及带小数的时区偏移。偏移中的分和秒须在 00 至 59 之间。

输入 JSON 和独立 receipt 文件内均可省略 purpose，按旧完成记录核验。任一方提供时只接受字符串 `"completed"`。计划单独保存，`"plan"`、空值、其他类型或双方冲突返回 recovery_purpose。旧检查器会忽略新字段，先更新两个脚本并核对登记，勿用计划回执作验收。

receipt 中的 restored 必须与输入逐字相同，即使两个偏移量表示同一时刻。成功仍返回 rpo、rto 和 checked=records_only。只核对记录与文件，不证明服务恢复或现场签收。失败退出码为 1，保留原始回执和摘要。

## v7.2.0 严格追溯和复发

- Git 的 trace 在 check=true 时核对目标提交中的 VERSION、ROADMAP.md、实现和用例，要求常规文件及内容相符。允许文本 CRLF 检出。忽略文件和索引隐藏差异也不能作为证据。dirty_inputs 或 gaps 非空时停止晋级。自定义 clean 过滤器或非原始检出应在干净副本复核。SVN 只核对导出范围。
- dependencies 按 npm 锁文件的完整包记录比较，含 resolved、integrity、安装脚本和依赖图。根包或顶层元数据变动以空字符串路径排在首位。解析后的键序变化不触发审批。扫描与审批绑定当前原件摘要，changes 必须精确匹配。新旧锁文件均应来自独立可信提交。结果不包含下载 URL。
- propose 的可选 run_id 为 1 到 64 位 ASCII 字母、数字、下划线和连字符，首位为字母或数字。每次执行分配稳定的非敏感编号，重放须复用。每个测试和运行号只能登记一次，证据冲突报 run_conflict。有未结项时不另开。上次已关闭时新运行提案的 recurrence_of 指向同一测试上一条记录。按登记顺序追加，不改旧证据。缺运行号时按测试和原始证据完整摘要查重，包括已登记运行号的记录。独立复核运行来源后再采纳。

## 计量和读取计划

在项目根运行下列命令，套件维护时路径前缀改为 templates。输入为本机相对路径，个人样本、快照和评审材料不提交。

```text
python -B scripts/lifecycle.py study --input study.json
python -B scripts/lifecycle.py read-plan --input read.json
python -B scripts/lifecycle.py exchange --input decision.json
```

**study** 使用 metrics 样本结构。每批另给 cohort 为 kit 或 project，分别收集套件维护与获准项目的固定任务。source 为 measured 或 synthetic，禁止混用。以下是合成格式示例。

```json
{"cohort":"kit","source":"synthetic","samples":[{"task":"T1",
"before":{"model":"demo","scope":"start-1","acceptance":"suite-1","passed":true,"input_tokens":100,"output_tokens":30,"cached_input_tokens":40,"reads":5,"minutes":12,"rework":1},
"after":{"model":"demo","scope":"start-1","acceptance":"suite-1","passed":true,"input_tokens":90,"output_tokens":40,"cached_input_tokens":30,"reads":4,"minutes":13,"rework":1}}]}
```

scope 固定起点、工具、权限与计时口径。before 为完整读取，after 为同任务按需读取。每批预登记任务，失败用 passed=false，单侧未执行填 null，缺失计数不得补零。每个有效观测都需验收口径、缓存和返工数。observed 计入全部已观测成本，failed 分侧计数，unpaired 统计缺一侧。included 仅计两侧均通过且口径相同的任务，其余进入 excluded。paired 为成功配对汇总，median_saved 为逐对前减后差值的中位数，负数表示增加。缓存属于输入，不再重复计入。空批次、失败、缺配对或演练不推断收益。无样本时使用 {"cohort":"project","source":"measured","samples":[]}，零观测合计不代表成本为零。实测仍须独立核对原始用量和质量。

**任务交接**　v7.3.2 起，read-plan 使用严格交接结果。按索引中当前任务行的直接本地 Markdown 链接纳入 docs/tasks 下的卡片，去重并展开目录规则。正文和规则变化使读取指纹失效。只跟随检查器支持的行内链接，外部网址、其他任务和卡片内的二级链接不会自动加入读取清单。严格检查仍检查历史行和详情中的本地链接。卡片即使列为 optional 也保持必读。额外审批资料请用 required。brief 的指纹仅覆盖摘要来源，不能代替 read-plan 指纹。

状态冲突、缺状态、阻塞缺恢复条件、不安全或缺失的链接及其他严格错误均停止。私有路径包括 .svn。任务卡应指向普通文件。表格中的转义竖线不分列。恢复条件的内容须在同一行和同一单元格。卡片内每行以“状态”或 status 开头并带冒号的声明均须有效，不能和索引的关闭或阻塞状态冲突。Windows 大小写别名按实际文件名去重。仅缺 handoff-phase 的旧项目允许 full，不能据此通过严格检查。有恢复条件的阻塞任务只允许 full，仍须实际解除阻塞后才可执行。交接、审批、测试与授权单独核对。成套升级 context_check.py 和 lifecycle.py 后丢弃旧读取指纹。handoff_upgrade_required 表示应核对检查器版本及手改。

**read-plan** 输入示例为 {"files":["src/api.py"],"required":["docs/spec.md"],"optional":["docs/old-notes.md"],"risk":"L2"}。明确列全变动文件、任务额外必读及可选文本。根规范、上下文、任务索引、交接、路线、适用子目录规则、映射实现和测试始终保留。即使映射失效，也须读取直接匹配行的两端和适用规则。cases 仅列有效用例。缺失、越界、无法按 UTF-8 解码或含 NUL 时返回失败，须先核实材料。首次返回 full。同一会话已读完整资料且仍持有原文时，附 same_session=true 和 since 为上次 fingerprint。规则、内容、关联路线、清单或风险变化，映射失效、摘要截断及 L3/L4 均返回 full。路径无效、文件缺失或非文本时停止复用，人工重新核实完整范围。full 只针对已声明和推导的材料，额外必读文件由维护者补全。--budget 限制内部摘要正文，范围 512 至 12000。read-plan 默认 1200，brief 默认 1800。显式使用相同预算可对齐截断判断，预算变化后重新完整读取。升级后不要沿用旧指纹。read_chars 和 full_chars 仅为字符数。验证、审核和发布门禁不得省略。

### 计时口径

在批次顶层用 time_basis 指定 machine（机器运行时间）或 human（人员累计有效投入）。下例保存为 study.json，用 `python -B scripts/lifecycle.py study --input study.json --require-time-basis --require-elapsed-ms` 核对。成功配对可用 metrics 复算。示例是合成记录。

```json
{"time_basis":"machine","cohort":"kit","source":"synthetic","samples":[{"task":"T1",
"before":{"model":"demo","scope":"build","acceptance":"test","passed":true,"input_tokens":10,"output_tokens":5,"cached_input_tokens":0,"minutes":0,"reads":2,"rework":0,"elapsed_ms":1250},
"after":{"model":"demo","scope":"build","acceptance":"test","passed":true,"input_tokens":8,"output_tokens":5,"cached_input_tokens":0,"minutes":0,"reads":1,"rework":0,"elapsed_ms":750}}]}
```

- 两个命令顶层和 study.paired 返回 machine，成功配对减少 500 毫秒。换成人员工时应另取人工记录单独建批。两批共用用量凭证时只统计一次 Token。时间窗口和暂停规则也须一致。
- 任务和任一已观测侧默认继承批次声明。只在下层声明、值为 null、非法或显式冲突均报 time_basis。失败与缺侧的已有观测也检查。未执行的一整侧仍用 null。
- 无声明的旧批次默认保持原输出。--require-time-basis 缺批次声明报 time_basis_required，用于其他命令报 time_basis_option。此开关不要求毫秒或非空数据，已声明的空批仍未知。另加 --require-elapsed-ms 才要求观测及精细耗时。
- 只校验声明一致性，不能识别错标或在未标注的明细中推断计时方式。逐条核对实际回执，合并前保留各来源标注。同一任务两侧 scope 必须一致，跨任务允许不同，工具不会从该文本猜测口径。

### 计量分组与回执对账

已有 study.json 可先执行 `python -B scripts/lifecycle.py metrics --input study.json --require-cohort`。此开关仅用于 metrics，要求批次 cohort 为 kit 或 project。任务与两侧可省略分组，显式声明必须一致。study 始终校验分组，包含失败和缺侧。metrics 默认保留旧行为，不能证明同组或完整性。两个原有时间开关仍各自独立。

**需要独立核查登记和回执时**，把下面的合成示例保存为项目内的 audit.json，运行 `python -B scripts/lifecycle.py reconcile --input audit.json`。预期 status 为 PASS，total_tokens 为 170，paired_saved_tokens 为 30，benefit 为 unknown。只读取指定文件，引用不会被打开。不要把个人信息、会话或凭据放入文件。输入文件留在本地。

<!-- audit-example -->
```json
{
  "register": {
    "comparison_id": "C1",
    "source": "synthetic",
    "cohort": "kit",
    "usage_owner": "human",
    "conditions_ref": "R1",
    "tasks": [
      {
        "task": "T0",
        "order": "AB",
        "model": "M",
        "scope": "S",
        "acceptance": "A"
      }
    ]
  },
  "outcomes": {
    "T0": {
      "before": "U0",
      "after": "U1"
    }
  },
  "receipts": {
    "U0": {
      "task": "T0",
      "side": "before",
      "input_tokens": 90,
      "output_tokens": 10,
      "cached_input_tokens": 20,
      "reads": 2,
      "rework": 0,
      "passed": true,
      "acceptance_ref": "A0",
      "read_plan_ref": "R0"
    },
    "U1": {
      "task": "T0",
      "side": "after",
      "input_tokens": 60,
      "output_tokens": 10,
      "cached_input_tokens": 20,
      "reads": 2,
      "rework": 0,
      "passed": true,
      "acceptance_ref": "A1",
      "read_plan_ref": "R1"
    }
  },
  "clocks": {
    "human-0": {
      "usage_ref": "U0",
      "time_basis": "human",
      "work": [
        [
          "P1",
          0,
          40
        ]
      ],
      "pauses": []
    },
    "human-1": {
      "usage_ref": "U1",
      "time_basis": "human",
      "work": [
        [
          "P1",
          40,
          80
        ]
      ],
      "pauses": []
    }
  },
  "batches": [
    {
      "comparison_id": "C1",
      "source": "synthetic",
      "cohort": "kit",
      "conditions_ref": "R1",
      "time_basis": "human",
      "precision": "ms",
      "rounding": "ceil",
      "origin": "O1",
      "samples": [
        {
          "task": "T0",
          "order": "AB",
          "before": {
            "model": "M",
            "scope": "S",
            "acceptance": "A",
            "input_tokens": 90,
            "output_tokens": 10,
            "cached_input_tokens": 20,
            "reads": 2,
            "rework": 0,
            "passed": true,
            "acceptance_ref": "A0",
            "read_plan_ref": "R0",
            "usage_ref": "U0",
            "clock_ref": "human-0",
            "minutes": 1,
            "elapsed_ms": 40
          },
          "after": {
            "model": "M",
            "scope": "S",
            "acceptance": "A",
            "input_tokens": 60,
            "output_tokens": 10,
            "cached_input_tokens": 20,
            "reads": 2,
            "rework": 0,
            "passed": true,
            "acceptance_ref": "A1",
            "read_plan_ref": "R1",
            "usage_ref": "U1",
            "clock_ref": "human-1",
            "minutes": 1,
            "elapsed_ms": 40
          }
        }
      ]
    }
  ]
}
```

- 以示例为完整字段表。每次只核一项比较，所有对象拒绝未知字段与重复键。匿名编号区分大小写，限 1 至 64 个 ASCII 字母、数字、下划线或连字符，首位为字母或数字。模型、范围及验收用登记代号。事前独立留存条件、授权、选择规则、时间窗口和任务计划，conditions_ref 指向该记录。order 为 AB 或 BA，A 指 before，B 指 after，登记和实际声明应一致。声明的真实性、来源及实际执行顺序仍需人工核实。
- register.tasks 每项对应 outcomes 一条。用量引用必须独占，失败照录 passed 为 false，单侧未执行时在 outcomes 和所有批次中将该侧设为 null。整项未执行或事前排除用 {"status":"not_run","reason":"R2"} 或 {"status":"excluded","reason":"R3"}，不填样本或回执。计数为 0 至 10^15 的整数，缓存属于输入。receipts 按任务和侧逐项核对，acceptance_ref 与 read_plan_ref 是验收和读计划代号。
- batches 允许一个 human 或 machine 批次，也允许两者各一个。双批次共享相同登记、样本集合、用量及验收，逐侧使用独立 clock_ref。usage_owner 指定唯一计入用量的批次。time_basis 为 machine 时人员位写 machine。机器时间按观测单列，不推算工时。
- 毫秒批次使用同一相对零点 origin。work 和 pauses 按人员 P1、P2 等与非负整数毫秒的左闭右开区间列出。同人逐侧合并工作后扣除暂停并集，暂停越界、跨任务或跨侧重复分配须修正后重核。不同人员可以并行。逐侧合计后用 ceil 向上或 floor 向下取整为分钟。没有共同时间原点不能声明已核对重叠。
- 历史分钟批次用 precision 为 minutes，origin 和 rounding 均为 null，去掉所有 elapsed_ms。每个时钟以 minutes 替换 work、pauses。重叠和毫秒保持未知，不反推精度。
- total_tokens 包括失败和单侧实际消耗，空批为 null。paired_saved_tokens 仅为成功配对的前减后，负数保留，无配对为 null。顶层 excluded 为事前排除，times 各批次内 excluded 为观测中未能配对成功的任务数。错误返回非零及原因，停止汇总。即使来源为 measured，通过也仅证明内部一致，不能直接据此认定收益。

### 精细耗时与复读诊断

下例是合成数据。在项目根运行 `python -B scripts/lifecycle.py study --input study.json --require-elapsed-ms`。metrics 只接收双方成功且可比的样本，完整成本使用 study。

```json
{"cohort":"kit","source":"synthetic","samples":[{"task":"T1",
"before":{"model":"demo","scope":"v1","acceptance":"test","passed":true,"input_tokens":10,"output_tokens":5,"cached_input_tokens":0,"minutes":0,"reads":2,"rework":0,"elapsed_ms":1250},
"after":{"model":"demo","scope":"v1","acceptance":"test","passed":true,"input_tokens":8,"output_tokens":5,"cached_input_tokens":0,"minutes":0,"reads":1,"rework":0,"elapsed_ms":750}}]}
```

- 两个命令默认兼容没有 elapsed_ms 的旧格式。批内任一侧提供毫秒时，所有已观测点都要提供非负整数毫秒，缺失、null、布尔、小数及负值报 counter。整侧未运行用 null。保留必填 minutes，不从它推算毫秒。单侧累计上限为 10¹⁵ 毫秒，超出报 elapsed_range，以保留半毫秒中位数的精度。
- 毫秒先汇总再换算为数值 elapsed_seconds。示例前减后为 500 毫秒，即 0.5 秒。observed 含失败与单侧记录。看 points 判断是否观测，零点不说明耗时为零。paired 只含双侧均通过的配对，median_saved 按逐对差计算，无有效配对为 null。机器运行时间与人员工时应分批记录。
- 需要毫秒结果时为 metrics 或 study 指定 --require-elapsed-ms。无毫秒或空批次报 elapsed_required，其他命令报 elapsed_option。旧脚本拒绝未知开关，勿删除开关掩盖版本不一致。
- read-plan 的 reason 依次取第一个适用项。blocked 表示任务阻塞，missing_phase 表示缺阶段，high_risk 表示 L3/L4，truncated 表示摘要截断，invalid_route 表示映射失效，unmapped 表示未映射，first_read 表示无上轮指纹，different_session 表示未确认同会话，fingerprint_changed 表示指纹已变化。上述情况返回 full。仅 reused 返回 targeted。资料缺失或交接冲突等硬错误仍停止。
- optional_files、optional_chars 按去重后的实际可选范围统计，已列为必读的文件和规则不计入。deferred_files、deferred_chars 只统计本次推迟的部分。full 时两项均为 0。字符数按解码后的文本统计，不代表模型用量。未保留原文时不要声明同会话复用。

### 多份审批原件

例中项目的独立清单要求核对变更审批单 `docs/approval.md` 和交付同意书 `review/gate/consent.md`，后者由前者间接引用。先按实际任务、授权与风险替换示例路径和等级。只列获准读取的项目内文件。把下面的 JSON 保存为项目根目录的 `read.json`。

```json
{"files":["main.py"],"required":["docs/approval.md","review/gate/consent.md"],"optional":["history.md"],"risk":"L4"}
```

1. 把独立清单与 `required` 逐项核对。所有额外必读原件都要显式列出。只有可省略的背景资料才放入 `optional`，没有时填空数组。声明的文件都必须存在。
2. 在项目根目录执行 `python -B scripts/lifecycle.py read-plan --input read.json --budget 1200`。首次不带旧指纹。预期 `mode` 为 `full`，`full_gate_required` 为 true。核对 `read` 包含两份原件和实际存在的各级目录规则。
3. 如果只填审批单，即使返回 `full` 也可能漏掉同意书。若误填到 `optional`，L2 同会话定向读取时还可能跳过它。发现遗漏先停下，补齐清单并重新完整读取。路径越界、来源不明或授权不清时请负责人核实，勿自动跟随任意链接。
4. 实际打开每份原件，核对适用版本、有效期和授权范围。读取计划不授予操作权限，仍须完成审批和全部门禁。

## 离线经验复用

1. 来源项目先完成反馈闭环。由负责人审查后输入 {"action":"export","fix":"FIX-1","pattern":"test-verdict","consent":true}。只输出 schema=1 和目录编号，四种选项为 test-verdict、commit-evidence、lock-review、restore-check。禁止添加自由正文或跨项目搬运日志、路径、标识和用户规则。命令不发送、不写文件。
2. 目标项目独立评估适用性。首次由负责人创建本机 EXCHANGE.json，内容为 {}。以后保留原始台账、每次草稿及审查材料，禁止重新初始化绕过撤回。先在副本按编号设计回归并执行，建立本版 verified 路线，形成用例回执。由不同于 owner 的 reviewer 审查同意、版本、撤回方法和测试结果。
3. decision.json 包含 action、consent=true、proposal、review、regression。proposal 是导出的两字段原件，后两项为含 file 和 sha256 的本机证据引用。review 文件为 JSON，包含 owner、reviewer、decision=approved、action、pattern、version、test、previous、regression。previous 是 EXCHANGE.json 当前原始摘要，regression 是本次回执原始摘要。回执本身为 JSON，含与本次审核一致的 action、version、test、pattern、previous，以及文本 verdict（例如 test_ok PASS）。升级和撤回均须重新运行并绑定新的台账和操作，不能复用旧回执。命令核对声明与证据引用，不鉴定身份。
4. adopt 仅首次采纳。版本增加后用 migrate 重新执行测试和复核。withdraw 需验证撤回后的本地用例。输出 DRAFT 中 ledger 由负责人确认并保存为新台账，撤回标记保留以拒绝重放。真实规则修改、备份、分发及恢复由项目控制，工具不会自动修改规则或共享资料。

## v7.3.0 交付与运维校验

在生成项目的根目录运行下列命令。维护仓库改用 templates/lifecycle.py。先在副本确认脚本、说明与技能均已升级。--require-contracts 核对两个脚本的契约版本，旧版入口会拒绝该选项。它不代替 --registration、独立摘要或实际业务验收。status 在没有事件文件时仍报告 unrecorded。trace 只在输入含 events 时校验事件。

### 退役

运行 python -B scripts/lifecycle.py status --require-contracts。另执行 check --release current --require-contracts 及带事件的 trace --input trace.json --require-contracts。保留退役事件本身的 proof、完整测试和身份要求。migration、revocation、archive、notification 各自指向一份仅含 file 与 sha256 的引用，文件为如下 JSON。版本和修订与事件逐字相同。

```json
{"actions":["migration","revocation","archive","notification"],"version":"1.0.0","revision":"123","purpose":"completed","result":"PASS"}
```

每份回执只列对应单项或同时列全四项。若事件本身声明 purpose 或 result，也必须是 completed 和 PASS。必须包含当前用途，禁止重复、未知用途、额外字段、计划与失败。旧文本会停止校验，保留原始文件和摘要，交原责任人复核，不能把计划自动转成完成。合格退役记录阻止再次发布该版本。

### 多仓在线回退

python -B scripts/lifecycle.py system --input system.json --require-contracts 要求在原 system 输入顶层显式给 rollback_mode 为 online。旧输入不带选项仍可取顺序，rollback_check 为 unverified。在线模式限 Git，各仓当前与目标提交根目录必须有 VERSION 和 rollback-contract.json。示例为 ui 在目标提交同时接受两版 api。

```json
{"id":"ui","version":"1.0.0","accepts":{"api":["1.0.0","1.1.0"]}}
```

每个契约须与所属仓 ID 和该提交 VERSION 一致，无依赖用空对象。当前依赖与输入 accepts 完全一致。顺序沿用当前依赖的逆序，按每个目标的依赖重新检查全部活动版本。目标不兼容返回 rollback_target，过渡冲突返回 rollback_transition，环或缺仓拒绝。成功才返回 rollback_check=online_compatible。未登记历史契约时不要改写旧提交，保留未验证结果并单独评估停机窗口或隔离迁移。只读对象，不执行签出、回退或服务探测。

### Python 离线清单

python -B scripts/lifecycle.py dependencies --input deps.json --require-contracts。deps.json 沿用表中 lock、previous、licenses、scan、approval 字段，另给 format 为 python。扫描和审批均引用独立输出。lock 与可选 previous 指向下列格式，限单一目标环境。previous 必须来自独立可信历史版本，不允许同文件或硬链接。工具无法鉴别另存副本的真实来源。样例摘要为合成值，实际须使用独立导出的制品摘要。

```json
{"format":"python","distributions":[{"name":"Demo_Lib","version":"1.0.0","source":"internal","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","license":"MIT"}]}
```

字段须齐全，拒绝多余字段。名称按小写并将连续的点、下划线和短横线合为一个短横线，规范名唯一。版本仅接受数字点分段及可选 a、b、rc、.post、.dev 数字后缀，不支持范围、epoch 或本地后缀。source 是项目独立维护的来源标识，1 至 128 位 ASCII 字母、数字、点、下划线或短横线，首位字母或数字。来源地址变化须同步更换标识。sha256 为 64 位小写十六进制，许可须在白名单内。changes 为排序后的规范名，首次全量审批，增删和任意条目变化均须审批。扫描回执始终绑定当前原件摘要。SBOM 包含摘要，省略来源。工具不下载依赖，不验证实体制品或扫描器的真实性。原 npm 输入默认保留。

## 阶段回执和历史清单

build、release、deploy、accept、operate 的事件可以省略 purpose 和 result。显式值必须分别是 completed、PASS，空值无效。stage_receipt 会阻断状态、带事件的追溯、发布检查和审批草稿。请将计划与失败证据留档，勿改写原件。风险、事故、纠正、退役仍按各自规则处理。

npm 与 Python 的 previous 必须来自独立可信历史文件，不能与 lock 指向同一文件或硬链接。相同内容的独立文件允许比较，工具无法证明其历史来源。

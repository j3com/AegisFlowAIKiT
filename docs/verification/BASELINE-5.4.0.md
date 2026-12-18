# AegisFlowAIKiT v5.4.0 基线复核

2026-12-18 · KIT-540H 发布，KIT-540I 只读复核。发布来源为 [PR #6](https://github.com/j3com/AegisFlowAIKiT/pull/6) 合并后的 [正式提交 59f0c4c](https://github.com/j3com/AegisFlowAIKiT/commit/59f0c4cd5a2f813008be0a1c81123a7de5625eaf)。v5.3.1 的 [PR #5](https://github.com/j3com/AegisFlowAIKiT/pull/5) 已完成，旧候选说明只用于追溯历史。

## 已验证范围

| GitHub Actions 运行 | 检出提交 | Ubuntu | Windows |
| --- | --- | --- | --- |
| [分支](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50220831689) | `4cf5113` | 15/15，188/188 | 15/15，188/188 |
| [PR #6](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50220839576) | `779ca48` | 15/15，188/188 | 15/15，188/188 |
| [main](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50222431392) | `59f0c4c` | 15/15，188/188 | 15/15，188/188 |

每个作业分别执行发布专项和非归档回归。回归发现 191 项，预先排除 3 个归档场景，执行 188 项，零跳过。PR Windows 作业的浏览器用例记录过一次回环连接中止，结果通过。正式 main 未出现同类提示，另有三次本地复测通过。KIT-540I 复核已有记录，未重跑托管作业。这些结果仅覆盖套件及隔离样例。生产部署、设备、现场性能和客户签收需由接入项目另行验证。

## 按发布提交核验

正式目录 `../dist/AegisFlowAIKiT-v5.4.0` 含 118 份交付文件和一份 BASELINE.json。发布记录如下。

- 提交为 `59f0c4cd5a2f813008be0a1c81123a7de5625eaf`。
- BASELINE.json 的 SHA-256 为 `d25f40c48b78eb2522ac3fe30dcea1162487e2c509844263880484d73d9267fe`。

在维护仓库根目录先运行 `git rev-parse HEAD`。当 HEAD 与发布提交一致时，用 `python -B -X utf8 tools/publish_dist.py --verify` 复核同级目录。若只有维护文档发生变更，提交号仍会变化。发布工具用 HEAD 重建清单，可能只报告 BASELINE.json 摘要不一致。保留原始发布目录与清单，禁止为了消除差异重新发布同版本。

若 HEAD 已前移，可在可信的 v5.4.0 维护环境中执行以下只读核对。先将本页摘要与独立可信的发布记录比对。命令先核对清单字节，再核对版本、提交和文件集合。缺少同级发布目录时，不能据此声明制品已验证。

```powershell
@'
import hashlib, json
from pathlib import Path
from common.baseline import check_distribution

folder = Path("../dist/AegisFlowAIKiT-v5.4.0")
data = (folder / "BASELINE.json").read_bytes()
expected = "d25f40c48b78eb2522ac3fe30dcea1162487e2c509844263880484d73d9267fe"
if hashlib.sha256(data).hexdigest() != expected:
    raise SystemExit("BASELINE.json 摘要不匹配")
record = json.loads(data)
if record["commit"] != "59f0c4cd5a2f813008be0a1c81123a7de5625eaf":
    raise SystemExit("发布提交不匹配")
check_distribution(folder, "5.4.0")
print("已核验文件数", len(record["sha256"]) + 1)
'@ | python -B -X utf8 -
```

这项核对不能替代签名或证明当前源码与发布内容相同。若需比对源码，另按原提交核实发布范围。无需切换默认入口或修改全局设置。

## 旧项目接入

先保留原工具和项目快照，在隔离副本预览并核对手改。七种配置曾完成升级及恢复验证。生产审批需要同提交的 `deploy/config/trace.json`、格式 54 的审批和对应集成证据。风险计算覆盖发布和事件范围。详见[版本说明](../../版本说明.md)与[治理手册](../../templates/deploy/GOVERNANCE.md)。

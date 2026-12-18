# AegisFlowAIKiT v5.5.0 正式基线

2026-12-18 · [PR #9](https://github.com/j3com/AegisFlowAIKiT/pull/9) · [发布提交](https://github.com/j3com/AegisFlowAIKiT/commit/d999289b673a9a38f9c630e83b914720391e2b1d)

[候选记录](KIT-542-550.md) 保留原验收阶段。v5.4.2 是独立验证点，修订已纳入 v5.5.0。下列数量均为每个平台的实测值。

| 运行 | 检出 | Windows 与 Ubuntu 发布专项 | 非归档回归 |
| --- | --- | --- | --- |
| [v5.4.2](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50277109398) | d2760d7fe4dd3aaa38e7c81594ba35455dc3399b | 15/15 | 193/193 |
| [v5.5.0](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50277149295) | 2d09fe27658fed30e698f9c3f458782c0848c996 | 15/15 | 201/201 |
| [PR #9](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50277322623) | 7781d4e97413464c4a352338778bc5f41bca0fb5 | 15/15 | 201/201 |
| [main](https://github.com/j3com/AegisFlowAIKiT/actions/runs/50281611091) | d999289b673a9a38f9c630e83b914720391e2b1d | 15/15 | 201/201 |

各作业按约定排除 3 个归档场景。套件验证不代表接入项目的设备和客户验收。

发布提交 d999289b673a9a38f9c630e83b914720391e2b1d，123 份交付文件加 BASELINE.json 共 124 份，清单 SHA-256 为 68a8ac45cbef62ff217fe1d685a3d94ff139890dfcee7f0b2250b3bdb46299b9。

当 HEAD 等于发布提交时，在维护根目录运行 python -B -X utf8 tools/publish_dist.py --verify。后续文档提交会改变 HEAD。复核历史版本时，使用原提交逐项核对文件、清单摘要、版本及提交号。不要重新发布同一版本或覆盖原清单。克隆仓库不会自动配置用户环境。

## 交接复核

KIT-550H 复核发现，候选交接在结构检查通过后仍可能与实际发布状态不符。KIT-550I 更新共享说明，保留候选阶段记录。复核时先运行 `python -B -X utf8 templates/context_check.py --json`，再比对正式提交、托管运行和发布清单。

## 只读核对历史目录

从独立可信记录确认清单摘要后，在可信的 v5.5.0 维护根目录执行以下命令。缺少同级发布目录时，制品校验仍待执行。

```powershell
@'
import hashlib, json
from pathlib import Path
from common.baseline import check_distribution

folder = Path("../dist/AegisFlowAIKiT-v5.5.0")
data = (folder / "BASELINE.json").read_bytes()
expected = "68a8ac45cbef62ff217fe1d685a3d94ff139890dfcee7f0b2250b3bdb46299b9"
if hashlib.sha256(data).hexdigest() != expected:
    raise SystemExit("BASELINE.json 摘要不匹配")
record = json.loads(data)
if record["commit"] != "d999289b673a9a38f9c630e83b914720391e2b1d":
    raise SystemExit("发布提交不匹配")
check_distribution(folder, "5.5.0")
print("已核验文件数", len(record["sha256"]) + 1)
'@ | python -B -X utf8 -
```

该命令只检查发布目录。确认当前源码与发布内容一致时，还要按原提交比较交付文件集合、Git 对象及文件模式。

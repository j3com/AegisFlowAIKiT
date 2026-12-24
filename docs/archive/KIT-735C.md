# KIT-735C · 项目内正式归档

[发布依据](../verification/BASELINE-7.3.5.md)固定到 PR #28 的实际合并提交。[归档追溯](../verification/KIT-735C-trace.json)从该提交起算，沿用候选中 TEST-79 与 TEST-80 的实现。本次合并的第一父提交是上一版发布提交，维护交接位于第二父提交的前一步。检查器同时核对这两条关系及独立的合并追溯。其余版本沿用原有校验。

## KIT-735D 只读复核

在完整检出中依次执行以下命令，核对 16 个版本、2033 份文件。当前清单应指向源码发布提交 ed14624。维护提交不得重写清单或更改发布范围。

```sh
python -B tools/check_candidate.py
python -B tools/check_dist.py
python -B tools/publish_dist.py --verify
python -B templates/lifecycle.py trace --input docs/verification/KIT-735C-trace.json
```

如有差异，保存输出并回到独立分支核对来源。禁止覆盖历史目录。后续版本先核验源码 main，再发布并单独提交新版本原件和依据。安装与现场验收各自记录。

# KIT-771 · 路径兼容复验

候选 f4e5435 与[原版](KIT-771-before.md)在四环境逐项对照，528 项结果一致。六项新增回归在四环境均通过。3.14.6 将弃用警告视为错误时，合法发布证据、标识、相对路径和交付清单均通过。等长替换产物内容仍被摘要校验拒绝。

test_release_without_deprecation PASS

根目录重复执行 `python -B -W error::DeprecationWarning -m unittest discover -s tests -p test_reserved_paths.py -v`。Windows 证据按宿主规则核对，非 Windows 宿主允许相应证据名。所有宿主的交付路径均按 Windows 规则核对。模拟旧接口缺失时优先使用可用的新接口，必须校验 Windows 保留名而两种接口都缺失时拒绝操作。模拟不代表 Python 3.15 实跑。

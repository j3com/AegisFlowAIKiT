# KIT-760 · 签收变更的双向复核

延续[已有计数实践](KIT-750-practice.md)。来源沿用 2026-12-26 的历史核对，不声称本轮进行了在线复核。仅当 TEST-108 为 consult 时参考，出现依据变化、来源警告或复发时暂停并重新评审。

1. 运行原 85 组正反样本，按原序核对拒绝与通过。复核 847fa49 与当前受信任提交，使用 tools/replay_current.py。不得用回执日期样例替代计数样例。
2. 另在隔离的套件源码根目录执行 `python -B -m unittest discover -s tests -p test_site_clock.py -v` 和 `python -B -m unittest discover -s tests -p test_kit.py -k test_registration_signoff -v`。测试自行创建临时项目。核对分别至少 4 项和 1 项，确认 TEST-152 至 TEST-156 对应的五项均执行且通过，零用例或跳过都不算成功。用同一 UTC 时刻对照两种站点偏移，分别检查当日、未来、历史补录、摘要变化和不落盘。旧命令的格式检查与严格核验分开报告。
3. 任一错误放行或误拒均须保留反例，暂停复用，独立审查后再决定撤回或追加。保留完整回归、旧原件和独立备份。仅用合成回执，不能推断真实身份、时钟可信度或现场结果。

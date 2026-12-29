# KIT-760 · 隔离签收回归

Windows Python 3.11，合成生产报告与虚构单项需求。旧版只做日历检查，新参数不识别。候选按授权的站点核验日限制日期，独立执行以下回归。

- test_clock_calendar PASS
- test_clock_contract PASS
- test_clock_binding PASS
- test_clock_compatibility PASS
- test_registration_signoff PASS
- test_signoff_rate_counts PASS

跨日、UTC 极值、半小时及 45 分钟偏移、闰年补录、非法偏移与日期溢出符合预期。缺少任意参数、重复参数或字段、当前原件摘要变化、错用其他报告和站点均失败且无输出文件。旧命令仍接受格式有效的远期日期。严格模式在预览时同样拦截。未通过项保留 INCOMPLETE。登记分开核对 16/16 和 18/18，旧脚本碰撞阻断。

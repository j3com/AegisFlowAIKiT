# KIT-770I · 原版路径对照

v7.7.0 发布源码 3ff8212，归档 e389ed8。Windows Python 3.11.9、3.12.14、3.14.6 各做 10 组命令行对照。每组均用合成项目和合法名称，分别按默认设置及 `-W error::DeprecationWarning` 运行 source、candidate、released、交付子路径与交付清单验读。

默认均正常。仅 3.14.6 将弃用警告视为错误时，released、子路径和清单验读 3 项退出 1。三个调用点使用已弃用的 is_reserved()。仅在临时进程移除该接口后，原版 released 命令出现未捕获的 AttributeError，交付入口返回结构化失败。

加上断网 Linux Python 3.10.4，共做 4 × 132 项名称对照。31 项证据路径有 8 项设备名结果随宿主变化，43 项标识和 58 项交付子路径在四环境一致。需分别保留两种语义。未安装或验证 Python 3.15。

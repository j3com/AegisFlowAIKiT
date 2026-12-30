from common.environment import options, run
from common.kit import install


if __name__ == "__main__":
    raise SystemExit(run(options("安装 handover", "both"), lambda args: install(args, "handover")))

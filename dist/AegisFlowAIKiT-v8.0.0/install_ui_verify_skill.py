from common.environment import options, run
from common.kit import install


if __name__ == "__main__":
    raise SystemExit(run(options("安装 ui-verify", "both"), lambda args: install(args, "ui-verify")))

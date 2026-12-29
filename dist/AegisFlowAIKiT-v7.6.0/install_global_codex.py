from common.environment import options, run
from common.kit import install


if __name__ == "__main__":
    parser = options("安装 Codex 全局基线")
    parser.set_defaults(scope="global")
    raise SystemExit(run(parser, lambda args: install(args, "baseline")))

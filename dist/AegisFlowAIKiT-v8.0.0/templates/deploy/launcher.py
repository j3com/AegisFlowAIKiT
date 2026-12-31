"""Interactive Windows field entry. CLI arguments never come from a shell string."""
import sys
sys.dont_write_bytecode = True
import subprocess
from kit_core import BUNDLED, HERE, token


def launch():
    settings = input("现场配置 JSON 路径（回车使用默认配置） ").strip().strip('"')
    env = token(input("目标环境名称 ").strip())
    cmd = [sys.executable, "-B", str(HERE/"deploy.py"), "--env", env]
    if settings:
        cmd.extend(["--config", settings])
    if not BUNDLED:
        cmd.extend(["--release", input("输入版本目录 ").strip().strip('"')])
    preview = subprocess.run(cmd + ["--dry-run"])
    if preview.returncode:
        return preview.returncode
    if input("确认上述目标并获授权后再次输入环境名，回车取消 ").strip() != env:
        return 1
    return subprocess.run(cmd + ["--apply", "--confirm", env]).returncode


if __name__ == "__main__":
    raise SystemExit(launch())


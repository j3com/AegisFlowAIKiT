"""Capture the selected device without clearing logcat."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--serial", required=True)
    parser.add_argument("--activity", required=True)
    parser.add_argument("--apk", type=Path)
    parser.add_argument("--label", default="android")
    parser.add_argument("--wait", type=float, default=3)
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.$]+", args.activity) or not re.fullmatch(r"[\w-]+", args.label):
        parser.error("Activity 或标签无效")
    out = Path(".ui-audit") / (args.label + "-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    report = {"serial": args.serial, "activity": args.activity, "passed": False}

    def adb(*cmd):
        return subprocess.check_output(["adb", "-s", args.serial, *cmd], timeout=120)

    try:
        if adb("get-state").strip() != b"device":
            raise ValueError("设备未就绪")
        if args.apk:
            if not args.apk.is_file() or b"Success" not in adb("install", "-r", str(args.apk.resolve())):
                raise ValueError("安装失败")
        since = adb("shell", "date", "+%s").decode().strip()
        if not since.isdigit():
            raise ValueError("无法获取设备时间")
        launch = adb("shell", "am", "start", "-W", "-n", args.activity)
        (out/"launch.txt").write_bytes(launch)
        time.sleep(args.wait)
        png = adb("exec-out", "screencap", "-p")
        logs = adb("logcat", "-d", "-T", since + ".000", "-s", "AndroidRuntime:E")
        (out/"runtime.log").write_bytes(logs)
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("截图失败")
        (out/"screen.png").write_bytes(png)
        report["passed"] = b"Status: ok" in launch and b"Error:" not in launch and b"AndroidRuntime" not in logs
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc)
    finally:
        (out/"report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        sys.stdout.write(str(out) + "\n")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())


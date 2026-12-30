"""Check one linked ELF with the Berkeley size convention."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from verify import local


def measure(text, config):
    lines = [line.split() for line in text.splitlines() if line.strip()]
    if len(lines) != 2 or lines[0][:3] != ["text", "data", "bss"] or len(lines[1]) < 3:
        raise ValueError("需要单一 ELF 的 Berkeley size 输出")
    code, data, bss = map(int, lines[1][:3])
    if min(code, data, bss) < 0:
        raise ValueError("无效段大小")
    values = {"flash": code + data, "ram": data + bss}
    exceeded = []
    for key, actual in values.items():
        limit = config[key + "_max_bytes"]
        if type(limit) is not int or limit <= 0:
            raise ValueError("请按目标板设置正整数预算 " + key)
        if actual > limit:
            exceeded.append(key)
    return dict(values, exceeded=exceeded, status="FAIL" if exceeded else "PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--build", action="store_true")
    source.add_argument("--release-elf", type=Path)
    parser.add_argument("--config", default="scripts/firmware.json")
    args = parser.parse_args()
    root = Path.cwd()
    cfg = json.loads(local(root, args.config).read_bytes())
    if args.release_elf:
        selected = args.release_elf.resolve(strict=True)
        if not selected.is_relative_to(root/".ai-output/releases") or args.release_elf.is_symlink():
            raise ValueError("最终 ELF 必须位于套件发布暂存目录内")
        return check(selected, cfg)
    elf = local(root, cfg["elf"])
    if args.build:
        target = local(root, "build-target")
        toolchain = local(root, cfg["toolchain"])
        if not toolchain.is_file() or not elf.is_relative_to(target):
            raise ValueError("核对目标板工具链及 build-target 内 ELF 路径")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["cmake", "-S", ".", "-B", tmp, "-DCMAKE_TOOLCHAIN_FILE="+str(toolchain)],
                           timeout=300, check=True)
            subprocess.run(["cmake", "--build", tmp], timeout=1500, check=True)
            return check(local(Path(tmp).resolve(), str(elf.relative_to(target))), cfg)
    return check(elf, cfg)


def check(elf, cfg):
    if not elf.is_file() or elf.suffix.lower() != ".elf":
        raise ValueError("缺少本次构建的 ELF")
    result = subprocess.run([cfg["tool"], "--format=berkeley", str(elf)], check=True,
                            capture_output=True, timeout=60, encoding="utf-8")
    info = measure(result.stdout, cfg)
    info["sha256"] = hashlib.sha256(elf.read_bytes()).hexdigest()
    sys.stdout.write(json.dumps(info) + "\n")
    return int(bool(info["exceeded"]))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))

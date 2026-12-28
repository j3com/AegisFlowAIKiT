"""Check an unpacked, unmodified offline distribution against its file list."""
import sys
sys.dont_write_bytecode = True
from kit_core import sha, ROOT, BUNDLED, main, read_json, require, sums, verify_release


def verify_package(folder):
    expected = (folder/"SHA256SUMS.txt").read_text(encoding="utf-8")
    require(expected == sums(folder), "交付包清单不一致，请使用未经修改的解压目录")
    info = verify_release(folder/"01_安装程序")
    data = read_json(folder/"manifest.json")
    require(info["version"] == data["version"] and info["product"] == data["product"], "交付版本不一致")
    require(data["release_sha256"] == sha(folder/"01_安装程序/manifest.json") and
            data["verification"] == info["gate"]["id"], "交付物与构建证据不匹配")
    return {"status": "PASS", "version": data["version"], "product": data["product"]}


if __name__ == "__main__":
    if not BUNDLED:
        sys.exit("请在解压后的交付包中执行此入口")
    raise SystemExit(main(lambda: verify_package(ROOT)))


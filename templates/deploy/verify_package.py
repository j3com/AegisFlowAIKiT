"""Check an unpacked, unmodified offline distribution against its file list."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import re
from kit_core import ROOT, BUNDLED, child, files, main, read_json, require, sha, sums, verify_release


def document_release(directory):
    """Keep the original payload validator and reject ambiguous release evidence."""
    manifest = child(directory, "manifest.json")
    before = sha(manifest)
    record = read_json(manifest, receipt=True)
    require(verify_release(directory) == record and sha(manifest) == before, "文档构建清单变化")
    return record


def documents_pin(projection):
    raw = json.dumps(projection, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def verify_documents(folder, data, pin):
    docs = data["documents"]
    require(pin and pin == documents_pin(docs) == data["documents_sha256"]
            and docs["schemaVersion"] == 1 and docs["type"] == data["type"]
            and docs["deployment"] == data["deployment"]
            and docs["release_sha256"] == data["release_sha256"]
            and data["field_acceptance"] == "NOT_ASSERTED"
            and re.fullmatch("[0-9a-f]{64}", data["review_sha256"]), "文档与独立摘要或交付身份不一致")
    center = folder/"06_使用说明书/交付中心"
    expected = docs["files"]
    require("README.html" in expected and "README.md" in expected and
            {p.relative_to(center).as_posix() for p in files(center)} == expected.keys(), "文档目录不一致")
    for rel, entry in expected.items():
        path = child(center, rel)
        require(path.stat().st_nlink == 1 and path.stat().st_size == entry["size"]
                and sha(path) == entry["sha256"], "文档内容变化")
    require(sorted(data["attachments"]) == sorted(docs["attachments"]), "附件目录不一致")
    require(data["not_supplied"] == docs["not_supplied"], "缺项记录变化")
    for name, checksum in docs["generated"].items():
        require(sha(child(folder, name)) == checksum, "交付说明或配置模板变化")
    for name, checksum in docs["attachments"].items():
        require(sha(child(folder, name)) == checksum, "交付附件变化")
    for name, checksum in docs["tools"].items():
        parent = "07_部署实施手册" if name.endswith(".md") else "03_一键部署工具"
        require(sha(child(folder/parent, name)) == checksum, "随包工具变化")
    expected_files = {"manifest.json", "VERSION", "README_请先阅读.md", "SHA256SUMS.txt",
                      "05_升级与回滚工具/操作说明.md", "04_配置文件模板/deploy.example.json",
                      "03_一键部署工具/config/deploy.example.json", "01_安装程序/manifest.json",
                      "01_安装程序/SHA256SUMS.txt"}
    expected_files.update(docs["attachments"])
    expected_files.update("06_使用说明书/交付中心/"+name for name in expected)
    expected_files.update(("07_部署实施手册/" if n.endswith(".md") else "03_一键部署工具/")+n
                          for n in docs["tools"])
    actual = {p.relative_to(folder).as_posix() for p in files(folder)}
    require({n for n in actual if not n.startswith("01_安装程序/payload/")} == expected_files,
            "包内存在未声明或缺失的资料")


def check_sums(directory):
    # A Windows writer and a POSIX reader may enumerate names differently.
    expected = child(directory, "SHA256SUMS.txt").read_text(encoding="utf-8")
    require(sorted(expected.split("\n")) == sorted(sums(directory).split("\n")),
            "交付包清单不一致，请使用未经修改的解压目录")


def verify_package(folder, docs_sha256=None, sums_sha256=None, *, assembling=False):
    if sums_sha256 is not None:
        require(sha(child(folder, "SHA256SUMS.txt")) == sums_sha256, "独立整包清单摘要不一致")
    check_sums(folder)
    data = read_json(folder/"manifest.json", receipt=True)
    enabled = (docs_sha256 is not None or (folder/"06_使用说明书/交付中心").is_dir()
               or any(k in data for k in ("documents", "documents_sha256", "review_sha256")))
    setup = folder/"01_安装程序"
    info = document_release(setup) if enabled else verify_release(setup)
    require(info["version"] == data["version"] and info["product"] == data["product"], "交付版本不一致")
    require(data["release_sha256"] == sha(folder/"01_安装程序/manifest.json") and
            data["verification"] == info["gate"]["id"], "交付物与构建证据不匹配")
    result = {"status": "PASS", "version": data["version"], "product": data["product"]}
    if enabled:
        require(data["commit"] == info["commit"] and data["built"] == info["started"] and
                data["trace"] == info["gate"].get("trace", []) and
                (folder/"VERSION").read_text("utf8").strip() == data["version"], "文档构建记录不一致")
        verify_documents(folder, data, docs_sha256)
        check_sums(folder/"01_安装程序")
        require(assembling or sums_sha256, "文档交付需独立整包清单摘要 --sums-sha256")
        result.update(documents_sha256=docs_sha256, review_sha256=data["review_sha256"],
                      sums_sha256=sha(folder/"SHA256SUMS.txt"), field_acceptance="NOT_ASSERTED")
    return result


if __name__ == "__main__":
    if not BUNDLED:
        sys.exit("请在解压后的交付包中执行此入口")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs-sha256")
    parser.add_argument("--sums-sha256")
    args = parser.parse_args()
    raise SystemExit(main(lambda: verify_package(ROOT, args.docs_sha256, args.sums_sha256)))


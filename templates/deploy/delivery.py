"""Assemble an offline release with an explicit allowlist. No network or deployment."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile
import zipfile
from verify_package import verify_package
from quality_gate import FORMAL, promote, deployment_proof
from kit_core import (HERE, OUTPUT, ROOT, checked_path, child, config, files, main, moment,
                      release_dir, require, save, sha, sums, verify_release, write)

DOCS_PROFILE = None
FOLDERS = ["01_安装程序", "02_运行环境与依赖", "03_一键部署工具", "04_配置文件模板", "05_升级与回滚工具",
           "06_使用说明书", "07_部署实施手册", "08_测试与验收报告", "09_版本更新记录"]
TOOLS = ("deploy.py", "quality_gate.py", "risk.py", "acceptance.py", "verify_package.py", "deploy.cmd", "launcher.py", "kit_core.py", "adapters.py", "site_install.py", "deploy.ps1", "deploy.sh",
         "health_check.py", "rollback.py", "uninstall.py", "check_environment.py")
EXTRAS = {"dependencies": 1, "examples": 3, "manuals": 5, "evidence": 7, "changes": 8}
BLOCK = re.compile(r"(^\.env(?:\.|$)|^id_(rsa|ed25519)|^credentials|^secrets?(?:\.|$)|^local\.properties$|"
                   r"\.(?:keystore|jks|pfx|p12|key|pem|log|map|pyc|java|kt|c|cpp|h|cs|tsx?|jsx|py|rs|go)$)", re.I)
CONTENT = re.compile(rb"-----BEGIN [^-]*PRIVATE KEY-----|(?:password|passwd|api[_-]?key|secret|access[_-]?token)"
                     rb"""["']?\s*[:=]\s*["']?[a-zA-Z0-9/+=_.-]{6,}""", re.I)


def screen(source, name):
    require(not any(BLOCK.search(p) or p.lower() in {".git", ".idea", ".vscode", ".ai-kit", "__pycache__",
                "node_modules", ".gradle", ".cache", "src"} for p in Path(name).parts), f"拒绝交付 {name}")
    if source.suffix.lower() in (".json", ".txt", ".yaml", ".yml", ".ini", ".md", ".xml", ".properties",
                                 ".html", ".js", ".css", ".toml", ".conf", ".cfg", ".example", ""):
        with source.open("rb") as stream:
            carry = b""
            for data in iter(lambda: stream.read(1024 * 1024), b""):
                require(not CONTENT.search(carry + data), f"请先脱敏 {name}")
                carry = data[-512:]


def builtins_for(data, kind, formal, gate, projection):
    example = {"environments": {"local": {"type": "files", "product": data["product"],
               "root": "REPLACE_WITH_ABSOLUTE_PATH", "stage": "production" if formal else gate["stage"], "protected": True, "checks": []}}}
    example_text = json.dumps(example, ensure_ascii=False, indent=2) + "\n"
    advice = ("目录交付。请独立核对整包 SHA256SUMS.txt 摘要和文档摘要，再打开 06_使用说明书/交付中心/README.html。"
              if projection else "先与发布方核对 ZIP 的 SHA256，解压到独立目录。")
    options = " --docs-sha256 <独立文档摘要> --sums-sha256 <独立整包清单摘要>" if projection else ""
    intro = f"""# {data['product']} {data['version']}

交付类型 {kind}，构建环境 {gate["stage"]}。请从可信渠道取得并独立确认 manifest.json 摘要。正式安装请另传 --manifest-sha256 和配置适用的服务检查。

{advice}需要 Python 3.10+ 和相应平台工具。
请阅读 07_部署实施手册/README_DEPLOY.md，复制 04_配置文件模板/deploy.example.json 到包外，
确认产品、阶段、绝对路径和验收项。正式站点须事先在配置中写入独立可信的 manifest_sha256 和服务检查。进入 03_一键部署工具，执行下列预览，再按授权执行安装。

```text
python -B verify_package.py{options}
python -B deploy.py --config <现场配置文件> --env local --dry-run
python -B deploy.py --config <现场配置文件> --env local --apply --confirm local
python -B health_check.py --config <现场配置文件> --env local
```

默认 files 只安装文件。未提供的依赖、业务手册、检查项和验收证据详见 manifest.json。
"""
    rollback = ("在 03_一键部署工具 目录运行 rollback.py 或 uninstall.py，"
          "参数同安装。回滚依赖站点历史，不会恢复数据库。卸载保留现场配置和备份。\n")
    return {FOLDERS[3]+"/deploy.example.json": example_text,
            FOLDERS[2]+"/config/deploy.example.json": example_text,
            "VERSION": data["version"] + "\n", "README_请先阅读.md": intro,
            FOLDERS[4]+"/操作说明.md": rollback}


def package(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=not DOCS_PROFILE)
    parser.add_argument("--release")
    parser.add_argument("--config")
    parser.add_argument("--type", choices=FORMAL, default="customer")
    parser.add_argument("--report", type=Path, help="同一版本的部署验收报告")
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--audience")
    parser.add_argument("--review")
    parser.add_argument("--review-sha256")
    parser.add_argument("--docs-sha256")
    parser.add_argument("--sums-sha256")
    args = parser.parse_args(argv)
    if args.verify:
        require(not DOCS_PROFILE or args.docs_sha256, "需提供独立摘要")
        if args.docs_sha256 is None and args.sums_sha256 is None:
            return verify_package(checked_path(args.verify))
        return verify_package(checked_path(args.verify), args.docs_sha256, args.sums_sha256)
    require(not args.docs_sha256 and not args.sums_sha256, "核验摘要仅支持 --verify")
    require(DOCS_PROFILE or not (args.audience or args.review or args.review_sha256), "文档未启用")
    release = release_dir(args.release)
    if DOCS_PROFILE:
        try:
            import document_set as docs
            from verify_package import document_release, documents_pin
        except ImportError as exc:
            raise ValueError("文档交付工具不完整，请执行增强登记检查") from exc
        data = document_release(release)
    else:
        data = verify_release(release)
    formal = args.type in ("customer", "offline", "upgrade")
    gate = promote(data, "production" if formal else "staging" if args.type == "demo" else "development")
    if DOCS_PROFILE:
        flags = sys.argv[1:] if argv is None else argv
        require(args.audience and any(a == "--type" or a.startswith("--type=") for a in flags),
                "启用文档后需指定交付类型和受众")
        from kit_core import read_json
        default = HERE/"config/delivery.json"
        location = Path(args.config) if args.config else default if default.is_file() else HERE/"config/delivery.example.json"
        settings = read_json(location, receipt=True)
    else:
        settings = config("delivery", args.config)
    missing = [k for k in FORMAL[args.type] if not settings.get(k)]
    require(not missing, "交付缺少必需材料 " + ", ".join(missing))
    deployment_id = None
    if formal:
        require(args.report, "正式交付需提供部署报告 --report")
        if DOCS_PROFILE:
            report_hash = sha(checked_path(args.report))
            report = deployment_proof(release, data, args.report, receipt=True)
            require(report_hash == sha(args.report), "部署报告变化")
        else:
            report = deployment_proof(release, data, args.report)
        deployment_id = report["deployment_id"]
    allowed = {}
    for category, names in settings.items():
        require(category in EXTRAS and isinstance(names, list), "未知交付类别或文件列表格式错误")
        for name in names:
            source = child(ROOT, name)
            require(source.is_file(), f"缺少交付附件 {name}")
            require(source.stat().st_size > 0, "交付附件为空 " + name)
            target = FOLDERS[EXTRAS[category]] + "/" + source.name
            require(target.casefold() not in {k.casefold() for k in allowed}, "交付附件重名")
            require(target.casefold() != (FOLDERS[3]+"/deploy.example.json").casefold(), "附件与内置文件重名")
            allowed[target] = source
    if DOCS_PROFILE:
        require(docs.key(docs.CENTER) not in {docs.key(n) for n in allowed}, "交付中心保留路径重名")
        require(len({docs.key(n) for n in allowed}) == len(allowed), "交付附件重名")
        for path in allowed.values():
            rel = path.relative_to(ROOT)
            require(rel.parts[0].casefold() not in {"deliverables", "docs", "deploy"} and
                    all(not part.startswith(".") and "~" not in part for part in rel.parts)
                    and path.stat().st_nlink == 1, "文档和私有目录不能通过附件加入")
    for path in allowed.values():
        screen(path, path.relative_to(ROOT).as_posix())
    for name in data["files"]:
        screen(child(release/"payload", name), name)
    generated = builtins_for(data, args.type, formal, gate, bool(DOCS_PROFILE))
    name = data["product"] + "_v" + data["version"] + "_" + moment()[:8]
    dest = checked_path(OUTPUT/"delivery"/args.type/name)
    projection = None
    if DOCS_PROFILE:
        projection, pages = docs.prepare(DOCS_PROFILE, release, args.audience, args.type)
        require(document_release(release) == data, "交付期间构建变化")
        blocked = docs.excluded_hashes(projection, data["product"])
        attachments = {rel: sha(path) for rel, path in allowed.items()}
        for rel, path in allowed.items():
            docs.check_import(path, attachments[rel], blocked)
        for rel, item in data["files"].items():
            docs.check_import(child(release/"payload", rel), item["sha256"], blocked)
        projection.update(attachments=attachments,
                          not_supplied=[k for k in EXTRAS if not settings.get(k)],
                          generated={rel: docs.sha_bytes(text.encode()) for rel, text in generated.items()},
                          tools={f: sha(child(HERE, f)) for f in (*TOOLS, "README_DEPLOY.md", "GOVERNANCE.md")},
                          deployment=deployment_id,
                          report_sha256=report_hash if formal else None)
        pin = documents_pin(projection)
        dest = child(ROOT, "/".join(("deliverables", docs.ARCHIVE, data["version"],
                     projection["release_sha256"], projection["edition"], args.audience, args.type)))
        if args.dry_run:
            if dest.exists():
                verify_package(dest, pin, assembling=True)
            return dict(status="PLAN", folder=str(dest), documents_sha256=pin, projection=projection)
        approval = docs.approve(args, pin, DOCS_PROFILE)
        if dest.exists():
            receipt = verify_package(dest, pin, assembling=True)
            require(receipt["review_sha256"] == approval, "归档审批变化，请使用新版次")
            return dict(receipt, folder=str(dest))
    else:
        archive = checked_path(Path(str(dest) + ".zip"))
        require(not dest.exists() and not archive.exists(), "同名交付包已存在，禁止覆盖")
    if args.dry_run:
        return {"status": "PLAN", "output": str(dest), "files": list(data["files"]), "extras": list(allowed)}
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/("stage" if projection else name)
        for f in FOLDERS:
            (stage/f).mkdir(parents=True)
        setup = stage/FOLDERS[0]
        shutil.copytree(release/"payload", setup/"payload")
        shutil.copyfile(release/"manifest.json", setup/"manifest.json")
        write(setup/"SHA256SUMS.txt", sums(setup))
        tools = stage/FOLDERS[2]
        for tool in TOOLS:
            shutil.copyfile(child(HERE, tool), tools/tool)
        for name in ("README_DEPLOY.md", "GOVERNANCE.md"):
            shutil.copyfile(child(HERE, name), stage/FOLDERS[6]/name)
        for rel, text in generated.items():
            write(child(stage, rel), text)
        for rel, source in allowed.items():
            dest_file = child(stage, rel)
            require(not dest_file.exists(), "附件与内置文件重名")
            shutil.copyfile(source, dest_file)
        manifest = {"format": 1, "type": args.type, "deployment": deployment_id, "verification": gate["id"],
                    "release_sha256": sha(release/"manifest.json"), "trace": gate.get("trace", []), "product": data["product"], "version": data["version"], "commit": data["commit"],
                    "built": data["started"], "packaged": moment(), "attachments": list(allowed),
                    "not_supplied": [k for k in EXTRAS if not settings.get(k)], "field_acceptance": "NOT_ASSERTED"}
        if projection:
            shutil.copytree(pages, stage/docs.CENTER)
            manifest.update(documents=projection, documents_sha256=pin, review_sha256=approval)
        save(stage/"manifest.json", manifest)
        write(stage/"SHA256SUMS.txt", sums(stage))
        if projection:
            receipt = verify_package(stage, pin, assembling=True)
            latest, _ = docs.prepare(DOCS_PROFILE, release, args.audience, args.type)
            require(all(projection[k] == value for k, value in latest.items())
                    and docs.excluded_hashes(latest, data["product"]) == blocked
                    and (not formal or sha(args.report) == projection["report_sha256"])
                    and docs.approve(args, pin, DOCS_PROFILE) == approval
                    and all(sha(path) == projection["attachments"][rel] for rel, path in allowed.items()),
                    "归档期间来源变化")
            docs.publish(stage, dest)
            return dict(receipt, folder=str(dest))
        verify_package(stage)
        packed = Path(tmp)/"bundle.zip"
        with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(stage.rglob("*")):
                z.write(path, path.relative_to(stage.parent).as_posix())
        with zipfile.ZipFile(packed) as z:
            require(z.testzip() is None, "交付 ZIP 校验失败")
        stage.rename(dest)
        packed.rename(archive)
        write(Path(str(archive)+".sha256"), sha(archive) + "  " + archive.name + "\n")
    return {"status": "PASS", "type": args.type, "folder": str(dest), "zip": str(archive), "sha256": sha(archive),
            "not_supplied": manifest["not_supplied"]}


if __name__ == "__main__":
    raise SystemExit(main(package))

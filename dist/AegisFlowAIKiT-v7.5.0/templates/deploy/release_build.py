"""Produce a versioned, checksummed release. Never updates Git or publishes."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile
import time
import zipfile

from quality_gate import STAGES, LEVELS, plan, evaluate, digest, approve, recheck_scope
from kit_core import (ROOT, OUTPUT, VERSION, checked_path, child, config, execute, files, main,
                      moment, payload_info, read_json, require, run_command, save, sha, sums,
                      token, verify_release, write)


def identity(settings, requested):
    sources = []
    if (ROOT/"VERSION").is_file():
        sources.append((ROOT/"VERSION").read_text(encoding="utf-8-sig").strip())
    if (ROOT/"package.json").is_file():
        version = read_json(ROOT/"package.json").get("version")
        if version:
            sources.append(version)
    sources.extend(v for v in (requested, settings.get("version")) if v is not None)
    commit = None
    if (ROOT/".git").exists():
        commit = run_command(["git", "rev-parse", "--verify", "HEAD"])
        require(not run_command(["git", "status", "--porcelain"]), "正式构建前请处理工作区变更")
        tags = run_command(["git", "tag", "--points-at", "HEAD"]).splitlines()
        sources += [t.removeprefix("v") for t in tags if re.fullmatch("v?" + VERSION, t)]
    require(sources and all(isinstance(v, str) and re.fullmatch(VERSION, v) for v in sources) and len(set(sources)) == 1,
            "需提供 X.Y.Z 版本，且与 VERSION、package.json 和 HEAD 版本标签一致")
    return sources[0], commit


def android_metadata(path, settings, version):
    if path.suffix.lower() == ".aab":
        with zipfile.ZipFile(path) as archive:
            mandatory = {"BundleConfig.pb", "base/manifest/AndroidManifest.xml"}
            require(mandatory <= set(archive.namelist()) and all(archive.getinfo(n).file_size for n in mandatory),
                    "AAB 缺少 BundleConfig 或基础模块清单")
            require(archive.testzip() is None, "AAB 内部文件校验失败")
        if settings.get("bundletool"):
            run_command(["java", "-jar", settings["bundletool"], "validate", "--bundle=" + str(path)])
            def attribute(name):
                return run_command(["java", "-jar", settings["bundletool"], "dump", "manifest",
                                    "--bundle=" + str(path), "--xpath=/manifest/@" + name])
            require(attribute("android:versionName") == version, "AAB 版本与发布版本不符")
            if settings.get("application_id"):
                require(attribute("package") == settings["application_id"], "AAB 包名不符")
        result = execute(["jarsigner", "-J-Duser.language=en", "-J-Duser.country=US", "-verify", "-verbose", "-certs", str(path)])
        require(result.returncode == 0 and "jar verified." in result.stdout.lower()
                and "unsigned entries" not in result.stdout.lower()
                and "cn=android debug" not in result.stdout.lower(), "AAB 签名校验失败")
        details = run_command(["keytool", "-J-Duser.language=en", "-J-Duser.country=US",
                               "-printcert", "-jarfile", str(path)])
        match = re.search(r"SHA256:\s*([0-9A-Fa-f:]{64,95})", details)
        require(match, "AAB 证书指纹缺失")
        fingerprint = match[1].replace(":", "").lower()
        pin = settings.get("certificate_sha256", "").replace(":", "").lower()
        require(len(fingerprint) == 64 and (not pin or pin == fingerprint), "AAB 证书不符")
        with zipfile.ZipFile(path) as archive:
            require(any(re.fullmatch(r"META-INF/[^/]+\.(RSA|DSA|EC)", name, re.I)
                        for name in archive.namelist()), "AAB 缺少签名")
        return {"type": "aab", "signature": "jarsigner", "certificate_sha256": fingerprint,
                "bundletool_verified": bool(settings.get("bundletool"))}
    cert = run_command(["apksigner", "verify", "--verbose", "--print-certs", str(path)])
    match = re.search(r"certificate SHA-256 digest:\s*([0-9a-f]{64})", cert, re.I)
    require(match and "cn=android debug" not in cert.lower(), "APK 缺少正式签名")
    expected = settings.get("certificate_sha256", "").replace(":", "").lower()
    require(not expected or expected == match[1].lower(), "签名证书指纹不匹配")
    text = run_command(["aapt", "dump", "badging", str(path)])
    info = re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", text)
    require(info and "application-debuggable" not in text, "APK 元数据错误或可调试")
    require(info[3] == version, "APK versionName 与版本不一致")
    if settings.get("application_id"):
        require(info[1] == settings["application_id"], "APK 包名不符")
    abi = re.search(r"^native-code:(.+)$", text, re.M)
    return {"type": "apk", "package": info[1], "versionCode": info[2], "versionName": info[3],
            "certificate_sha256": match[1].lower(), "abi": re.findall(r"'([^']+)'", abi[1]) if abi else []}


def inventory(settings):
    previous = {}
    for spec in settings["artifacts"]:
        pattern = spec["pattern"]
        require(pattern and not Path(pattern).anchor and ".." not in Path(pattern).parts and
                "\\" not in pattern and ":" not in pattern, "非法产物路径")
        for item in ROOT.glob(pattern):
            checked_path(item)
            require(not item.is_relative_to(OUTPUT), "不能递归收集输出目录")
            for file in files(item) if item.is_dir() else [item]:
                previous[file] = (file.stat().st_mtime_ns, sha(file))
    return previous


def collect(settings, folder, version, started, previous):
    info, seen = {}, set()
    for spec in settings["artifacts"]:
        pattern = spec["pattern"]
        require(pattern and not Path(pattern).anchor and ".." not in Path(pattern).parts and
                "\\" not in pattern and ":" not in pattern, "产物路径必须位于项目内")
        matches = sorted(ROOT.glob(pattern))
        require(matches, f"缺少构建产物 {pattern}")
        for item in matches:
            checked_path(item)
            require(not item.is_relative_to(OUTPUT), "不能递归收集输出目录")
            candidates = files(item) if item.is_dir() else [item]
            count = 0
            for source in candidates:
                require(source.is_file(), f"不是文件 {source.name}")
                relative = source.relative_to(item).as_posix() if item.is_dir() else source.name
                name = (spec.get("prefix", "") + "/" + relative).lstrip("/")
                target = child(folder, name)
                require(name.casefold() not in seen, f"产物路径冲突 {name}")
                seen.add(name.casefold())
                require(not any(s.lower() in {".git", ".ai-kit", "node_modules", ".gradle", "__pycache__"}
                                for s in source.relative_to(ROOT).parts), "产物目录包含开发环境文件")
                require(not re.search(r"(^\.env|\.jks$|\.keystore$|\.p12$|\.pfx$|\.key$|\.pem$|^local\.properties$|[-.]debug[-.])",
                                      source.name, re.I), f"发现敏感或调试文件 {source.name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                if target.suffix.lower() in (".apk", ".aab"):
                    info[name] = android_metadata(target, settings, version)
                if started:
                    mtime = source.stat().st_mtime_ns
                    require(mtime >= started and previous.get(source) != (mtime, sha(target)),
                            f"拒绝混入未刷新的旧产物 {name}，请使用独立干净的构建目录")
                count += 1
            require(count, f"产物为空 {item.name}")
    return info


def final_budget(gate, payload, collected):
    if "firmware-budget" not in gate["required"]:
        return
    names = [name for name in collected if name.lower().endswith(".elf")]
    require(len(names) == 1, "启用固件预算时须归档唯一的最终 ELF")
    name = names[0]
    result = execute(["{python}", "-B", "scripts/firmware_budget.py", "--release-elf",
                      str(child(payload, name))], timeout=120)
    require(result.returncode == 0, "正式 ELF 预算检查失败，请核对预算、工具和实际产物")
    metrics = json.loads(result.stdout)
    require(metrics["status"] == "PASS" and metrics["sha256"] == collected[name]["sha256"],
            "固件预算未关联到最终 ELF")
    gate["checks"]["firmware-budget"]["final"] = dict(metrics, file=name)


def build():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config")
    parser.add_argument("--approval-sha256")
    parser.add_argument("--version")
    parser.add_argument("--stage", choices=STAGES, default="production")
    parser.add_argument("--risk", choices=LEVELS)
    parser.add_argument("--base")
    parser.add_argument("--collect", action="store_true", help="只归档已存在且已审核的产物")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    settings = config("build", args.config)
    product = token(settings["product"])
    require(settings.get("artifacts"), "请配置构建命令和产物白名单")
    require(not args.collect or args.stage == "development", "--collect 只允许开发归档")
    commands = [] if args.collect else settings["commands"]
    require(args.collect or commands, "尚无构建命令，请配置 build.json")
    version, commit = identity(settings, args.version)
    gate = plan(args.stage, args.risk, args.base)
    gate.update(product=product, version=version, build_sha256=digest(settings))
    require(gate["commit"] == commit, "提交在准备期间发生变化")
    parent = OUTPUT/"releases"
    if args.stage != "production":
        parent /= args.stage
    dest = checked_path(parent/(product + "-" + version))
    require(not dest.exists(), "同一版本已归档，禁止覆盖")
    if args.dry_run:
        return {"status": "PLAN", "quality": gate, "output": str(dest), "commands": commands,
                "artifacts": settings["artifacts"], "git": commit}
    log = checked_path(OUTPUT/"logs"/(moment() + ".json"))
    report = {"started": moment(), "status": "FAIL", "commands": [], "version": version,
              "product": product, "commit": commit, "mode": "collect" if args.collect else "build"}
    try:
        evaluate(gate, pin=args.approval_sha256)
        report["verification"] = gate["id"]
        previous = inventory(settings) if commands else {}
        started = time.time_ns() if commands else 0
        for index, command in enumerate(commands, 1):
            result = execute(command, timeout=3600)
            report["commands"].append({"tool": Path(command[0]).name, "exit": result.returncode})
            write(log.with_suffix(f".{index}.log"), result.stdout + "\n" + result.stderr)
            require(result.returncode == 0, f"构建步骤 {index} 失败，日志 {log}")
        require(identity(settings, args.version) == (version, commit), "构建期间版本或提交发生变化")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp)/"stage"
            payload = stage/"payload"
            android = collect(settings, payload, version, started, previous)
            if args.stage == "production" and android:
                require(settings.get("certificate_sha256") and settings.get("application_id"),
                        "正式 Android 构建须固定证书摘要和应用包名")
                require(all(x.get("bundletool_verified") for x in android.values() if x["type"] == "aab"),
                        "正式 AAB 构建须配置 bundletool 验证")
            collected = payload_info(payload)
            final_budget(gate, payload, collected)
            if args.stage != "development":
                recheck_scope(gate)
            if args.stage == "production":
                approve(gate, args.approval_sha256)
            gate["payload_sha256"] = digest(collected)
            manifest = dict(report, format=1, status="PASS", files=collected, android=android, gate=gate)
            save(stage/"manifest.json", manifest)
            write(stage/"SHA256SUMS.txt", sums(stage))
            verify_release(stage)
            save(OUTPUT/"gates"/(gate["id"] + ".json"), gate)
            stage.rename(dest)
        report["status"] = "PASS"
        return {"status": "PASS", "stage": args.stage, "gate": gate["status"], "release": str(dest), "log": str(log),
                "manifest_sha256": sha(dest/"manifest.json")}
    finally:
        save(log, report)


if __name__ == "__main__":
    raise SystemExit(main(build))

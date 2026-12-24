"""ADB single-device and SSH transport to a preconfigured AI Kit site."""
import json
import re
import shutil
from kit_core import require, child, token, execute, run_command, verify_release, sha


def android(action, settings, release, report, apply):
    serial = settings["serial"]
    package = settings["application_id"]
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.:-]{0,127}", serial)
            and re.fullmatch(r"[a-zA-Z][\w]*(?:\.[\w]+)+", package), "请指定唯一设备和包名")
    require(action in ("install", "verify"), "ADB 不自动卸载或降级。请用经过验证的设备恢复方案")
    require(release, "ADB 验收需要关联原始版本目录")
    data = verify_release(release)
    require(data["product"] == settings["product"], "产品不符")
    entries = [(p, v) for p, v in data["android"].items()
               if v["type"] == "apk" and v["package"] == package
               and (not settings.get("apk") or settings["apk"] == p)]
    require(len(entries) == 1, "请选择唯一的 APK，AAB 不能直接安装")
    name, details = entries[0]
    require(name in data["files"], "APK 不在产物清单")
    apk = child(release/"payload", name)
    expected = settings["certificate_sha256"].replace(":", "").lower()
    require(re.fullmatch(r"[a-f0-9]{64}", expected) and expected == details["certificate_sha256"],
            "APK 证书与现场配置不一致")
    report.update(target=serial, application_id=package, version=data["version"],
                  versionCode=details["versionCode"], apk_sha256=sha(apk))
    require(shutil.which("adb") and shutil.which("apksigner") and shutil.which("aapt"), "ADB 需要 adb、aapt 与 apksigner")
    if not apply:
        report["status"] = "PLAN"
        return
    cert = run_command(["apksigner", "verify", "--print-certs", str(apk)])
    require("certificate sha-256 digest: " + expected in cert.lower(), "APK 签名复核失败")
    badging = run_command(["aapt", "dump", "badging", str(apk)])
    expected_info = f"package: name='{package}' versionCode='{details['versionCode']}' versionName='{data['version']}'"
    require(expected_info in badging and "application-debuggable" not in badging, "安装包身份复核失败")
    adb = ["adb", "-s", serial]
    require(run_command(adb + ["get-state"]) == "device", "设备不在线")
    if action == "install":
        require("Success" in run_command(adb + ["install", "-r", str(apk)], timeout=300), "安装未成功")
        report["installed"] = True
    dump = run_command(adb + ["shell", "dumpsys", "package", package])
    require(re.search(r"\bversionCode=" + re.escape(details["versionCode"]) + r"\b", dump)
            and re.search(r"\bversionName=" + re.escape(data["version"]) + r"(?=\s|$)", dump),
            "设备已安装版本不符，请检查设备")
    report["checks"] = ["apk-signature", "device", "versionCode", "versionName"]
    report["device_identity"] = "NOT_VERIFIED"
    if settings.get("stage", "production") != "development" or settings.get("verify_device_apk"):
        paths = run_command(adb + ["shell", "pm", "path", package]).splitlines()
        require(len(paths) == 1 and re.fullmatch(r"package:/[A-Za-z0-9._+/=~-]+\.apk", paths[0]),
                "无法确认唯一的已安装 APK，分包安装需专项验收")
        remote_apk = paths[0].removeprefix("package:")
        actual = run_command(adb + ["shell", "sha256sum", remote_apk]).split()
        require(len(actual) == 2 and actual[1] == remote_apk and actual[0].lower() == report["apk_sha256"],
                "设备 APK 摘要与已验证签名的本地 APK 不一致")
        report.update(device_identity="MATCH", device_apk_sha256=actual[0].lower())
        report["checks"].append("device-apk-sha256")


def remote(action, settings, release, report, apply, backup_id):
    host = settings["host"]
    require(re.fullmatch(r"(?:[a-zA-Z0-9_][\w.-]*@)?[a-zA-Z0-9][a-zA-Z0-9.-]*", host), "SSH 主机别名无效")
    def remote_path(value):
        require(re.fullmatch(r"/[a-zA-Z0-9_./-]+", value) and ".." not in value.split("/"), "远端路径无效")
        return value
    script = remote_path(settings["script"])
    config = remote_path(settings["config"])
    env = token(settings["environment"])
    command = ["python3", script, "--config", config, "--env", env, "--action", action,
               "--expected-product", token(settings["product"]), "--expected-stage", token(settings["stage"]), "--local-only"]
    report.update(target=host, remote_environment=env)
    if backup_id:
        command += ["--backup-id", token(backup_id)]
    if release:
        data = verify_release(release)
        require(data["product"] == settings["product"], "产品不符")
        report.update(version=data["version"], manifest_sha256=sha(release/"manifest.json"))
    require(shutil.which("ssh") and shutil.which("scp"), "需要 OpenSSH 客户端")
    if not apply:
        report["status"] = "PLAN"
        return
    options = ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=10"]
    ssh = ["ssh", "-T", *options, host]
    if release and action == "install":
        stage = run_command(ssh + ["mktemp", "-d", "/tmp/ai-kit.XXXXXXXXXX"])
        require(re.fullmatch(r"/tmp/ai-kit\.[a-zA-Z0-9]+", stage), "远端临时目录无效")
        report["remote_staging"] = stage
        run_command(["scp", *options, "-r", str(release/"manifest.json"), str(release/"payload"),
                     host + ":" + stage + "/"], timeout=1800)
        command += ["--release", stage, "--manifest-sha256", report["manifest_sha256"]]
    if action == "verify":
        if release:
            command += ["--manifest-sha256", report["manifest_sha256"]]
        elif settings.get("manifest_sha256"):
            pin = settings["manifest_sha256"]
            require(re.fullmatch(r"[a-fA-F0-9]{64}", pin), "远端摘要格式错误")
            command += ["--manifest-sha256", pin]
    else:
        command += ["--apply", "--confirm", env]
    result = execute(ssh + command, timeout=1800)
    try:
        report["remote"] = json.loads(result.stdout)
    except ValueError:
        raise ValueError("远端未返回验收报告，请核对远端状态") from None
    require(result.returncode == 0 and report["remote"].get("status") == "PASS", "远端执行失败")
    reply = report["remote"]
    require(reply["environment"] == env and reply["stage"] == settings["stage"]
            and reply["product"] == settings["product"] and reply["action"] == action, "远端环境或操作不一致")
    for key in ("version", "verification", "manifest_sha256", "commit"):
        if key in report:
            require(reply.get(key) == report[key], f"远端返回记录不匹配 {key}")
        elif key in reply:
            report[key] = reply[key]
    report["checks"] = reply.get("checks", [])

"""Versioned file installation, service activation, health and recovery."""
from pathlib import Path
import re
from quality_gate import check_site
import shutil
import socket
import time
from urllib.parse import urlparse
import urllib.request

from kit_core import (checked_path, child, moment, read_json,
                      require, run_command, save, sha, token, verify_release)


def service(settings, active, operation):
    adapter = settings["type"]
    if adapter == "files":
        return
    if adapter == "compose":
        compose = child(active/"payload", settings.get("compose_file", "compose.yaml"))
        require(compose.is_file(), "缺少 compose 配置")
        command = ["docker", "compose", "-p", token(settings["project"]), "-f", str(compose)]
        command += {"start": ["up", "-d", "--wait", "--pull", "never", "--no-build"],
                    "stop": ["down"], "status": ["ps", "--status", "running", "--services"]}[operation]
        result = run_command(command, cwd=active/"payload", timeout=300)
        if operation == "status":
            running = result.splitlines()
            require(running and set(settings.get("services", [])) <= set(running), "容器没有全部运行")
    elif adapter in ("systemd", "nginx"):
        unit = token(settings.get("unit", "nginx") if adapter == "nginx" else settings["unit"])
        if adapter == "nginx":
            if operation == "stop":
                return
            run_command(["nginx", "-t"])
        verb = {"start": "reload" if adapter == "nginx" else "restart",
                "stop": "stop", "status": "is-active"}[operation]
        run_command(["systemctl", verb, unit])
    else:
        raise ValueError(f"不支持的服务类型 {adapter}")


def check_extra(check, active):
    kind = check["type"]
    if kind == "http":
        url = check["url"]
        parsed = urlparse(url)
        require(parsed.scheme in ("http", "https") and not parsed.username and not parsed.password,
                "健康检查地址无效")
        with urllib.request.urlopen(url, timeout=5) as response:
            require(response.status == check.get("status", 200), "健康检查状态码异常")
            if "contains" in check:
                require(check["contains"].encode() in response.read(1024 * 1024), "返回值未通过业务断言")
    elif kind == "tcp":
        with socket.create_connection((check["host"], int(check["port"])), timeout=5):
            pass
    elif kind == "file":
        require(child(active/"payload", check["path"]).is_file(), "必需文件缺失")
    elif kind == "process":
        name = token(check["name"])
        import os
        if os.name == "nt":
            output = run_command(["tasklist", "/FI", "IMAGENAME eq " + name, "/FO", "CSV", "/NH"])
            require(output.lower().startswith('"' + name.lower() + '"'), "进程未运行")
        else:
            run_command(["pgrep", "-x", re.escape(name)])
    else:
        raise ValueError(f"未知检查类型 {kind}")


def validate(active, settings, report, expected=None):
    info = verify_release(active)
    require(not expected or sha(active/"manifest.json") == expected, "安装清单不符合目标版本")
    require(info["product"] == settings["product"], "安装产品不符")
    report["version"] = info["version"]
    report["checks"] = ["files"]
    attempts = max(1, min(int(settings.get("attempts", 1)), 10))
    for i in range(attempts):
        try:
            checks = ["files"]
            if settings["type"] != "files":
                service(settings, active, "status")
                checks.append(settings["type"])
            for check in settings.get("checks", []):
                check_extra(check, active)
                checks.append(check["type"])
            report["checks"] = checks
            return
        except (ValueError, OSError, RuntimeError) as error:
            if i + 1 == attempts:
                raise RuntimeError(f"部署验收失败 {error}") from error
            time.sleep(2)


def install_local(action, settings, release, report, apply, backup_id):
    root = checked_path(Path(settings["root"]).expanduser())
    require(Path(settings["root"]).expanduser().is_absolute() and root != root.parent, "部署路径须为绝对专用目录")
    require(settings["type"] in ("files", "compose", "nginx", "systemd"), "未知部署类型")
    product = token(settings["product"])
    if settings["type"] == "compose":
        token(settings["project"])
    if settings["type"] == "systemd":
        token(settings["unit"])
    report.update(target=str(root), adapter=settings["type"])
    marker = checked_path(root/".ai-kit-site.json")
    active = checked_path(root/"current")
    history = checked_path(root/"history")
    def state():
        return (sha(checked_path(marker)) if marker.exists() else None,
                sha(checked_path(active/"manifest.json")) if active.exists() else None)

    observed = state()
    if marker.is_file():
        require(read_json(marker) == {"product": product, "format": 1}, "站点不属于此产品")
    elif root.exists():
        require(root.is_dir() and not any(root.iterdir()), "拒绝接管已有目录，请使用专用空目录")
    if active.exists():
        require(verify_release(active)["product"] == product, "当前安装身份不匹配")
    if action in ("verify", "rollback", "uninstall"):
        require(active.is_dir() or action == "rollback", "目标没有活动版本")
    if action == "rollback":
        choices = sorted((p.name for p in history.iterdir() if p.name.startswith("backup-")), reverse=True)
        require(choices and (not backup_id or backup_id in choices), "找不到可恢复的备份")
        release = child(history, backup_id or choices[0])
        gate = check_site(release, settings, settings["stage"], None, rollback=True)
        report.update(verification=gate["id"], commit=gate["commit"], backup=release.name)
    if release:
        require(not root.is_relative_to(release) and not release.is_relative_to(root)
                or action == "rollback", "部署目录与版本目录不能重叠")
        info = verify_release(release)
        require(info["product"] == product, "交付产品与站点配置不匹配")
        report.update(version=info["version"], manifest_sha256=sha(release/"manifest.json"))
        if action == "install" and active.exists():
            current = read_json(active/"manifest.json")
            different = sha(active/"manifest.json") != report["manifest_sha256"]
            if different:
                require(tuple(map(int, info["version"].split("."))) >
                        tuple(map(int, current["version"].split("."))), "同版本替换或降级请使用回滚流程")
    for tool in {"files": [], "compose": ["docker"], "systemd": ["systemctl"],
                 "nginx": ["nginx", "systemctl"]}[settings["type"]]:
        require(shutil.which(tool), f"缺少 {tool}")
    if not apply:
        report["status"] = "PLAN"
        return
    if action == "verify":
        if not release:
            if settings.get("manifest_sha256"):
                require(sha(active/"manifest.json") == settings["manifest_sha256"], "活动版本与预期清单不一致")
            gate = check_site(active, settings, settings["stage"], settings.get("manifest_sha256"))
            report.update(verification=gate["id"], commit=gate["commit"], manifest_sha256=sha(active/"manifest.json"))
        validate(active, settings, report, report.get("manifest_sha256"))
        return
    root.mkdir(exist_ok=True, parents=True)
    lock = root/".deploy.lock"
    with lock.open("x", encoding="utf-8") as handle:
        handle.write(moment())
    try:
        require(state() == observed, "等待部署锁时站点已变化，请重新预检")
        if active.exists():
            require(verify_release(active)["product"] == product, "锁内复核活动版本失败")
        if action == "rollback":
            choices = sorted((p.name for p in history.iterdir() if p.name.startswith("backup-")), reverse=True)
            require(choices and release.name == (backup_id or choices[0]) and release.name in choices,
                    "等待部署锁时备份选择发生变化")
            check_site(release, settings, settings["stage"], None, rollback=True)
        if release:
            require(sha(checked_path(release/"manifest.json")) == report["manifest_sha256"],
                    "等待部署锁时目标清单已变化")
        if not marker.exists():
            require(all(p == lock for p in root.iterdir()), "站点不再为空，请重新预检")
            save(marker, {"product": product, "format": 1})
        history.mkdir(exist_ok=True)
        checked_path(root/"config").mkdir(exist_ok=True)
        if action == "install" and active.exists() and sha(active/"manifest.json") == report["manifest_sha256"]:
            validate(active, settings, report, report["manifest_sha256"])
            report["unchanged"] = True
            return
        stage = root/("stage-" + moment())
        if release:
            required = sum(x["size"] for x in info["files"].values())
            require(shutil.disk_usage(root).free > required, "目标空间不足")
            stage.mkdir()
            shutil.copytree(release/"payload", stage/"payload", symlinks=True)
            shutil.copyfile(release/"manifest.json", stage/"manifest.json")
            for name, metadata in info["files"].items():
                if metadata["executable"]:
                    file = child(stage/"payload", name)
                    file.chmod(file.stat().st_mode | 0o111)
            verify_release(stage)
            require(sha(stage/"manifest.json") == report["manifest_sha256"], "复制期间清单改变")
        prior = history/("backup-" + moment())
        had_previous = active.exists()
        stopped = False
        moved = False
        activated = False
        try:
            if had_previous:
                if settings["type"] in ("systemd", "compose"):
                    service(settings, active, "stop")
                    stopped = True
                active.rename(prior)
                moved = True
                report["previous"] = prior.name
            if action == "uninstall":
                report["removed"] = True
                return
            stage.rename(active)
            activated = True
            service(settings, active, "start")
            validate(active, settings, report, report["manifest_sha256"])
        except (Exception, KeyboardInterrupt):
            report["recovery"] = "FAILED"
            if activated:
                if settings["type"] in ("systemd", "compose"):
                    try:
                        service(settings, active, "stop")
                    except Exception:
                        report["stop_failed"] = True
                active.rename(history/("failed-" + moment()))
            if moved:
                prior.rename(active)
            if stopped or moved:
                service(settings, active, "start")
                previous = {}
                validate(active, settings, previous)
                report["recovery"] = "RESTORED"
                report["restored_version"] = previous["version"]
            elif not had_previous:
                report["recovery"] = "NO_PREVIOUS_VERSION"
            else:
                report["recovery"] = "UNCHANGED"
            raise
    finally:
        lock.unlink(missing_ok=True)

"""Run a deployment plan. Changes require --apply and an explicit environment."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
from kit_core import (BUNDLED, OUTPUT, checked_path, config, main, moment, release_dir,
                      require, save, sha, token, write)
from adapters import android, remote
from site_install import install_local
from quality_gate import check_site, target_stage


def entry(default="install"):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config")
    parser.add_argument("--env", required=True)
    parser.add_argument("--release")
    parser.add_argument("--confirm", help="变更受保护环境时重复确认环境名")
    parser.add_argument("--backup-id")
    parser.add_argument("--expected-product")
    parser.add_argument("--expected-stage")
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--report-dir", type=Path)
    if default == "install":
        parser.add_argument("--action", choices=["install", "verify", "rollback", "uninstall", "check"], default=default)
    else:
        parser.set_defaults(action=default)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--apply", action="store_true")
    modes.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    env = token(args.env)
    cfg = config("deploy", args.config)
    require(env in cfg["environments"], "未定义的目标环境，请检查 deploy.json")
    settings = cfg["environments"][env]
    product = token(settings["product"])
    require(not args.expected_product or args.expected_product == product, "远端产品不符")
    action = args.action
    stage = target_stage(env, settings)
    require(not args.expected_stage or stage == args.expected_stage, "远端环境与调用方不符")
    settings = dict(settings, stage=stage)
    if args.local_only:
        require(settings["type"] not in ("ssh", "adb"), "远端目标须为本机安装类型")
    mutate = action in ("install", "rollback", "uninstall")
    apply = not args.dry_run and (args.apply or action == "verify") and action != "check"
    if mutate and apply and (stage == "production" or settings.get("protected", True) or env in ("prod", "production")
                             or settings["type"] in ("adb", "ssh") or action == "uninstall"):
        require(args.confirm == env, "请核实目标后用 --confirm 重复环境名")
    report = {"product": product, "environment": env, "time": moment(), "action": action,
              "adapter": settings["type"], "status": "FAIL", "field_acceptance": "NOT_RUN", "stage": stage, "deployment_id": "DEPLOY-" + moment()}
    reports = checked_path(args.report_dir or (OUTPUT/"reports"))
    persist = apply and not (args.local_only and action == "verify")
    if persist:
        reports.mkdir(parents=True, exist_ok=True)
        report["report"] = str(reports/(report["time"] + ".json"))
        save(Path(report["report"]), report)
    try:
        release = None
        if action == "install" or (action in ("verify", "check") and (args.release or BUNDLED)):
            release = release_dir(args.release)
        if release:
            gate = check_site(release, settings, stage, args.manifest_sha256 or settings.get("manifest_sha256"))
            report.update(verification=gate["id"], commit=gate["commit"], manifest_sha256=sha(release/"manifest.json"))
        if args.manifest_sha256:
            if action == "verify" and not release:
                settings["manifest_sha256"] = args.manifest_sha256.lower()
            else:
                require(release and sha(release/"manifest.json") == args.manifest_sha256.lower(), "版本清单摘要不符")
        if settings["type"] == "adb":
            android("verify" if action == "check" else action, settings, release, report, apply)
        elif settings["type"] == "ssh":
            remote(action, settings, release, report, apply, args.backup_id)
        else:
            install_local(action, settings, release, report, apply, args.backup_id)
        report["status"] = "PASS" if apply else "PLAN"
    except (Exception, KeyboardInterrupt) as error:
        if isinstance(error, KeyboardInterrupt):
            report["reason"] = "执行中断，请核对现场状态"
        else:
            import subprocess
            report["reason"] = "工具超时，请核对现场状态" if isinstance(error, subprocess.TimeoutExpired) else str(error)
        if not apply:
            raise ValueError(report["reason"]) from error
    if persist:
        save(Path(report["report"]), report)
        write(reports/"DEPLOYMENT_REPORT.md", "# 部署记录\n\n```json\n" +
              json.dumps(report, indent=2, ensure_ascii=False) + "\n```\n")
    if report["status"] == "FAIL":
        raise RuntimeError(f"{report['reason']}，报告 {report.get('report')}")
    return report


if __name__ == "__main__":
    raise SystemExit(main(entry))


"""Run local checks, pin their evidence and validate promotion to another stage."""
import sys
sys.dont_write_bytecode = True
import argparse
import tempfile
import json
import math
import re
from datetime import datetime, timedelta
from pathlib import Path
from kit_core import (ROOT, OUTPUT, VERSION, child, config, execute, main, moment, read_json,
                      require, run_command, save, sha, token, verify_release, write)

from risk import LEVELS, STAGES, assess, digest, readiness, interpreter_target, native_requirements


def verifier():
    import importlib.util
    spec = importlib.util.spec_from_file_location("project_verify", ROOT/"scripts/verify.py")
    verify = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verify)
    return verify


def plan(stage, risk=None, base=None):
    child(ROOT, "deploy/config/governance.json")
    child(ROOT, "scripts/verify.py")
    return assess(ROOT, config("quality"), stage, risk, base)


FORMAL = {
    "internal": (),
    "demo": ("manuals",),
    "customer": ("manuals", "evidence", "changes"),
    "offline": ("dependencies", "examples", "manuals", "evidence", "changes"),
    "upgrade": ("manuals", "evidence", "changes", "examples"),
}


def reference(path):
    source = child(ROOT, path)
    require(source.is_file() and source.stat().st_size > 0, f"缺少证据文件 {path}")
    require(source.read_bytes().strip(), f"空证据 {path}")
    return sha(source)


def validate_trace(trace):
    require(isinstance(trace, list) and trace and all(isinstance(t,dict) for t in trace), "需要至少一条需求追溯记录")
    seen = set()
    for row in trace:
        criterion = row.get("criterion")
        if criterion:
            require(re.fullmatch(r"AC-[A-Za-z0-9._-]+", criterion), "验收条件编号须为 AC-...")
        elif sum(item["requirement"] == row["requirement"] for item in trace) > 1:
            raise ValueError("同一需求的多个验收条件须分别指定唯一 criterion 编号")
        for field, prefix in (("requirement", "REQ"), ("task", "TASK"), ("test", "TEST")):
            require(re.fullmatch(prefix + r"-[A-Za-z0-9._-]+", row[field]), f"编号格式错误 {field}")
        if row.get("decision"):
            require(re.fullmatch(r"ADR-[A-Za-z0-9._-]+", row["decision"]), "架构决策编号错误")
        key = criterion or row["requirement"]
        require(key not in seen and row["acceptance"].strip(), "追溯重复或验收标准为空")
        seen.add(key)


def trace_plan(info, *, optional=False):
    """The committed plan, never the editable approval, defines the complete release scope."""
    name = "deploy/config/trace.json"
    path = child(ROOT, name)
    if optional and not path.exists():
        return None
    require(path.is_file() and info["commit"], "请先登记并提交追溯清单 " + name)
    raw = path.read_text("utf-8-sig")
    committed = execute(["git", "show", info["commit"] + ":" + name])
    require(committed.returncode == 0 and committed.stdout.lstrip("\ufeff") == raw,
            "追溯清单未提交或与提交不符")
    def unique_fields(items):
        fields = dict(items)
        require(len(fields) == len(items), "追溯清单存在重复字段")
        return fields

    plan = json.loads(raw, object_pairs_hook=unique_fields)
    require(isinstance(plan, dict) and set(plan) == {"format", "product", "version", "trace", "tests"} and
            type(plan["format"]) is int and plan["format"] == 1, "追溯清单格式无效")
    require(plan["version"] == info["version"] and plan["product"] == info["product"],
            "追溯清单产品或版本不一致")
    validate_trace(plan["trace"])
    for row in plan["trace"]:
        require(all(isinstance(value, str) for value in row.values()), "追溯字段应为字符串")
        require(set(row) <= {"requirement", "decision", "task", "test", "criterion", "acceptance"},
                "追溯清单含未知字段")
    tests = plan["tests"]
    require(isinstance(tests, dict) and set(tests) == {row["test"] for row in plan["trace"]},
            "追溯清单与 TEST 登记不一致")
    for key, rule in tests.items():
        require(isinstance(rule, dict), "追溯映射格式无效 " + key)
        if set(rule) == {"manual"} and rule["manual"] is True:
            continue
        ids = rule.get("ids")
        require(set(rule) == {"ids"} and isinstance(ids, list) and ids
                and all(isinstance(s, str) and s.strip() == s and s for s in ids)
                and len(set(ids)) == len(ids), "追溯映射需要实际用例 ID 或人工审核 " + key)
    return plan


def mapped_ids(plan):
    return sorted({case for rule in plan["tests"].values() for case in rule.get("ids", [])})


def trace_proof(plan, ids):
    return {"trace_sha256": digest(plan), "mapped_count": len(ids),
            "mapped_ids_sha256": digest(ids), "case_hashes": [digest(case) for case in ids]}


def verify_mapping(check, plan):
    ids = mapped_ids(plan)
    require(type(check.get("passed")) is int and check["passed"] >= max(1, len(ids))
            and check.get("mapping") == trace_proof(plan, ids), "测试计数或追溯证明不匹配，请重新集成")


def check_trace(info, review, finalize):
    plan = trace_plan(info)
    require(review.get("trace_sha256") == digest(plan) and review["trace"] == plan["trace"],
            "审批追溯与已登记范围不一致，请核对全部验收条件")
    manual = review.get("manual")
    expected = {key for key, rule in plan["tests"].items() if rule.get("manual")}
    require(isinstance(manual, dict) and set(manual) == expected, "人工测试审核项与追溯清单不一致")
    for key, item in manual.items():
        require(item["result"] == "PASS" and item["reviewer"].strip(), "人工测试未审核通过 " + key)
        evidence_hash = reference(item["evidence"])
        if finalize:
            item["sha256"] = evidence_hash
        require(item.get("sha256") == evidence_hash, "人工测试证据发生变化 " + key)
    if not finalize:
        verify_mapping(info["checks"]["test"], plan)
        info["manual_sha256"] = {key: item["sha256"] for key, item in manual.items()}
    return plan


def performance(metrics):
    require(isinstance(metrics, list) and metrics, "缺少性能基线")
    for item in metrics:
        values = [item[k] for k in ("baseline", "actual", "limit")]
        require(all(type(v) in (float, int) and math.isfinite(v) for v in values), "性能值必须为有限数字")
        require(item["unit"].strip() and item["environment"].strip() and item["name"].strip(), "性能测量信息不完整")
        require(item["direction"] in ("max", "min"), "性能阈值方向错误")
        require(values[1] <= values[2] if item["direction"] == "max" else values[1] >= values[2],
                "性能预算未通过 " + item["name"])


def approval_path(info):
    return child(OUTPUT, "approvals/" + str(info["commit"]) + ".json")


def draft(info):
    require(info["commit"], "正式审批需要已提交的 Git 版本")
    path = approval_path(info)
    require(not path.exists(), "审批文件已存在，未覆盖")
    record = {k: info[k] for k in ("commit", "product", "version", "risk", "base", "policy_sha256", "build_sha256")}
    plan = trace_plan(info)
    record.update(format=54, scope=info["scope"], reviewer="", trace=plan["trace"], trace_sha256=digest(plan),
                  manual={key: {"result": "NOT_RUN", "evidence": "", "reviewer": ""}
                          for key, rule in plan["tests"].items() if rule.get("manual")},
                  checks={k: {"result": "NOT_RUN", "evidence": ""} for k in info["required"] if k not in ("test", "firmware-budget")},
                  metrics=[])
    save(path, record)
    return {"status": "DRAFT", "path": str(path), "required": info["required"]}


def validate_staging(info, link, registration):
    ident = link.get("id", "")
    require(re.fullmatch(r"VERIFY-\d{8}T\d{12}Z", ident or ""), "请指定集成记录 --staging-id")
    path = child(OUTPUT, f"gates/{ident}.json")
    require(path.is_file() and sha(path) == link.get("sha256"), "集成记录缺失或摘要不一致")
    report = read_json(path)
    require(report.get("stage") == "staging" and report.get("id") == ident and
            report.get("status") == "PASS" and report.get("missing") == [] and not report.get("issues"),
            "集成记录未通过")
    for key in ("product", "version", "commit", "base", "risk", "mode", "policy_sha256", "build_sha256"):
        require(report[key] == info[key], "集成记录不匹配 " + key)
    require(report.get("scope") == info["scope"], "集成记录缺少或不匹配风险范围，请重新集成")
    expected = set(info["required"])
    if info["mode"] != "strict":
        expected -= {"review", "security"}
    require(set(report["required"]) == expected, "集成检查范围不一致")
    for key in expected | set(config("quality").get("commands", {})):
        item = report["checks"].get(key, {})
        require(item.get("status") == "PASS" and item.get("command_sha256") and item.get("sha256"),
                "集成检查缺项 " + key)
    require(report["checks"]["test"].get("passed", 0) > 0, "集成记录缺少测试统计")
    verify_mapping(report["checks"]["test"], registration)
    for candidate in path.parent.glob("VERIFY-*.json"):
        if candidate.name <= path.name:
            continue
        later = read_json(candidate)
        if (later.get("stage") == "staging" and later.get("commit") == info["commit"]
                and later.get("status") != "PASS"):
            raise ValueError("存在更新的失败集成记录，请重新集成并审批")
    require(sha(path) == link["sha256"], "集成记录读取期间发生变化")


def approve(info, pin=None, finalize=None):
    require(info["commit"], "生产构建需要 Git 提交")
    require(not info["issues"], " | ".join(info["issues"]))
    path = approval_path(info)
    require(path.is_file(), "缺少审核记录，请先用 quality_gate.py --prepare 生成并完成审核")
    before = sha(path)
    review = read_json(path)
    require(review.get("format") == 54, "旧审核记录请先归档再重新集成和审批")
    require(review.get("scope") == info["scope"], "审核风险范围不匹配，请重新集成和审批")
    for k in ("commit", "product", "version", "risk", "base", "policy_sha256", "build_sha256"):
        require(review[k] == info[k], "审核记录与当前版本不符 " + k)
    require(review["reviewer"].strip(), "缺少审核人")
    validate_trace(review["trace"])
    if "performance" in info["required"]:
        performance(review["metrics"])
    if finalize is not None:
        require("staging" not in review, "已定稿，请归档后重新审核")
        review["staging"] = finalize
    else:
        require(pin and before == pin, "需要独立确认的审批摘要 --approval-sha256，或审批文件已变化")
    link = review.get("staging", {})
    registration = check_trace(info, review, finalize is not None)
    validate_staging(info, link, registration)
    for name in info["required"]:
        if name in ("test", "firmware-budget"):
            continue
        item = review["checks"].get(name, {})
        require(item.get("result") == "PASS", f"必要审核未通过 {name}")
        evidence_hash = reference(item["evidence"])
        if finalize is not None:
            item["sha256"] = evidence_hash
        require(item.get("sha256") == evidence_hash, "审核证据发生变化 " + name)
        if finalize is None:
            if info["checks"].get(name, {}).get("command_sha256"):
                info["checks"][name].update(source="command+review", review_sha256=evidence_hash)
            else:
                info["checks"][name] = {"status": "PASS", "source": "review", "sha256": evidence_hash}
    require(sha(path) == before, "审核记录读取期间发生变化")
    require(run_command(["git","rev-parse","HEAD"]) == info["commit"]
            and not run_command(["git","status","--porcelain"]), "审批期间源码发生变化")
    if finalize is not None:
        recheck_scope(info)
        save(path, review)
        return {"status": "FINALIZED", "approval_sha256": sha(path), "staging": link}
    info["trace"] = [{k: row[k] for k in ("requirement","decision","task","test","criterion","acceptance") if k in row}
                     for row in review["trace"]]
    info.update(approval_sha256=before, staging=link, assurance=52)


def recheck_scope(info):
    # Tags and shallow boundaries can change without altering HEAD or the worktree.
    explicit = info["base"] if info["scope"]["source"] == "explicit" else None
    current = plan(info["stage"], info["risk"], explicit)
    require(not current["issues"] and all(current[k] == info[k] for k in
            ("commit", "scope", "policy_sha256", "required", "risk")),
            "验证期间风险范围或策略发生变化，请重新集成和审批")


def reserve_gate():
    folder = child(OUTPUT, "gates")
    folder.mkdir(parents=True, exist_ok=True)
    # The same prefix owns the report, all check logs and any in-flight claim.
    existing = (p.name.partition(".")[0].upper() for p in folder.iterdir())
    latest = max((name for name in existing if re.fullmatch(r"VERIFY-\d{8}T\d{12}Z", name)), default="")
    ident = "VERIFY-" + moment()
    fmt = "VERIFY-%Y%m%dT%H%M%S%fZ"
    while True:
        # Approval orders reports by name, including after a clock rollback.
        if ident <= latest:
            require(latest != "VERIFY-99991231T235959999999Z", "门禁记录编号已耗尽")
            ident = (datetime.strptime(latest, fmt) + timedelta(microseconds=1)).strftime(fmt)
        pending = child(folder, ident + ".pending")
        try:
            pending.touch(exist_ok=False)
        except FileExistsError:
            latest = ident
            continue
        # A competing writer may have published between the scan and the claim.
        if not pending.with_suffix(".json").exists():
            return pending
        pending.unlink()
        latest = ident


def evaluate(info, tag=False, pin=None):
    policy = config("quality")
    pending = reserve_gate()
    path = pending.with_suffix(".json")
    info.update(id=path.stem, status="FAIL", checks={})
    try:
        require(not info["issues"], " | ".join(info["issues"]))
        if info["stage"] != "development" or tag:
            require(info["commit"], "集成和生产检查需要 Git 提交")
            require(not run_command(["git", "status", "--porcelain"]), "检查前请处理工作区变更")
        commands = policy.get("commands", {})
        require(isinstance(commands, dict), "检查命令需为对象")
        native = native_requirements(ROOT, commands, verifier()) if (ROOT/"scripts/verification.json").exists() else []
        tasks = dict(commands)
        require("firmware-budget" not in tasks, "firmware-budget 是保留检查名")
        if "firmware-budget" in info["required"]:
            tasks["firmware-budget"] = ["{python}", "-B", "scripts/firmware_budget.py", "--build"]
        if "test" in info["required"] and "test" not in tasks:
            tasks["test"] = ["{python}", "-B", "scripts/verify.py", "--require-tests"]
        if info["stage"] != "development":
            require("test" in tasks, "缺少测试命令")
        registration = None
        if info["stage"] != "development":
            registration = trace_plan(info, optional=info["stage"] == "staging")
        for key, command in tasks.items():
            if key == "test" and key not in commands and info["stage"] == "development":
                command.append("--allow-missing")
            token(key)
            require(not (isinstance(command, list) and "scripts/verify.py" in command and "--list" in command),
                    "验证预览不能作为检查结果")
            log = path.with_suffix("." + key + ".log")
            require(isinstance(command, list) and command and all(isinstance(s, str) and s for s in command),
                    f"检查命令无效 {key}")
            is_pytest = key != "test" and (interpreter_target(command) == ("module", "pytest")
                                           or Path(command[0]).name.lower() in ("pytest", "pytest.exe"))
            if is_pytest:
                from test_counts import junit, pytest_args
                with tempfile.TemporaryDirectory() as tmp:
                    xml = Path(tmp)/"result.xml"
                    result = execute(pytest_args(command, xml), timeout=1800)
                    write(log, result.stdout + "\n" + result.stderr, replace=False)
                    if not result.returncode:
                        info["checks"][key] = {"status":"FAIL", "command_sha256":digest(command), "sha256":sha(log)}
                        require(xml.is_file(), f"缺少 pytest 统计 {key}")
                        counts = junit([xml])
                        require(not counts["skipped_ids"], f"pytest 专项 {key} 存在跳过用例")
            else:
                result = execute(command, timeout=1800)
                write(log, result.stdout + "\n" + result.stderr, replace=False)
            if key == "test" and key not in commands and info["stage"] == "development" and result.returncode == 3:
                continue
            info["checks"][key] = {"status": "PASS" if result.returncode == 0 else "FAIL",
                                   "command_sha256": digest(command), "sha256": sha(log)}
            require(result.returncode == 0, f"检查未通过 {key}，详见 {log}")
            if key == "test":
                from test_counts import summary, validate
                try:
                    required = policy.get("required_tests", []) + native
                    mapped = mapped_ids(registration) if registration else []
                    counts = validate(summary(result.stdout), required + mapped, show_missing=False)
                    if registration:
                        passed = set(counts["ids"]) - set(counts["skipped_ids"])
                        matched = [case for case in mapped if case in passed]
                        info["checks"][key]["mapping"] = trace_proof(registration, matched)
                except (ValueError, TypeError):
                    info["checks"][key]["status"] = "FAIL"
                    raise
                info["checks"][key].update(passed=counts["passed"], ids_sha256=digest(counts["ids"]),
                                           skipped=len(counts["skipped_ids"]),
                                           skipped_ids_sha256=digest(counts["skipped_ids"]))
            elif is_pytest:
                info["checks"][key].update(passed=counts["passed"], ids_sha256=digest(counts["ids"]))
            elif interpreter_target(command) == ("module", "unittest"):
                from test_counts import unittest_count
                try:
                    info["checks"][key]["passed"] = unittest_count(result.stderr)
                except ValueError:
                    info["checks"][key]["status"] = "FAIL"
                    raise
        if info["stage"] == "production":
            approve(info, pin)
        missing = [k for k in info["required"] if k not in info["checks"]]
        info["missing"] = missing
        if info["stage"] == "staging":
            require(not missing, "集成阶段缺少必要检查 " + ", ".join(missing))
        info["status"] = "INCOMPLETE" if missing or not tasks else "PASS"
        if info["commit"] and info["stage"] != "development":
            require(run_command(["git", "rev-parse", "HEAD"]) == info["commit"]
                    and not run_command(["git", "status", "--porcelain"]), "检查期间代码发生变化")
            recheck_scope(info)
        return info
    except Exception as exc:
        info.update(status="FAIL", reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        raise
    finally:
        save(path, info, replace=False)
        pending.unlink()


def promote(data, stage):
    gate = data.get("gate", {})
    require(stage in STAGES and gate.get("stage") in STAGES, "缺少 v5 质量门禁记录或环境无效")
    require(STAGES.index(gate["stage"]) >= STAGES.index(stage), "禁止将低环境制品直接提升至目标环境")
    require(all(gate[k] == data[k] for k in ("product", "version", "commit")), "制品与验证记录不匹配")
    require(gate.get("payload_sha256") == digest(data["files"]), "验证记录与产物清单不一致")
    require(gate["status"] == "PASS" or (gate["status"] == "INCOMPLETE" and stage == "development"),
            "质量检查不完整")
    if stage != "development":
        require(data["mode"] == "build" and gate["commit"] and not gate["missing"], "缺少正式构建或检查记录")
        required = set(gate["required"]) | {"test"}
        if stage == "production":
            required.update(("review", "security"))
            validate_trace(gate["trace"])
            require(gate.get("approval_sha256"), "缺少审批摘要")
            require(gate.get("assurance") == 52 and gate.get("staging", {}).get("sha256")
                    and gate["checks"]["test"].get("passed", 0) > 0,
                    "生产制品缺少 v5.2 集成与计数证明，请重新构建")
        if "firmware-budget" in required:
            final = gate["checks"]["firmware-budget"]["final"]
            require(final["status"] == "PASS" and final["file"].lower().endswith(".elf")
                    and final["sha256"] == data["files"][final["file"]]["sha256"], "最终 ELF 与预算记录不一致")
        for name in required:
            item = gate["checks"].get(name, {})
            require(item.get("status") == "PASS" and item.get("sha256"), f"缺失必要检查 {name}")
    return gate


def deployment_proof(release, data, path):
    report = read_json(path)
    checks = report.get("checks")
    require(isinstance(checks, list) and all(isinstance(item, str) for item in checks)
            and set(checks).intersection({"http", "tcp", "process", "systemd", "compose", "nginx", "device"}),
            "部署报告缺少有效的服务或设备检查")
    require(report.get("status") == "PASS" and report["action"] in ("install", "verify")
            and report["manifest_sha256"] == sha(release/"manifest.json")
            and report["verification"] == data["gate"]["id"] and report["version"] == data["version"]
            and report["product"] == data["product"] and report["stage"] in ("production", "staging")
            and report.get("commit") == data["commit"] and report.get("deployment_id"), "报告与版本不匹配")
    if report.get("adapter") == "adb" or "device" in checks:
        require("device-apk-sha256" in checks and report.get("device_identity") == "MATCH"
                and report.get("device_apk_sha256") == report.get("apk_sha256")
                and any(data["files"][name]["sha256"] == report.get("apk_sha256")
                        for name, detail in data.get("android", {}).items()
                        if detail["type"] == "apk" and detail["package"] == report.get("application_id")),
                "缺少匹配的已安装 APK 摘要")
    return report


def target_stage(env, settings):
    minimum = "production" if env.lower() in ("prod", "production") else "development"
    stage = settings.get("stage", "production")
    require(stage in STAGES, "环境 stage 无效")
    return max(minimum, stage, key=STAGES.index)


def check_site(directory, settings, stage, pin, rollback=False):
    data = verify_release(directory)
    gate = promote(data, stage)
    if stage == "production":
        actual = sha(directory/"manifest.json")
        if rollback:
            require(actual in settings.get("rollback_sha256", []), "生产回滚需预先登记历史清单摘要")
        else:
            require(actual == (pin or "").lower(), "生产部署须从独立可信渠道提供对应的清单 SHA256")
        if settings["type"] not in ("adb", "ssh"):
            require(any(c["type"] in ("http", "tcp", "process") for c in settings.get("checks", [])),
                    "生产环境至少配置服务检查，不能仅验证文件")
    return gate


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, default="production")
    parser.add_argument("--risk", choices=LEVELS)
    parser.add_argument("--base")
    parser.add_argument("--require-event", action="store_true", help="要求已验证的 CI 事件范围")
    parser.add_argument("--version")
    parser.add_argument("--config")
    parser.add_argument("--approval-sha256")
    parser.add_argument("--staging-id")
    parser.add_argument("--staging-sha256")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--finalize", action="store_true")
    group.add_argument("--ready", action="store_true", help="只检查集成门禁配置")
    group.add_argument("--prepare", action="store_true")
    group.add_argument("--run", action="store_true")
    group.add_argument("--tag-preflight", action="store_true")
    args = parser.parse_args()
    info = plan(args.stage, args.risk, args.base)
    if args.require_event:
        require(info.get("scope", {}).get("event"), "缺少 CI 事件范围，请配套升级工作流与门禁")
    build = config("build", args.config)
    info["product"] = token(build["product"])
    info["build_sha256"] = digest(build)
    version_file = ROOT/"VERSION"
    info["version"] = args.version or (version_file.read_text(encoding="utf-8-sig").strip()
                                        if version_file.is_file() else None)
    if not info["version"] and (ROOT/"package.json").is_file():
        info["version"] = read_json(ROOT/"package.json").get("version")
    if args.ready:
        require(args.stage == "staging", "--ready 请指定 --stage staging")
        require(not info["issues"], "NOT_READY " + " | ".join(info["issues"]))
        try:
            trace_plan(info, optional=True)
        except (ValueError, KeyError, TypeError, OSError, AttributeError) as error:
            raise ValueError(f"NOT_READY 追溯清单检查失败 {error}") from error
        verify = verifier()
        result = readiness(ROOT, config("quality"), info, verify, verify.STACK)
        if result["issues"]:
            raise ValueError("NOT_READY " + " | ".join(result["issues"]))
        return result
    if args.prepare or args.finalize or (args.run and args.stage == "production"):
        require(re.fullmatch(VERSION, info["version"] or ""), "请指定正式版本 --version X.Y.Z")
    if args.finalize:
        require(args.stage == "production", "定稿仅用于生产审批")
        require(not run_command(["git","status","--porcelain"]), "审批前请处理工作区变更")
        return approve(info, finalize={"id":args.staging_id, "sha256":args.staging_sha256})
    if args.prepare:
        require(not info["issues"], " | ".join(info["issues"]))
        require(args.stage == "production", "审批仅适用于生产阶段")
        return draft(info)
    if args.tag_preflight:
        require(args.stage == "staging", "标签预检使用集成阶段")
        return evaluate(info, tag=True)
    if args.run:
        report = evaluate(info, pin=args.approval_sha256)
        if args.stage == "staging":
            report["staging_sha256"] = sha(child(OUTPUT, "gates/"+report["id"]+".json"))
        return report
    return dict(info, status="BLOCKED" if info["issues"] else "PLAN")


if __name__ == "__main__":
    raise SystemExit(main(cli))

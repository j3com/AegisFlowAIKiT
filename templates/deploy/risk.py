"""Shared risk calculation for the generated gate and the kit doctor."""
import fnmatch
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

VERSION = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
STAGES = ("development", "staging", "production")
MODES = ("light", "standard", "strict")
LEVELS = tuple("L" + str(i) for i in range(5))
VISUAL_SUFFIXES = (".css", ".scss", ".svg", ".png", "strings.xml")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def visual_patterns(policy):
    patterns = policy.get("visual_paths", [])
    require(isinstance(patterns, list) and all(isinstance(p, str) for p in patterns), "visual_paths 需要路径模式数组")
    return patterns


def visual(root, name, policy, base=None):
    path = name.lower().replace("\\", "/")
    patterns = visual_patterns(policy)
    if any(fnmatch.fnmatchcase(path, p.lower()) for p in patterns):
        return True
    if path.endswith(VISUAL_SUFFIXES + (".tsx", ".jsx", ".vue", ".svelte", ".html", ".less")):
        return True
    if re.search(r"/res/(layout|drawable|values|menu)[^/]*/.*\.xml$", "/" + path):
        return True
    if path.endswith((".kt", ".java", ".ts", ".js", ".dart", ".swift")):
        if re.search(r"(^|/)(ui|screens?|views?|pages?|components?|widgets?|compose)/", path):
            return True
        if re.search(r"(screen|activity|fragment|dialog|view|page|widget|composable)\.", path):
            return True
        source = root/name
        if path.endswith(".kt") and source.is_file() and not source.is_symlink() and source.resolve().is_relative_to(root):
            if "@Composable" in source.read_text(encoding="utf-8", errors="replace"):
                return True
        if path.endswith(".kt") and base:
            previous = subprocess.run(["git", "show", base + ":" + name], cwd=root,
                                      capture_output=True, timeout=30)
            return b"@Composable" in previous.stdout
    return False


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def classify(name):
    # Keep the original matches and recognize common class names at word boundaries.
    name = name.replace("\\", "/")
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()
    if re.search(r"(?:^|[/_.-])(?:motor_control|motion_control|firmware_flash|robot_command)(?:$|[/_.-])", words):
        return "L4"
    sensitive = re.search(r"(?:^|[/_.-])(?:auth|database|db|dao|permissions?|protocols?)(?:$|[/_.-])", words)
    name = name.lower()
    if re.search(r"(^|/)(production|actuators?|motion_control|motor_control|firmware_flash)(/|[._-])", name):
        return "L4"
    if sensitive or re.search(r"(^|/)(migrations?|protocols?|auth|permissions|database|schemas?|deploy|security|api)(/|[._-])", name):
        return "L3"
    if name.endswith((".md", ".rst", ".txt")) and not name.endswith(("requirements.txt", "cmakelists.txt")):
        return "L0"
    if name.endswith(VISUAL_SUFFIXES):
        return "L1"
    return "L2"


def path_rules(policy, field):
    rules = policy.get(field, {})
    require(isinstance(rules, dict), f"{field} 需要对象")
    for key, patterns in rules.items():
        valid = key in LEVELS[1:] if field == "risk_paths" else re.fullmatch(r"TEST-[A-Za-z0-9._-]+", key)
        require(valid and isinstance(patterns, list) and patterns, f"{field} 键或路径数组无效")
        for pattern in patterns:
            require(isinstance(pattern, str) and pattern and pattern == pattern.strip()
                    and not re.search(r"[\\:\x00-\x1f]", pattern)
                    and all(part not in ("", ".", "..") for part in pattern.split("/")),
                    f"{field} 使用项目内相对路径模式")
    return rules


def matches(path, patterns):
    # Same case-insensitive fnmatch convention as visual_paths. Also match root files.
    path = path.replace("\\", "/").casefold()
    return any(fnmatch.fnmatchcase(path, glob.casefold())
               or (glob.startswith("**/") and fnmatch.fnmatchcase(path, glob[3:].casefold()))
               for glob in patterns)


def impact_report(info, paths, policy, registration):
    """Report only. Missing hints must never narrow the formal release plan."""
    rules = path_rules(policy, "impact_paths")
    tests = registration["tests"] if registration else {}
    require(rules.keys() <= tests.keys(), "impact_paths 引用了未登记的 TEST，请核对 trace.json")
    affected = set()
    unmapped = []
    for path, detail in paths.items():
        detail["tests"] = sorted(key for key, patterns in rules.items() if matches(path, patterns))
        affected.update(detail["tests"])
        if not detail["tests"]:
            unmapped.append(path)
    trace = [{k: v for k, v in row.items() if k != "acceptance"}
             for row in (registration or {}).get("trace", []) if row["test"] in affected]
    return dict(info, status="PLAN", executed=False, paths=paths, trace=trace, unmapped=unmapped,
                tests={key: tests[key] for key in sorted(affected)}, registered=bool(registration),
                full_gate_required=True)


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


def parse_trace(raw, info):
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


def policy_issues(declared, policy):
    require(declared["mode"] in MODES and declared["minimum_risk"] in LEVELS, "治理声明格式错误")
    require(policy.get("mode") in MODES and policy.get("minimum_risk") in LEVELS, "治理配置缺项或无效")
    issues = []
    for key, order in (("mode", MODES), ("minimum_risk", LEVELS)):
        if order.index(policy[key]) < order.index(declared[key]):
            issues.append(f"治理降级 {key} 声明 {declared[key]} 实际 {policy[key]}")
    return issues


def command_issues(policy):
    issues = []
    commands = policy.get("commands", {})
    require(isinstance(commands, dict), "commands 需要对象")
    test = commands.get("test")
    if isinstance(test, list) and any(str(arg).replace("\\","/").endswith("scripts/verify.py") for arg in test):
        if "--list" in test:
            issues.append("验证预览不能作为检查结果")
        if "--require-tests" not in test or any(str(a).split("=")[0] in
                ("--module","--allow-missing","--level","--case","--unittest") for a in test):
            issues.append("集成测试请使用 scripts/verify.py --require-tests 完整验证")
    ids = policy.get("required_tests", [])
    if not isinstance(ids, list) or not all(isinstance(s, str) and s.strip() for s in ids):
        issues.append("required_tests 须为通过用例 ID 数组")
    return issues


def declaration(root, policy):
    path = root/"deploy/config/governance.json"
    require(path.is_file() and not path.is_symlink(), "缺少治理声明，请升级并提交 deploy/config/governance.json")
    declared = json.loads(path.read_text(encoding="utf-8-sig"))
    require(isinstance(declared, dict) and declared.get("format") == 52, "需要 v5.2 治理声明")
    issues = policy_issues(declared, policy)
    verifier = root/"scripts/verify.py"
    if (verifier.is_symlink() or not verifier.is_file() or
            hashlib.sha256(verifier.read_text(encoding="utf-8").encode()).hexdigest() != declared["verify_sha256"]):
        issues.append("scripts/verify.py 与治理声明不匹配，请将自定义检查移入 verification.json 并合并 v5.2 入口")
    issues.extend(command_issues(policy))
    return declared, issues


def event_range(root):
    """Resolve the runner payload identically before CI checks and at the gate."""
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, encoding="utf-8", timeout=120).strip()

    name = os.getenv("GITHUB_EVENT_NAME")
    if name not in ("push", "pull_request"):
        raise ValueError("未知 GitHub 事件")
    payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if not isinstance(payload, dict):
        raise ValueError("事件数据必须是对象")
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("浅克隆无法验证提交范围，请提供完整历史")
    checkout = git("rev-parse", "--verify", "HEAD")
    zero = "0" * len(checkout)

    def oid(value, field):
        if not isinstance(value, str) or len(value) != len(zero) or not re.fullmatch("[0-9a-fA-F]+", value):
            raise ValueError(f"{field} 缺少完整对象 ID")
        return value.lower()

    def commit(value, field, *, peel=False):
        try:
            resolved = git("rev-parse", "--verify", "--quiet", value + "^{commit}")
        except subprocess.CalledProcessError:
            raise ValueError(f"{field} 提交不存在或历史缺失 {value}") from None
        if not peel and resolved != value:
            raise ValueError(f"{field} 必须是提交")
        return resolved

    if name == "pull_request":
        pr = payload.get("pull_request")
        if not isinstance(pr, dict) or not all(isinstance(pr.get(k), dict) for k in ("base", "head")):
            raise ValueError("缺少 PR 基准与头提交")
        base = commit(oid(pr["base"].get("sha"), "base"), "base")
        head = commit(oid(pr["head"].get("sha"), "head"), "head")
        # Actions normally checks out the synthetic merge, not the source tip.
        if checkout != head and git("show", "-s", "--format=%P", checkout).split() != [base, head]:
            raise ValueError("PR 与检出提交的父提交不一致")
        return "pr", base, head, checkout

    before = oid(payload.get("before"), "before")
    after = oid(payload.get("after"), "after")
    if payload.get("deleted") is not False or after == zero or payload.get("created") is not (before == zero):
        raise ValueError("推送标志与端点冲突或缺失")
    ref = payload.get("ref")
    if not isinstance(ref, str) or not ref.startswith(("refs/heads/", "refs/tags/")):
        raise ValueError("无效 push ref")
    git("check-ref-format", ref)
    tag = ref.startswith("refs/tags/")
    head = commit(after, "after", peel=tag)
    if head != checkout or (tag and commit(ref, "tag", peel=True) != checkout):
        raise ValueError("after、目标引用与检出提交不一致")
    if tag:
        return "tag", None, head, checkout
    if before == zero:
        return "create", None, head, checkout
    return "push", commit(before, "before"), head, checkout


def risk_event(root, commit, run_command):
    raw = os.getenv("AI_KIT_RISK_EVENT")
    if raw is None:
        require(os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("GITHUB_EVENT_NAME") not in
                ("push", "pull_request"), "缺少 CI 事件范围，请配套升级工作流并使用 --export-risk")
        return None
    try:
        event = json.loads(raw)
    except ValueError as exc:
        raise ValueError("CI 事件范围不是有效 JSON") from exc
    require(commit and isinstance(event, dict) and set(event) == {"mode", "base", "head", "checkout"}
            and event["checkout"] == commit, "CI 事件范围与检出提交不一致")
    mode, base, head = event["mode"], event["base"], event["head"]
    require(mode in ("pr", "push", "create", "tag"), "未知 CI 事件")
    if os.getenv("GITHUB_ACTIONS") == "true":
        require(event_range(root) == (mode, base, head, commit), "CI 事件范围与原始 GitHub 事件不一致")
        return event
    endpoints = [head]
    if mode in ("create", "tag"):
        require(base is None, "初推或标签事件基准无效")
    else:
        endpoints.append(base)
    for value in endpoints:
        require(isinstance(value, str) and len(value) == len(commit) and re.fullmatch("[0-9a-f]+", value)
                and run_command(["git", "rev-parse", "--verify", value + "^{commit}"]) == value,
                "CI 事件提交无效")
    if head != commit:
        require(mode == "pr" and run_command(["git", "show", "-s", "--format=%P", commit]).split()
                == [base, head], "CI 事件与检出提交的父提交不一致")
    return event


def assess(root, policy, stage, risk=None, base=None, *, details=None):
    def execute(command):
        return subprocess.run(command, cwd=root, capture_output=True, timeout=120,
                              encoding="utf-8", errors="replace")

    def run_command(command):
        result = execute(command)
        require(result.returncode == 0, "无法获取 Git 比较基准或标签")
        return result.stdout.strip()

    require(policy["mode"] in MODES and policy["minimum_risk"] in LEVELS, "治理强度或风险配置错误")
    require(stage in STAGES, "未知环境")
    declared, issues = declaration(root, policy)
    changed = []
    historical_ui = False
    source = "explicit" if base else "full-history"
    event = None
    event_ui = False
    commit = None
    if (root/".git").exists():
        head = execute(["git", "rev-parse", "--verify", "HEAD"])
        if head.returncode == 0:
            commit = head.stdout.strip()
        if run_command(["git", "rev-parse", "--is-shallow-repository"]) != "false":
            issues.append("浅克隆无法确认完整风险范围，请补齐历史")
        if base:
            require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9./_~-]*", base), "比较基准无效")
            base = run_command(["git", "rev-parse", "--verify", base + "^{commit}"])
            require(base != commit and execute(["git", "merge-base", "--is-ancestor", base, "HEAD"]).returncode == 0,
                    "基准须为当前提交的历史祖先")
        elif commit:
            parent = execute(["git", "rev-parse", "--verify", "HEAD^"])
            if parent.returncode == 0:
                tags = run_command(["git", "tag", "--merged", parent.stdout.strip()]).splitlines()
                versions = [t for t in tags if re.fullmatch("v?" + VERSION, t)]
                if versions:
                    source = "tag"
                    latest = max(versions, key=lambda t: tuple(map(int, t.removeprefix("v").split("."))))
                    base = run_command(["git", "rev-parse", "--verify", latest + "^{commit}"])
        def names(*args):
            result = execute(["git", *args])
            require(result.returncode == 0, "无法确定 Git 变更范围")
            return [x for x in result.stdout.split("\0") if x]
        changed = (names("diff", "--no-renames", "--name-only", "-z", base, "--") if base
                   else names("ls-files", "-z"))
        if commit and not base:
            # Until the first release, keep deleted paths from every reachable parent.
            changed += names("log", "--full-history", "-m", "--format=", "--no-renames",
                             "--diff-filter=D", "--name-only", "-z", commit, "--")
            changed += names("diff", "--no-renames", "--name-only", "-z", commit, "--")
            # A removed composable may have lived in an otherwise ordinary Kotlin file.
            if any(name.lower().endswith(".kt") for name in changed):
                historical_ui = bool(run_command(["git", "log", "--full-history", "-m", "-1",
                                                  "--format=%H", "-G@Composable", commit,
                                                  "--", ":(icase)*.kt"]))
        changed += names("ls-files", "-z", "--others", "--exclude-standard")
        event = risk_event(root, commit, run_command)
        if event:
            comparisons = []
            if event["mode"] == "pr":
                ancestors = run_command(["git", "merge-base", "--all", event["base"], event["head"]])
                require(ancestors, "PR 事件缺少共同祖先")
                comparisons.extend((ancestor, event["head"]) for ancestor in ancestors.splitlines())
                if event["head"] != commit:
                    comparisons.append((event["base"], commit))
            elif event["mode"] == "push":
                comparisons.append((event["base"], commit))
            elif event["mode"] == "create":
                changed += names("ls-tree", "-r", "--name-only", "-z", commit, "--")
            for old, new in comparisons:
                paths = names("diff", "--no-renames", "--name-only", "-z", old, new, "--")
                changed += paths
                # The PR source may differ from both the merge result and its merge base.
                if not event_ui and any(path.lower().endswith(".kt") for path in paths):
                    event_ui = bool(names("diff", "--no-renames", "--name-only", "-z", "-G@Composable",
                                          old, new, "--", ":(icase)*.kt"))
    else:
        require(not base and "AI_KIT_RISK_EVENT" not in os.environ, "无 Git 仓库，无法校验基准或事件范围")
        source = "no-repository"
        changed = [p.relative_to(root).as_posix() for p in (root/"deploy").glob("*.py")]
    if not commit and stage != "development":
        issues.append("缺少 Git 提交，无法确认风险范围")
    changed = sorted(set(changed))
    rules = path_rules(policy, "risk_paths")
    path_rules(policy, "impact_paths")
    detected = set()
    for path in changed:
        automatic = classify(path)
        matches_at = sorted(key for key, patterns in rules.items() if matches(path, patterns))
        detected.add(automatic)
        detected.update(matches_at)
        if details is not None:
            details[path] = {"automatic": automatic, "configured": matches_at,
                             "risk": max([automatic, *matches_at])}
    level = max(risk or "L0", declared["minimum_risk"], policy["minimum_risk"], max(detected, default="L2"))
    mode = max(declared["mode"], policy["mode"], key=MODES.index)
    needs = []
    if stage != "development" or level >= "L2":
        needs.append("test")
    if event_ui or historical_ui or level == "L1" or "L1" in detected or any(
            visual(root, name, policy, base) for name in changed):
        needs.append("visual")
    if (root/"scripts/firmware.json").is_file():
        needs.append("firmware-budget")
    if level >= "L3":
        needs.extend(["integration", "compatibility", "recovery"])
    if level == "L4":
        needs.extend(["authorization", "simulation"])
    if mode == "strict" or stage == "production":
        needs.extend(["review", "security"])
    if mode == "strict" or policy.get("performance_required"):
        needs.append("performance")
    return {"stage": stage, "risk": level, "mode": mode, "commit": commit, "issues": issues,
            "declared": declared, "configured": {k:policy[k] for k in ("mode","minimum_risk")},
            "policy_source": "quality.json" if (root/"deploy/config/quality.json").is_file() else "quality.example.json",
            "scope": {"source": source, "base": base, "event": event, "paths_sha256": digest(changed)},
            "base": base, "changed_count": len(changed), "required": sorted(set(needs)),
            "policy_sha256": digest([declared, policy])}




def interpreter_target(cmd):
    """Return (kind, target) without treating program arguments as input files."""
    exe = cmd[0].replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe")
    python = exe == "{python}" or re.fullmatch(r"python(?:\d+(?:\.\d+)?)?", exe)
    if not python and exe not in ("node", "nodejs"):
        return None, None
    index = 1
    while index < len(cmd):
        arg = cmd[index]
        if arg == "--":
            index += 1
            break
        if not arg.startswith("-"):
            break
        if python and arg == "-m":
            return "module", cmd[index+1] if index+1 < len(cmd) else None
        if python and arg.startswith("-m"):
            return "module", arg[2:]
        if python and arg in ("-W", "-X", "--check-hash-based-pycs"):
            index += 2
            continue
        if python and (re.fullmatch(r"-[bBdEiIOPqsSuvVx]+", arg) or arg.startswith(("-X", "-W"))):
            index += 1
            continue
        if not python and arg in ("--no-warnings", "--enable-source-maps", "--trace-warnings"):
            index += 1
            continue
        # Inline commands, stdin and unrecognized option grammars have no proven script path.
        return None, None
    if index < len(cmd) and cmd[index].lower().endswith((".py", ".pyw") if python else (".js", ".cjs", ".mjs")):
        return "script", cmd[index]
    return None, None


def missing_script(cmd, cwd):
    kind, entry = interpreter_target(cmd)
    if kind == "script" and not (cwd/entry).is_file():
        return entry
    return None


def native_requirements(root, commands, verify):
    native = verify.python_settings(root).get("native_tests", {})
    if native and "test" in commands and commands["test"] != ["{python}", "-B", "scripts/verify.py", "--require-tests"]:
        raise ValueError("native_tests 需要默认主测试入口，请将自定义检查移入 extra")
    return list(native)


def readiness(root, policy, info, verify, stack):
    commands = policy.get("commands", {})
    require(isinstance(commands, dict), "commands 需要对象")
    native_requirements(root, commands, verify)
    findings = list(info["issues"])
    if info["commit"]:
        status = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, timeout=60)
        if status.returncode or status.stdout:
            findings.append("集成执行前需要干净工作区")
    if "firmware-budget" in commands:
        findings.append("firmware-budget 是保留检查名")
    modules = []
    if not info["commit"]:
        findings.append("需要 Git 提交")
    for name, cmd in commands.items():
        if isinstance(cmd, list) and "scripts/verify.py" in cmd and "--list" in cmd:
            findings.append(f"预览不能作为检查 {name}")
        if not isinstance(cmd, list) or not cmd or not all(isinstance(s, str) and s.strip() for s in cmd):
            findings.append(f"命令格式错误 {name}")
        elif cmd[0] != "{python}" and not verify.binary(cmd[0], root) and not (
                os.name == "nt" and cmd[0] in ("./gradlew", "./mvnw") and verify.binary(cmd[0] +
                    (".bat" if cmd[0] == "./gradlew" else ".cmd"), root)):
            findings.append(f"缺少工具 {name} {cmd[0]}")
        elif missing := missing_script(cmd, root):
            findings.append(f"脚本不存在 {name} {missing}")
    if "firmware-budget" in info["required"]:
        cfg = verify.data(verify.local(root, "scripts/firmware.json"))
        if not (root/"scripts/firmware_budget.py").is_file() or not verify.binary("cmake", root):
            findings.append("缺少固件检查脚本或 CMake")
        if not all(type(cfg.get(k)) is int and cfg[k] > 0 for k in ("flash_max_bytes", "ram_max_bytes")):
            findings.append("需要有效的 Flash/RAM 预算")
        if not verify.local(root, cfg["toolchain"]).is_file() or not verify.binary(cfg["tool"], root):
            findings.append("目标板工具链或 size 不可用")
    missing = sorted(set(info["required"]) - set(commands) - {"test", "firmware-budget"})
    if missing and info["stage"] == "staging":
        findings.append("deploy/config/quality.json 缺少命令 " + ", ".join(missing))
    if "test" not in commands or (isinstance(commands["test"], list) and "scripts/verify.py" in commands["test"]):
        verify.check_interpreter()
        work = list(verify.jobs(root, stack))
        modules = sorted({item["module"] for item in work})
        if not any(j["kind"] == "test" for j in work):
            findings.append("未发现测试入口，请配置 test 或 scripts/verification.json")
        uncovered = verify.missing_tests(work, root)
        if uncovered:
            findings.append("模块缺少测试入口 " + ", ".join(sorted(uncovered)))
        for job in work:
            exe = job["command"][0]
            cwd = root/job["module"]
            if interpreter_target(job["command"]) == ("module", "pytest"):
                findings.extend(f"{job['module']} {issue}" for issue in verify.python_issues(cwd))
            if missing_entry := missing_script(job["command"], cwd):
                findings.append(f"脚本不存在 {job['module']} {missing_entry}")
            if not verify.binary(exe, cwd):
                findings.append(f"缺少工具 {job['module']} {exe}")
    return {"stage": info["stage"], "risk": info["risk"], "modules": modules, "scope": info["scope"],
            "required": info["required"], "issues": sorted(set(findings)),
            "mode":info["mode"], "configured":info["configured"], "policy_source":info["policy_source"],
            "status": "NOT_READY" if findings else "CONFIGURED", "executed": False}

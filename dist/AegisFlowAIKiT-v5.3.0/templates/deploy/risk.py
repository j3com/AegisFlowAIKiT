"""Shared risk calculation for the generated gate and the kit doctor."""
import fnmatch
import hashlib
import json
import os
import re
import subprocess

VERSION = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
STAGES = ("development", "staging", "production")
MODES = ("light", "standard", "strict")
LEVELS = tuple("L" + str(i) for i in range(5))

def require(ok, message):
    if not ok:
        raise ValueError(message)


def visual(root, name, policy, base=None):
    path = name.lower().replace("\\", "/")
    patterns = policy.get("visual_paths", [])
    require(isinstance(patterns, list) and all(isinstance(p, str) for p in patterns), "visual_paths 需要路径模式数组")
    if any(fnmatch.fnmatchcase(path, p.lower()) for p in patterns):
        return True
    if path.endswith((".tsx", ".jsx", ".vue", ".svelte", ".html", ".less")):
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
    name = name.lower().replace("\\", "/")
    if re.search(r"(^|/)(production|actuators?|motion_control|motor_control|firmware_flash)(/|[._-])", name):
        return "L4"
    if re.search(r"(^|/)(migrations?|protocols?|auth|permissions|database|schemas?|deploy|security|api)(/|[._-])", name):
        return "L3"
    if name.endswith((".md", ".rst", ".txt")) and not name.endswith(("requirements.txt", "cmakelists.txt")):
        return "L0"
    if name.endswith((".css", ".scss", ".svg", ".png", "strings.xml")):
        return "L1"
    return "L2"


def policy_issues(declared, policy):
    require(declared["mode"] in MODES and declared["minimum_risk"] in LEVELS, "治理声明格式错误")
    require(policy.get("mode") in MODES and policy.get("minimum_risk") in LEVELS, "治理配置缺项或无效")
    issues = []
    for key, order in (("mode", MODES), ("minimum_risk", LEVELS)):
        if order.index(policy[key]) < order.index(declared[key]):
            issues.append(f"治理降级 {key} 声明 {declared[key]} 实际 {policy[key]}")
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
    return declared, issues


def assess(root, policy, stage, risk=None, base=None):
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
    commit = None
    if (root/".git").exists():
        head = execute(["git", "rev-parse", "--verify", "HEAD"])
        if head.returncode == 0:
            commit = head.stdout.strip()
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
                    latest = max(versions, key=lambda t: tuple(map(int, t.removeprefix("v").split("."))))
                    base = run_command(["git", "rev-parse", "--verify", latest + "^{commit}"])
        def names(*args):
            result = execute(["git", *args])
            require(result.returncode == 0, "无法确定 Git 变更范围")
            return [x for x in result.stdout.split("\0") if x]
        changed = (names("diff", "--no-renames", "--name-only", "-z", base, "--") if base
                   else names("ls-files", "-z"))
        changed += names("ls-files", "-z", "--others", "--exclude-standard")
    else:
        changed = [p.relative_to(root).as_posix() for p in (root/"deploy").glob("*.py")]
    detected = {classify(p) for p in changed}
    level = max(risk or "L0", declared["minimum_risk"], policy["minimum_risk"], max(detected, default="L2"))
    mode = max(declared["mode"], policy["mode"], key=MODES.index)
    needs = []
    if stage != "development" or level >= "L2":
        needs.append("test")
    if level == "L1" or "L1" in detected or any(visual(root, name, policy, base) for name in changed):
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
            "base": base, "changed_count": len(set(changed)), "required": sorted(set(needs)),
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
    return {"stage": info["stage"], "risk": info["risk"], "modules": modules,
            "required": info["required"], "issues": sorted(set(findings)),
            "mode":info["mode"], "configured":info["configured"], "policy_source":info["policy_source"],
            "status": "NOT_READY" if findings else "CONFIGURED", "executed": False}

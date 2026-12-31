"""List or run checks in an explicitly bounded set of workspace modules."""
import argparse
import ast
import re
import importlib.util
import inspect
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

STACK = "__STACK__"
GROUPS = ("apps", "packages", "services", "modules", "libs")
SINGLES = ("frontend", "backend", "web", "api", "client", "server", "mobile", "firmware")
MARKERS = ("package.json", "gradlew", "gradlew.bat", "pom.xml", "go.mod", "Cargo.toml",
           "pyproject.toml", "requirements.txt", "pytest.ini", "CMakeLists.txt", "tests")


def data(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def local(root, name):
    if not isinstance(name, str) or not name.strip() or Path(name).anchor or ".." in Path(name).parts or ":" in name:
        raise ValueError(f"模块须为项目内相对路径 {name}")
    path = root
    for part in Path(name).parts:
        if part.casefold() in (".git", ".ai-kit", ".ai-output", "node_modules") or part.endswith((" ", ".")):
            raise ValueError(f"受保护模块路径 {name}")
        path /= part
        if path.is_symlink() or (path.exists() and
                getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"拒绝沿链接进入模块 {name}")
    if not path.resolve().is_relative_to(root):
        raise ValueError("模块越界")
    return path


def python_settings(root):
    path = local(root, "scripts/verification.json")
    config = data(path).get("python", {}) if path.exists() else {}
    if not isinstance(config, dict) or set(config) - {"groups", "extras", "allow_skipped", "native_tests"}:
        raise ValueError("python 仅支持 groups、extras、allow_skipped、native_tests")
    for field in ("groups", "extras"):
        names = config.get(field, [])
        if not isinstance(names, list) or not all(isinstance(s, str) and
                re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", s) for s in names):
            raise ValueError(f"python.{field} 需要有效的名称数组")
    allowed = config.get("allow_skipped", {})
    if not isinstance(allowed, dict) or not all(isinstance(v, str) and v.strip()
            and k.partition(":")[0] and k.partition(":")[2].strip() for k,v in allowed.items()):
        raise ValueError("python.allow_skipped 需要模块限定的用例 ID 与非空原因")
    native = config.get("native_tests", {})
    if not isinstance(native, dict):
        raise ValueError("python.native_tests 需要模块用例 ID 与超时秒数的映射")
    if native:
        known = {p.relative_to(root).as_posix():p for p in modules(root)}
        for key, seconds in native.items():
            name, _, case = key.partition(":")
            if name not in known or not NATIVE_CASE.fullmatch(case):
                raise ValueError(f"native_tests 需要已登记模块与 probe_文件.类.test_方法 {key}")
            if type(seconds) is not int or not 1 <= seconds <= 300:
                raise ValueError(f"native_tests 超时须为 1 到 300 的整数秒 {key}")
            if key in allowed:
                raise ValueError(f"native_tests 必测项不可跳过 {key}")
            native_file(known[name], case)
    return config


NATIVE_CASE = re.compile(r"probe_[A-Za-z0-9_]+\.[A-Za-z_]\w*\.test_[A-Za-z0-9_]+", re.ASCII)


def native_file(module, case):
    if not NATIVE_CASE.fullmatch(case):
        raise ValueError("native_tests 用例名无效")
    path = local(module, "native_checks/" + case.partition(".")[0] + ".py")
    if not path.is_file():
        raise ValueError(f"native_tests 缺少 {path.name}")
    return path


def native_suite(module, case):
    # Load only the named file, without discovery or package-level load_tests hooks.
    stem, cls, method = case.split(".")
    spec = importlib.util.spec_from_file_location(stem, native_file(module, case))
    probe = importlib.util.module_from_spec(spec)
    sys.modules[stem] = probe
    spec.loader.exec_module(probe)
    target = getattr(probe, cls, None)
    if not isinstance(target, type) or not issubclass(target, unittest.TestCase):
        raise ValueError("native_tests 需要 unittest.TestCase")
    if method not in unittest.TestLoader().getTestCaseNames(target):
        raise ValueError("native_tests 指定方法不存在")
    func = getattr(target, method)
    if (inspect.isgeneratorfunction(func) or inspect.isasyncgenfunction(func) or
            (inspect.iscoroutinefunction(func) and not issubclass(target, unittest.IsolatedAsyncioTestCase))):
        raise ValueError("native_tests 需要可执行测试，异步请用 IsolatedAsyncioTestCase")
    return unittest.TestSuite([target(method)])


def run_native(cwd, job):
    from test_counts import summary
    case = job["command"][-1]
    key = job["module"] + ":" + case
    seconds = job["timeout_seconds"]
    # Do not forward arbitrary native output or wait for inherited pipe handles.
    with tempfile.TemporaryFile() as output:
        try:
            result = subprocess.run(job["command"], cwd=cwd, timeout=seconds,
                                    stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"native_tests {key} 超时 {seconds}s") from exc
        if result.returncode == 4:
            raise ValueError(f"native_tests {key} 跳过或未执行，退出码 4")
        if result.returncode:
            raise ValueError(f"native_tests {key} 失败，退出码 {result.returncode}")
        if output.tell() > 1024 * 1024:
            raise ValueError(f"native_tests {key} 统计输出超限")
        output.seek(0)
        try:
            counts = summary(output.read().decode("utf-8", errors="replace"))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"native_tests {key} 缺少有效统计") from exc
    if counts["passed"] != 1 or counts["ids"] != [case] or counts["skipped_ids"]:
        raise ValueError(f"native_tests {key} 未实际执行或跳过")
    return counts


def check_interpreter():
    expected = os.getenv("AI_KIT_PYTHON_PREFIX")
    if expected and Path(expected).resolve() != Path(sys.prefix).resolve():
        raise ValueError("Python 解释器与 CI 安装环境不一致，请检查 PATH 和 sys.prefix")


def python_files(p):
    for directory in (p, local(p, "tests")):
        if not directory.is_dir():
            continue
        for pattern in ("test*.py", "*_test.py"):
            for f in directory.glob(pattern if directory == p else "**/" + pattern):
                if f.is_file():
                    yield local(p, str(f.relative_to(p)))


def python_issues(p):
    issues = []
    if not importlib.util.find_spec("pytest"):
        issues.append("缺少 pytest，请核对解释器和开发依赖")
    for name in ("pyproject.toml", "pytest.ini", ".pytest.ini", "setup.cfg", "tox.ini"):
        path = local(p, name)
        if path.is_file() and re.search(r"(?m)^\s*asyncio_mode\s*=", path.read_text(encoding="utf-8-sig")):
            if not importlib.util.find_spec("pytest_asyncio"):
                issues.append("asyncio_mode 需要 pytest-asyncio")
            break
    return issues


def needs_pytest(p, files):
    if (p/"pytest.ini").is_file() or (p/".pytest.ini").is_file():
        return True
    project = local(p, "pyproject.toml")
    if project.is_file() and re.search(r"(?m)^\s*\[tool\.pytest(?:\.|\])", project.read_text(encoding="utf-8-sig")):
        return True
    for f in files:
        if f.name.endswith("_test.py"):
            return True
        try:
            tree = ast.parse(f.read_bytes(), filename=str(f))
        except SyntaxError as exc:
            raise ValueError(f"测试文件语法错误 {f.name} 第 {exc.lineno} 行") from exc
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                return True
            if isinstance(node, ast.ClassDef) and node.name.startswith("Test") and not node.bases:
                return True
            if isinstance(node, ast.ImportFrom) and node.module == "pytest":
                return True
            if isinstance(node, ast.Import) and any(n.name == "pytest" for n in node.names):
                return True
    return False


def modules(root):
    cfg = local(root, "scripts/verification.json")
    settings = data(cfg) if cfg.exists() else {}
    names = settings.get("modules")
    if set(settings) - {"modules", "features", "extra", "python", "cmake_config"}:
        raise ValueError("verification.json 仅支持 modules、features、extra、python、cmake_config")
    if names is not None:
        if not isinstance(names, list) or not names:
            raise ValueError("modules 需要非空路径数组")
        paths = {local(root, n) for n in names}
        if not all(p.is_dir() for p in paths):
            raise ValueError("配置的模块目录不存在")
    else:
        paths = {root}
        candidates = [local(root, n) for n in SINGLES]
        for name in GROUPS:
            group = local(root, name)
            if group.is_dir():
                candidates.extend(local(root, str(p.relative_to(root))) for p in group.iterdir()
                                  if not p.name.startswith(".") and p.name != "node_modules")
        for p in candidates:
            if p.is_dir() and (any((p/m).exists() for m in MARKERS)
                               or any(p.glob("test*.py")) or any(p.glob("*.csproj")) or any(p.glob("*.sln*"))):
                paths.add(p)
    return sorted(paths)


def manager(p, root):
    while True:
        for lock, pm in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("package-lock.json", "npm")):
            if (p/lock).is_file():
                return pm
        if p == root:
            return "npm"
        p = p.parent


def entries(p, root, stack):
    py = sys.executable
    has = lambda name: (p/name).is_file()
    if has("package.json"):
        scripts = data(p/"package.json").get("scripts", {})
        for key in ("lint", "typecheck", "test", "build"):
            if key in scripts:
                yield key, [manager(p, root), "run", key]
    if has("gradlew") or has("gradlew.bat"):
        wrapper = "./gradlew.bat" if os.name == "nt" else "./gradlew"
        if stack == "android" or has("app/src/main/AndroidManifest.xml"):
            yield "lint", [wrapper, "lintDebug"]
            yield "test", [wrapper, "testDebugUnitTest"]
            yield "build", [wrapper, "assembleDebug"]
        else:
            yield "test", [wrapper, "test", "check"]
    if has("pom.xml"):
        wrapper = "./mvnw.cmd" if os.name == "nt" else "./mvnw"
        yield "test", [wrapper if has(wrapper) else "mvn", "test", "-DfailIfNoTests=true"]
    if any(p.glob("*.csproj")) or any(p.glob("*.sln")) or any(p.glob("*.slnx")):
        yield "test", ["dotnet", "test"]
    if has("go.mod"):
        yield "lint", ["go", "vet", "./..."]
        yield "test", ["go", "test", "./..."]
    if has("Cargo.toml"):
        yield "test", ["cargo", "test"]
    if (p/"src").is_dir() and any((p/"src").rglob("package.xml")):
        yield "build", ["colcon", "build"]
        yield "test", ["colcon", "test", "--return-code-on-test-failure"]
    elif has("CMakeLists.txt"):
        config_path = local(root, "scripts/verification.json")
        config = data(config_path).get("cmake_config", "Debug") if config_path.is_file() else "Debug"
        if not isinstance(config, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+-]*", config):
            raise ValueError("cmake_config 需要有效的构建配置名")
        build = "build-host" if stack == "embedded" else "build"
        opts = ["-DBUILD_HOST_TESTS=ON"] if stack == "embedded" else []
        yield "prepare", ["cmake", "-S", ".", "-B", build, *opts]
        yield "build", ["cmake", "--build", build, "--config", config]
        yield "test", ["ctest", "--test-dir", build, "--output-on-failure", "--no-tests=error", "-C", config]
    files = set(python_files(p))
    roots = []
    if any(f.parent == p for f in files):
        roots.append(".")
    if any(f.parent != p for f in files):
        roots.append("tests")
    if roots or has("pytest.ini") or has(".pytest.ini"):
        if importlib.util.find_spec("pytest") or needs_pytest(p, files):
            yield "test", [py, "-B", "-m", "pytest", "-p", "no:cacheprovider",
                           "--strict-config", "--strict-markers", *(["."] if "." in roots else roots or ["."])]
        else:
            if "tests" in roots and "." in roots and (p/"tests/__init__.py").is_file():
                roots.remove("tests")
            for directory in roots:
                yield "test", [py, "-B", str(Path(__file__).resolve()), "--unittest", directory]


def jobs(root, stack=STACK, module=None, level="V2", case=None):
    native = python_settings(root).get("native_tests", {})
    selected = local(root, module) if module else None
    paths = modules(root)
    if selected and selected not in paths:
        raise ValueError("指定模块未登记或未发现")
    cfg = root/"scripts/verification.json"
    settings = data(cfg) if cfg.exists() else {}
    extra = settings.get("extra", {})
    features = settings.get("features", [])
    supported = {"go-race", "python-static", "rust-strict", "cppcheck", "sanitizers"}
    if not isinstance(features, list) or not all(isinstance(s, str) and s in supported for s in features):
        raise ValueError("未知专项验证 features")
    if not isinstance(extra, dict) or set(extra) - {p.relative_to(root).as_posix() for p in paths}:
        raise ValueError("extra 含未登记的模块")
    for p in paths:
        if selected and p != selected:
            continue
        name = p.relative_to(root).as_posix()
        items = list(entries(p, root, stack))
        if (p/"go.mod").is_file() and "go-race" in features:
            items.append(("test", ["go", "test", "-race", "-count=1", "./..."]))
        if (p/"Cargo.toml").is_file() and "rust-strict" in features:
            items.extend([("lint", ["cargo", "fmt", "--check"]),
                          ("lint", ["cargo", "clippy", "--all-targets", "--", "-D", "warnings"])])
        if "python-static" in features and (any(p.glob("*.py")) or (p/"pyproject.toml").exists()
                or any("pytest" in cmd or "--unittest" in cmd for _, cmd in items)):
            items.extend([("lint", ["ruff", "check", "."]), ("typecheck", ["mypy", "."])])
        if (p/"CMakeLists.txt").is_file():
            if "cppcheck" in features:
                sources = [d for d in ("core", "src", "app", "hal") if (p/d).is_dir()]
                if not sources:
                    raise ValueError(f"{name} 请用 extra 指定 Cppcheck 源目录")
                items.insert(0, ("lint", ["cppcheck", "--enable=warning,performance,portability",
                                         "--error-exitcode=1", *sources]))
            if "sanitizers" in features:
                options = "-fsanitize=address,undefined -fno-omit-frame-pointer"
                for kind, cmd in items:
                    if kind == "prepare":
                        cmd += [f"-DCMAKE_{lang}_FLAGS={options}" for lang in ("C", "CXX")]
        if not isinstance(extra.get(name, []), list):
            raise ValueError("extra 的模块值须是检查数组")
        for item in extra.get(name, []):
            if not isinstance(item, dict) or item.get("kind") not in ("lint", "typecheck", "test", "build", "prepare"):
                raise ValueError("extra 检查类型无效")
            cmd = item.get("command")
            if not isinstance(cmd, list) or not cmd or not all(isinstance(v, str) and v for v in cmd):
                raise ValueError("extra 需要非空命令数组")
            items.append((item["kind"], [sys.executable if a == "{python}" else a for a in cmd]))
        selector = case if case and ":" in case else f"{name}:{case}"
        exact = level == "V1" and selector in native and selector.partition(":")[0] == name
        for key, seconds in native.items():
            owner, _, target = key.partition(":")
            if owner != name or level == "V0":
                continue
            if exact and key != selector:
                continue
            if level == "V1" and not exact and (not case or case not in target):
                continue
            cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve()), "--native-case", target]
            yield {"module":name, "kind":"test", "command":cmd, "timeout_seconds":seconds}
        if exact:
            # Regular runners would reject a native-only ID as an empty selection.
            continue
        for kind, cmd in items:
            if level == "V0" and kind not in ("lint", "typecheck"):
                continue
            if level == "V1":
                if kind != "test":
                    continue
                if not case or case.startswith("-"):
                    raise ValueError("V1 请指定 --case 测试名称")
                if "pytest" in cmd:
                    cmd = cmd + ["-k", case]
                elif "--unittest" in cmd:
                    cmd = cmd + ["--case", case]
                elif cmd[:2] == ["go", "test"]:
                    cmd = cmd + ["-run", case]
                elif cmd[0].startswith("./gradlew"):
                    cmd = cmd + ["--tests", case]
                elif cmd[0] == "ctest":
                    cmd = cmd + ["-R", case]
                elif cmd[0] == "cargo":
                    cmd = cmd + [case]
                elif cmd[0] == "dotnet":
                    cmd = cmd + ["--filter", case]
                elif cmd[0] in ("mvn", "./mvnw", "./mvnw.cmd"):
                    cmd = cmd + ["-Dtest=" + case]
                elif cmd[:3] in ([m, "run", "test"] for m in ("npm", "pnpm", "yarn")):
                    cmd = cmd + (["--"] if cmd[0] == "npm" else []) + [case]
                else:
                    continue
            yield {"module": name, "kind": kind, "command": cmd}


def missing_tests(work, root, module=None):
    names = {j["module"] for j in work}
    if not module:
        cfg = root/"scripts/verification.json"
        explicit = cfg.is_file() and "modules" in data(cfg)
        names.update(p.relative_to(root).as_posix() for p in modules(root)
                     if explicit or p != root or (root/"pyproject.toml").is_file())
    return sorted(names - {j["module"] for j in work if j["kind"] == "test"})


def checks():
    for job in jobs(Path.cwd()):
        yield job["kind"], job["command"]


def binary(exe, cwd):
    if "/" in exe or "\\" in exe:
        path = cwd/exe
        return str(path) if path.is_file() else None
    return shutil.which(exe)


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--require-tests", action="store_true")
    parser.add_argument("--module")
    parser.add_argument("--level", choices=("V0", "V1", "V2"), default="V2")
    parser.add_argument("--case")
    parser.add_argument("--unittest", choices=[".", "tests"], help=argparse.SUPPRESS)
    parser.add_argument("--native-case", help=argparse.SUPPRESS)
    return parser, parser.parse_args(argv)


def main(parsed=None):
    parser, args = parsed or arguments(None)
    root = Path.cwd()
    check_interpreter()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"deploy"))
    from test_counts import PREFIX, run_test
    result_stream = sys.stdout
    if args.native_case:
        if args.list or args.unittest or args.case or args.module or args.require_tests:
            parser.error("--native-case 仅用于独立子进程")
        # Only the runner writes the result. A probe printing a summary then exiting is not a pass.
        sys.stdout = sys.stderr
    if args.unittest or args.native_case:
        sys.path.insert(0, str(root))
        loader = unittest.TestLoader()
        if args.case:
            loader.testNamePatterns = ["*" + args.case + "*"]
        tests = root/"tests"
        if not args.native_case and tests.is_dir():
            for candidate in tests.rglob("test*.py"):
                directory = candidate.parent
                while directory != tests:
                    if not (directory/"__init__.py").is_file():
                        raise ValueError(f"unittest 将漏测 {candidate.relative_to(root)}，请补 __init__.py 或配置 pytest")
                    directory = directory.parent
        suite = native_suite(root, args.native_case) if args.native_case else loader.discover(args.unittest)
        if not suite.countTestCases():
            raise ValueError("未发现 unittest 用例")
        class Counted(unittest.TextTestResult):
            def __init__(self, *values, **kwargs):
                super().__init__(*values, **kwargs)
                self.passed = []

            def addSuccess(self, test):
                super().addSuccess(test)
                self.passed.append(test.id())

        result = unittest.TextTestRunner(resultclass=Counted).run(suite)
        if args.native_case and result.skipped:
            return 4
        if not result.wasSuccessful() or not result.passed:
            return 1
        result_stream.write(PREFIX + json.dumps({"passed":len(result.passed),"failed":0,"ids":result.passed,
                                              "skipped_ids":[test.id() for test, _ in result.skipped]}) + "\n")
        return 0
    if args.case and args.level != "V1":
        parser.error("--case 仅用于 V1")
    if args.level == "V1" and (not args.module or not args.case):
        parser.error("V1 需要 --module 和 --case，根模块用 .")
    work = list(jobs(root, module=args.module, level=args.level, case=args.case))
    if args.list:
        if args.level == "V2":
            missing = missing_tests(work, root, args.module)
            if missing:
                sys.stderr.write("模块缺少测试入口 " + ", ".join(missing) + "\n")
        sys.stdout.write(json.dumps(work, ensure_ascii=False, indent=2) + "\n")
        return 0
    if not work:
        if args.allow_missing:
            return 3
        raise ValueError("缺少适用验证命令，请配置项目测试入口")
    uncovered = missing_tests(work, root, args.module) if args.require_tests else []
    if uncovered and not args.allow_missing:
        raise ValueError("模块缺少测试入口 " + ", ".join(uncovered))
    total = {"passed":0, "failed":0, "ids":[], "skipped_ids":[]}
    allowed = python_settings(root).get("allow_skipped", {})
    for job in work:
        cwd = local(root, job["module"])
        cmd = job["command"]
        if cmd[:4] == [sys.executable, "-B", "-m", "pytest"]:
            issues = python_issues(cwd)
            if issues:
                raise ValueError(" | ".join(issues))
        program = binary(cmd[0], cwd)
        if not program:
            raise ValueError("缺少工具 " + cmd[0])
        sys.stdout.write(f"{job['module']} {job['kind']} {Path(program).name}\n")
        sys.stdout.flush()
        if "timeout_seconds" in job or (job["kind"] == "test" and (args.require_tests or args.level == "V1")):
            counts = run_native(cwd, job) if "timeout_seconds" in job else run_test(cwd, cmd, program)
            skipped = [job["module"] + ":" + case for case in counts.get("skipped_ids", [])]
            python_job = (cmd[:4] == [sys.executable, "-B", "-m", "pytest"]
                          or cmd[:4] == [sys.executable, "-B", str(Path(__file__).resolve()), "--unittest"])
            unexpected = sorted(set(skipped) - (set(allowed) if python_job else set()))
            if unexpected:
                raise ValueError("存在未经确认的跳过或禁用用例 " + ", ".join(unexpected))
            total["skipped_ids"].extend(skipped)
            total["passed"] += counts["passed"]
            total["ids"].extend(job["module"] + ":" + case for case in counts["ids"])
            sys.stdout.write(f"{job['module']} passed={counts['passed']}\n")
        elif subprocess.run([program, *cmd[1:]], cwd=cwd).returncode:
            return 1
    if uncovered:
        return 3
    if args.require_tests or args.level == "V1":
        if not total["passed"]:
            raise ValueError("未执行测试")
        sys.stdout.write(PREFIX + json.dumps(total) + "\n")
    return 0


def run_with_advice(argv):
    """Do not add output to protocol workers, successful runs or discovery."""
    parser, args = arguments(argv)
    worker = args.list or args.unittest is not None or args.native_case is not None
    message = ("[P0] 验收未通过，哪个条件最先失败？请选择：优先保留证据并定向复现，"
               "或暂停并核对环境与用例入口。修订后重跑原检查和完整门禁。\n")
    try:
        code = main((parser, args))
    except (ValueError, OSError, TypeError, AttributeError):
        if not worker:
            sys.stderr.write(message)
        raise
    if code and not worker:
        if code == 3:
            message = ("[P1] 缺少验证入口或覆盖，哪些模块未测？请选择：优先补测试入口，"
                       "或先标记待证并核实适用范围。重跑原检查。\n")
        sys.stderr.write(message)
    return code


if __name__ == "__main__":
    try:
        raise SystemExit(run_with_advice(sys.argv[1:]))
    except (ValueError, OSError, TypeError, AttributeError) as error:
        sys.exit(str(error))

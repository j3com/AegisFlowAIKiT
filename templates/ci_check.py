"""Verify required docs and GitHub event ranges, or install dependencies in CI."""
import argparse
import importlib.util
from importlib import metadata
import json
import tempfile
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
sys.dont_write_bytecode = True
from verify import (binary, check_interpreter, local, modules, native_file, needs_pytest,
                    python_files, python_issues, python_settings)

DOCS = ("AGENTS.md", "README.md", "TASK_INDEX.md", "TASK_CONTEXT.md", "CONTEXT.md", "ARCHITECTURE.md",
        "VERIFICATION_CHEATSHEET.md", ".agents/skills/strict-engineering/SKILL.md",
        "docs/engineering/PROFILE.md", "docs/engineering/WORKFLOW.md", "deploy/config/governance.json",
        "deploy/test_counts.py")


def validate(root, base, head):
    missing = [p for p in DOCS if not (root/p).is_file() or not (root/p).read_bytes().strip()]
    if missing:
        raise ValueError("缺少工程文档 " + ", ".join(missing))
    if not base and not head:
        return
    if not all(re.fullmatch(r"[a-fA-F0-9]{40}|[a-fA-F0-9]{64}", s or "") for s in (base, head)):
        raise ValueError("请提供完整 PR 基准与头提交")
    hook = runpy.run_path(str(root/".githooks/check.py"))
    failures = hook["check_index"](base, head)
    if failures:
        raise ValueError("\n".join(failures))
    pattern = hook["MESSAGE"]
    commits = subprocess.check_output(["git", "log", "--no-merges", "--format=%H %s", base+".."+head, "--"],
                                      encoding="utf-8", cwd=root)
    invalid = [line.split(" ", 1)[0] for line in commits.splitlines()
               if not pattern.fullmatch(line.partition(" ")[2])]
    if invalid:
        raise ValueError("提交信息不符合 Conventional Commits " + ", ".join(invalid))


def git(*args):
    return subprocess.check_output(["git", *args], encoding="utf-8").strip()


def event_range():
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


def validate_event(root):
    mode, base, head, checkout = event_range()
    summary = dict(mode=mode, base=base, head=head, checkout=checkout)
    if mode == "tag":
        return dict(summary, comparison="not-applicable", files=None, subjects=None)
    hook = runpy.run_path(str(root/".githooks/check.py"))
    if "check_changes" not in hook:
        raise ValueError("请配套升级 .githooks/check.py")
    summary["comparison"] = {"pr": "merge-base", "push": "endpoints", "create": "full-tree"}[mode]
    if mode == "push":
        summary["removed"] = int(git("rev-list", "--count", head + ".." + base, "--"))
        summary["non_fast_forward"] = summary["removed"] > 0
    failures, files = hook["check_changes"](base, head, push=mode != "pr")
    if failures:
        raise ValueError("\n".join(failures + ["文件检查失败，未检查提交标题"]))

    # Use the physical first line, as commit-msg does. %s folds the first paragraph.
    revision = base + ".." + head if base else head
    history = subprocess.check_output(
        ["git", "log", "--no-merges", "-z", "--format=%H %B", revision, "--"], encoding="utf-8")
    records = history.removesuffix("\0").split("\0") if history else []
    invalid = []
    for record in records:
        key, _, message = record.partition(" ")
        lines = message.removeprefix("\ufeff").splitlines()
        if not lines or not hook["MESSAGE"].fullmatch(lines[0]):
            invalid.append(key)
    if invalid:
        raise ValueError("提交信息不符合 Conventional Commits " + ", ".join(invalid))
    return dict(summary, files=files, subjects=len(records))


def python_plan(root):
    paths = modules(root)
    config = python_settings(root)
    commands = []
    locked = local(root, "uv.lock").is_file()
    for module in paths:
        if module != root and local(module, "uv.lock").is_file():
            raise ValueError(f"{module.relative_to(root)}/uv.lock 需要独立 CI 或统一根工作区")
        if local(module, "requirements.txt").is_file() and not locked:
            rel = (module/"requirements.txt").relative_to(root).as_posix()
            commands.append([sys.executable, "-m", "pip", "install", "-r", rel])
    if locked:
        if not local(root, "pyproject.toml").is_file():
            raise ValueError("uv.lock 缺少根 pyproject.toml")
        cmd = ["uv", "sync", "--locked", "--python", sys.executable]
        for field, option in (("groups","--group"), ("extras","--extra")):
            for name in config.get(field, []):
                cmd.extend([option, name])
        commands.append(cmd)
    elif config.get("groups") or config.get("extras"):
        raise ValueError("python.groups 与 extras 要求根 uv.lock")
    mode = "uv" if locked else ("requirements" if commands else "none")
    return {"mode":mode, "commands":commands}


def validate_tracked(root):
    if not (root/".git").exists():
        return
    tests = {f.relative_to(root).as_posix() for p in modules(root) for f in python_files(p)}
    native = python_settings(root).get("native_tests", {})
    if native:
        tests.add("scripts/verification.json")
    for key in native:
        name, _, case = key.partition(":")
        tests.add(native_file(local(root, name), case).relative_to(root).as_posix())
    if tests:
        index = subprocess.check_output(["git","ls-files","-z","--cached"],cwd=root)
        missing = sorted(tests - set(index.decode("utf-8").split("\0")))
        if missing:
            raise ValueError("发现未纳入 Git 的 Python 测试 " + ", ".join(missing))


def check_dependencies(mode, python):
    if mode == "none":
        return "not-installed"
    command = (["uv", "pip", "check", "--python", str(python)] if mode == "uv"
               else [str(python), "-I", "-m", "pip", "check"])
    result = subprocess.run(command, timeout=120, stdout=sys.stderr, stderr=sys.stderr)
    if result.returncode:
        raise ValueError(f"Python 依赖不一致或检查失败 {mode}，退出码 {result.returncode}")
    return mode


def check_python(root):
    check_interpreter()
    versions = {"python":sys.version.split()[0], "executable":sys.executable}
    for name in ("pytest", "pytest-asyncio"):
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    for module in pytest_modules(root):
        issues = python_issues(module)
        if issues:
            raise ValueError(f"{module.relative_to(root)} " + " | ".join(issues))
    mode = python_plan(root)["mode"]
    if mode != "none" and not os.getenv("AI_KIT_PYTHON_PREFIX") and sys.prefix == sys.base_prefix:
        versions["dependency_check"] = "unmanaged"
    else:
        versions["dependency_check"] = check_dependencies(mode, sys.executable)
    print(json.dumps(versions, ensure_ascii=False))


def pytest_modules(root):
    for p in modules(root):
        files = set(python_files(p))
        if (files or (p/"pytest.ini").is_file() or (p/".pytest.ini").is_file()) and needs_pytest(p, files):
            yield p


def install_python(root, plan):
    env = os.environ.copy()
    if plan["mode"] == "uv":
        target = Path(tempfile.mkdtemp(prefix="kit-uv-", dir=env["RUNNER_TEMP"])).resolve()
        if target.is_relative_to(root):
            raise ValueError("CI 临时环境须位于工作区之外")
        env["UV_PROJECT_ENVIRONMENT"] = str(target)
    for cmd in plan["commands"]:
        subprocess.run(cmd, cwd=root, env=env, check=True)
    if plan["mode"] == "uv":
        bindir = target/("Scripts" if os.name == "nt" else "bin")
        python = bindir/("python.exe" if os.name == "nt" else "python")
        if not python.is_file():
            raise ValueError("uv 未创建可用解释器")
        check_dependencies("uv", python)
        with open(env["GITHUB_PATH"], "a", encoding="utf-8") as out:
            print(bindir, file=out)
    else:
        target = Path(sys.prefix).resolve()
        mode = plan["mode"]
        if any(pytest_modules(root)) and not importlib.util.find_spec("pytest"):
            mode = "requirements"
            subprocess.run([sys.executable, "-m", "pip", "install", "pytest==8.3.5"], cwd=root, check=True)
        check_dependencies(mode, sys.executable)
    with open(env["GITHUB_ENV"], "a", encoding="utf-8") as out:
        print("AI_KIT_PYTHON_PREFIX=" + str(target), file=out)


def install(root):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("依赖安装只适用于 GitHub Actions")
    plan = python_plan(root)
    for cwd in modules(root):
        def run(*cmd):
            exe = binary(cmd[0], cwd)
            if not exe:
                raise ValueError("缺少依赖工具 " + cmd[0])
            subprocess.run([exe, *cmd[1:]], cwd=cwd, check=True)
        for wrapper in ("gradlew", "mvnw"):
            path = cwd/wrapper
            if path.is_file() and os.name != "nt" and not os.access(path, os.X_OK):
                raise ValueError(f"请将 Wrapper 可执行位提交到 Git {path.name}")
        if (cwd/"pnpm-lock.yaml").is_file():
            run("corepack", "enable")
            run("pnpm", "install", "--frozen-lockfile")
        elif (cwd/"yarn.lock").is_file():
            run("corepack", "enable")
            run("yarn", "install", "--frozen-lockfile" if not (cwd/".yarnrc.yml").exists() else "--immutable")
        elif (cwd/"package-lock.json").is_file():
            run("npm", "ci")
    install_python(root, plan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    parser.add_argument("--head")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--install", action="store_true")
    action.add_argument("--python-plan", action="store_true")
    action.add_argument("--check-python", action="store_true")
    action.add_argument("--github-event", action="store_true", help="从 GitHub 事件文件校验提交和代码范围")
    parser.add_argument("--export-risk", action="store_true", help="将已校验的事件范围传给后续门禁")
    args = parser.parse_args()
    if args.export_risk and not args.github_event:
        parser.error("--export-risk 需要 --github-event")
    if args.github_event and (args.base is not None or args.head is not None):
        parser.error("--github-event 不接受手工范围")
    try:
        if (os.getenv("GITHUB_ACTIONS") == "true" and not args.base and not args.head
                and (args.base is not None or args.head is not None)):
            raise ValueError("工作流传入空范围，请配套升级并使用 --github-event")
        validate(Path.cwd(), args.base, args.head)
        if args.python_plan:
            print(json.dumps(python_plan(Path.cwd()),ensure_ascii=False))
        else:
            summary = validate_event(Path.cwd()) if args.github_event else None
            validate_tracked(Path.cwd())
            if summary:
                if args.export_risk:
                    # Only fixed mode names and validated object IDs enter the Actions environment.
                    scope = {k: summary[k] for k in ("mode", "base", "head", "checkout")}
                    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as out:
                        print("AI_KIT_RISK_EVENT=" + json.dumps(scope, separators=(",", ":")), file=out)
                print(json.dumps(summary, ensure_ascii=False))
            if args.install:
                install(Path.cwd())
            if args.check_python:
                check_python(Path.cwd())
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))

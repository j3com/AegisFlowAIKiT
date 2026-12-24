"""Inspect configuration or prepare a local release. Never push to a remote."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from common.changelog import bump_semver, build_changelog_section
from common.environment import run
from common.file_ops import atomic, read, safe
from common.git_ops import execute, git, is_root
from common.kit import EXTRA

SEMVER = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
SKILLS = ("strict-engineering", "ui-designer", "handover", "ui-verify", *EXTRA)


def inspect_kit(report):
    from common.baseline import FILES, FOLDERS, check_distribution
    from common.environment import KIT, VERSION
    report(bool(SEMVER.fullmatch(VERSION)), "套件版本 " + VERSION)
    missing = [n for n in FILES if not safe(KIT, n).is_file()]
    missing += [n for n in FOLDERS if not safe(KIT, n).is_dir()]
    for skill in SKILLS:
        name = f"templates/skills/{skill}.md"
        if not safe(KIT, name).is_file():
            missing.append(name)
    report(not missing, "套件入口、目录和技能模板" + (" 缺失 " + ", ".join(sorted(missing)) if missing else ""))
    if is_root(KIT):
        changes = git(KIT, "--no-optional-locks", "status", "--porcelain", "--untracked-files=all",
                      "--", *sorted(FILES | FOLDERS))
        report(not changes, f"交付范围变更 {len(changes.splitlines())} 项，未判断发布授权", "WARN")
    else:
        check_distribution(KIT, VERSION)
        report(True, "发布目录与本地清单一致")


def inspect_build(settings):
    """Check declared inputs without executing build commands or collecting artifacts."""
    commands = settings.get("commands")
    if not (isinstance(commands, list) and commands and all(
            isinstance(cmd, list) and cmd and all(isinstance(arg, str) and "\0" not in arg for arg in cmd)
            and cmd[0].strip() for cmd in commands)):
        raise ValueError("正式构建需要非空命令数组和有效的程序名")
    artifacts = settings.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("正式构建需要产物清单")
    for item in artifacts:
        pattern = item.get("pattern") if isinstance(item, dict) else None
        if (not isinstance(pattern, str) or not pattern.strip() or not Path(pattern).parts
                or Path(pattern).anchor or ".." in Path(pattern).parts
                or any(c in pattern for c in ("\\", ":", "\0"))):
            raise ValueError("正式构建需要项目内的产物路径 pattern")
    if settings.get("preset") == "android":
        pin = settings.get("certificate_sha256", "")
        app = settings.get("application_id", "")
        if (not isinstance(pin, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", pin.replace(":", ""))
                or not isinstance(app, str) or not re.fullmatch(r"[A-Za-z]\w*(?:\.[A-Za-z]\w*)+", app, re.ASCII)):
            raise ValueError("正式构建 Android 预设需要有效的证书 SHA-256 和应用包名")


def inspect_registration(root, info, required):
    """Check committed trace data without importing code from the inspected repository."""
    from templates.deploy.risk import parse_trace
    name = "deploy/config/trace.json"
    path = safe(root, name)
    if not required and not path.exists():
        return
    if not path.is_file() or not info["commit"]:
        raise ValueError("缺少已提交的追溯清单")
    raw = path.read_text(encoding="utf-8-sig")
    committed = execute(["git", "show", info["commit"] + ":" + name], root)
    if committed.returncode or committed.stdout.lstrip("\ufeff") != raw:
        raise ValueError("追溯清单未提交或与提交不符")
    build = safe(root, "deploy/config/build.json")
    if not build.exists():
        if required:
            raise ValueError("发版体检需要明确的 deploy/config/build.json，请先核对正式构建配置")
        build = safe(root, "deploy/config/build.example.json")
    settings = json.loads(build.read_text(encoding="utf-8-sig"))
    if required:
        inspect_build(settings)
    versions = []
    version_file = safe(root, "VERSION")
    if version_file.is_file():
        versions.append(version_file.read_text(encoding="utf-8-sig").strip())
    package = safe(root, "package.json")
    if package.is_file():
        version = json.loads(package.read_bytes()).get("version")
        if version:
            versions.append(version)
    if required:
        if settings.get("version"):
            versions.append(settings["version"])
        tags = git(root, "tag", "--points-at", "HEAD").splitlines()
        versions.extend(t.removeprefix("v") for t in tags if SEMVER.fullmatch(t.removeprefix("v")))
        if len(set(versions)) != 1 or not SEMVER.fullmatch(versions[0]):
            raise ValueError("发版版本缺失或冲突，请核对追溯登记与版本来源")
    plan = parse_trace(raw, {"product":settings["product"], "version":versions[0] if versions else None})
    if required:
        from templates.lifecycle import gate
        gate(root, versions[0], plan["trace"])


def doctor(args):
    root, home = args.project_root, args.codex_home
    rows = []

    def report(ok, label, level="FAIL"):
        rows.append({"status": "PASS" if ok else level, "message": label})

    report(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}")
    mode = getattr(args, "mode", "all")
    if mode == "kit":
        inspect_kit(report)
    else:
        inspect_environment(args, mode, root, home, report, rows)
    counts = {s: sum(x["status"] == s for x in rows) for s in ("PASS", "WARN", "FAIL")}
    rows.append({"status": "FAIL" if counts["FAIL"] else "WARN" if counts["WARN"] else "PASS",
                 "message": "汇总 " + " ".join(f"{s}={n}" for s, n in counts.items())})
    return rows


def inspect_environment(args, mode, root, home, report, rows):
    project = mode != "global"
    web = project and (root / "package.json").is_file()
    android = project and ((root/"gradlew").exists() or (root/"gradlew.bat").exists()
                           or (root/"app/src/main/AndroidManifest.xml").is_file())
    for name in ("git", "codex", "node", "npm", "java", "adb"):
        if (not project and name != "codex") or (name == "codex" and mode in ("ci","project","release")):
            continue
        required = name == "git" or (web and name == "node") or (android and name == "java")
        path = shutil.which(name)
        if not path:
            if required or name == "codex" or (name == "npm" and web) or (name == "adb" and android):
                report(False, f"缺少 {name}", "FAIL" if required else "WARN")
            continue
        flag = {"java": "-version", "adb": "version"}.get(name, "--version")
        result = execute([path, flag], root if project else Path(__file__).resolve().parent)
        version = (result.stdout or result.stderr or "无版本输出").splitlines()[0]
        report(result.returncode == 0, f"{name} {version}", "FAIL" if required else "WARN")
    for directory, prefix in ((home, "全局"), (root, "项目")):
        if (prefix == "全局" and mode not in ("all", "global")) or (prefix == "项目" and not project):
            continue
        files = ["AGENTS.md"]
        if prefix == "项目":
            files.extend(["CONTEXT.md", "TASK_CONTEXT.md", "TASK_INDEX.md", "ARCHITECTURE.md",
                          "VERIFICATION_CHEATSHEET.md", "scripts/verify.py", "deploy/README_DEPLOY.md",
                          "deploy/release_build.py", "deploy/deploy.py", "deploy/health_check.py",
                          "deploy/delivery.py", "deploy/rollback.py", "deploy/uninstall.py",
                          "deploy/quality_gate.py", "deploy/risk.py", "scripts/ci_check.py", "deploy/acceptance.py", "deploy/config/quality.example.json"])
        if prefix == "项目" and mode != "all":
            files.extend(["ROADMAP.md", "scripts/lifecycle.py", "scripts/portfolio.py", "scripts/context_check.py", "deploy/test_counts.py", "deploy/kit_core.py"])
        for name in files:
            path = directory / name
            report(path.is_file() and bool(path.read_bytes().strip()), f"{prefix} {name}",
                   "WARN" if prefix == "全局" else "FAIL")
        if mode == "ci":
            continue
        for skill in SKILLS:
            if prefix == "项目" and skill == "ui-designer" and not (web or android or (root/"blocks").exists()):
                continue
            folder = directory / ".agents" if prefix == "项目" else directory
            file = folder / "skills" / skill / "SKILL.md"
            valid = file.is_file() and f"name: {skill}" in file.read_text(encoding="utf-8-sig")
            if not valid and prefix == "项目" and mode in ("all","release"):
                inherited = home / "skills" / skill / "SKILL.md"
                if inherited.is_file() and f"name: {skill}" in inherited.read_text(encoding="utf-8-sig"):
                    report(True, f"复用用户级技能 {skill}")
                    continue
            report(valid, f"{prefix}技能 {skill}", "WARN")
    if not project:
        return
    if web:
        report((root / "node_modules").is_dir(), "Node 依赖目录")
    if shutil.which("git") and is_root(root):
        if mode != "ci":
            hooks = git(root, "config", "--get", "core.hooksPath", allowed=(0, 1))
            directory = root / Path(hooks).expanduser()
            report(bool(hooks) and directory.is_dir(), f"Git hooks 路径 {hooks or '未配置'}")
            for name in ("pre-commit", "commit-msg", "check.py"):
                file = directory / name
                report(bool(hooks) and file.is_file() and file.stat().st_size > 0
                       and (name == "check.py" or os.access(file, os.X_OK)), f"门禁文件 {name}")
        status = git(root, "status", "--porcelain")
        report(not status, f"工作区变更 {len(status.splitlines())} 项", "WARN")
    else:
        report(False, "缺少 Git 或当前目录不是仓库根目录")
    if (root/"deploy/config/quality.example.json").is_file():
        from templates import verify
        from templates.deploy.risk import assess, readiness
        try:
            path = safe(root, "deploy/config/quality.json")
            if not path.exists():
                path = safe(root, "deploy/config/quality.example.json")
            policy = json.loads(path.read_text(encoding="utf-8-sig"))
            info = assess(root, policy, "staging", args.risk, args.base)
            if mode != "all":
                inspect_registration(root, info, mode == "release")
            stack = info["declared"]["stack"]
            template_path = Path(__file__).parent/"templates/verify.py"
            expected = template_path.read_text(encoding="utf-8").replace("__STACK__", stack).rstrip()+"\n"
            if safe(root, "scripts/verify.py").read_text(encoding="utf-8") != expected:
                info["issues"].append("验证入口与当前体检版本不一致，请核对套件版本或手改内容")
            result = readiness(root, policy, info, verify, stack)
            report(not result["issues"], "集成门禁配置 " + result["status"] + " " + info["risk"] + " " + info["mode"] + " " + info["policy_source"] + " "
                   + " | ".join(result["issues"]) + "（未执行测试或发布）", "WARN")
            rows[-1]["scope"] = info["scope"]
        except (ValueError, KeyError, TypeError, OSError, AttributeError, subprocess.SubprocessError) as error:
            report(False, f"门禁配置无法评估 {error}")


def version_tuple(version):
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise ValueError(f"版本必须为 X.Y.Z，收到 {version}")
    return tuple(map(int, version.split(".")))


def prepare(args):
    root = args.project_root
    if not is_root(root):
        raise ValueError("请在 Git 仓库根目录发版")
    head = git(root, "rev-parse", "--verify", "HEAD")
    if git(root, "diff", "--cached", "--name-only"):
        raise ValueError("暂存区有其他变更，请先处理")
    if args.tag and git(root, "status", "--porcelain"):
        raise ValueError("打标签前必须先处理工作区变更")
    tags = git(root, "tag", "--merged", "HEAD", "--sort=-version:refname").splitlines()
    tags = [t for t in tags if SEMVER.fullmatch(t.removeprefix("v"))]
    last = max(tags, key=lambda t: version_tuple(t.removeprefix("v")), default=None)
    sources, output = [], {}
    pkg = safe(root, "package.json")
    data = None
    if pkg.exists():
        data = json.loads(pkg.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("package.json 应为对象")
        if "version" in data:
            sources.append(data["version"])
    version_file = safe(root, "VERSION")
    if version_file.exists():
        sources.append(version_file.read_text(encoding="utf-8-sig").strip())
    if last:
        sources.append(last.removeprefix("v"))
    current = max(sources, key=version_tuple) if sources else "0.1.0"
    new = args.version.removeprefix("v") if args.version is not None else bump_semver(current, args.bump)
    if version_tuple(new) <= version_tuple(current) and sources:
        raise ValueError(f"目标版本必须高于 {current}")
    tag = "v" + new
    if git(root, "tag", "--list", tag, new):
        raise ValueError(f"标签 {tag} 已存在")
    log = git(root, "log", f"{last}..HEAD" if last else "HEAD", "--pretty=format:%h|%s")
    section = build_changelog_section(new, log.splitlines()).strip()
    changelog = safe(root, "CHANGELOG.md")
    old = changelog.read_text(encoding="utf-8-sig") if changelog.exists() else "# Changelog\n"
    if re.search(r"^##\s+\[?v?" + re.escape(new) + r"(?=\]|\s|$)", old, re.M):
        raise ValueError("更新日志已包含目标版本")
    pos = re.search(r"^##\s+", old, re.M)
    offset = pos.start() if pos else len(old)
    output["CHANGELOG.md"] = (old[:offset].rstrip() + "\n\n" + section + "\n\n" + old[offset:]).strip() + "\n"
    output["VERSION"] = new + "\n"
    if data is not None:
        data["version"] = new
        output["package.json"] = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        lock = safe(root, "package-lock.json")
        if lock.exists():
            obj = json.loads(lock.read_text(encoding="utf-8-sig"))
            if not isinstance(obj, dict) or not isinstance(obj.get("packages", {}), dict):
                raise ValueError("package-lock.json 结构无效")
            obj["version"] = new
            if "" in obj.get("packages", {}):
                obj["packages"][""]["version"] = new
            output["package-lock.json"] = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    if git(root, "check-ignore", "--", *output, allowed=(0, 1)):
        raise ValueError("发版文件被 Git 忽略，请先核对忽略规则")
    if git(root, "diff", "--name-only", "--", *output):
        raise ValueError("发版文件存在未提交的修改")
    return head, tag, section, {k: v.encode() for k, v in output.items()}


def release(args):
    root = args.project_root
    head, tag, section, changes = prepare(args)
    trace = safe(root, "deploy/config/trace.json")
    notice = []
    if trace.is_file():
        plan = json.loads(trace.read_text(encoding="utf-8-sig"))
        if not isinstance(plan, dict) or plan.get("version") != tag[1:]:
            message = f"请同步 deploy/config/trace.json 到 {tag[1:]}，在最终提交重新集成与审批"
            if args.tag:
                raise ValueError(message + "，本次未写入或打标")
            notice.append({"status": "WARN", "message": message})
    if args.dry_run:
        return [{"status": "PLAN", "message": section, "files": list(changes), "tag": args.tag}, *notice]
    gate = safe(root, "deploy/quality_gate.py") if args.tag else None
    if gate and not gate.is_file() and (root/".ai-kit/manifest.json").exists():
        raise ValueError("已接入项目缺少质量门禁，拒绝打标")
    original = {name: read(root / name) for name in changes}
    done, staged, commit = [], False, None
    try:
        for name, value in changes.items():
            atomic(root / name, value)
            done.append(name)
        if args.tag:
            if git(root, "rev-parse", "HEAD") != head or git(root, "diff", "--cached", "--name-only"):
                raise RuntimeError("仓库状态已变化")
            git(root, "add", "--", *changes)
            staged = True
            git(root, "commit", "--only", "-m", "chore(release): " + tag, "--", *changes)
            commit = git(root, "rev-parse", "HEAD")
            if gate.is_file():
                result = execute([sys.executable, "-B", str(gate), "--stage", "staging", "--tag-preflight"], root, timeout=7200)
                if result.returncode:
                    raise RuntimeError(f"新版本验证失败 {result.stdout[-600:]}")
                proof = json.loads(result.stdout)
                if (not isinstance(proof, dict) or proof.get("status") != "PASS"
                        or proof.get("commit") != commit or proof.get("version") != tag[1:]):
                    raise RuntimeError("新版本提交、版本或门禁记录不匹配")
            git(root, "tag", "-a", tag, "-m", f"Release {tag}", commit)
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt) as error:
        if commit:
            git(root, "update-ref", "HEAD", head, commit)
        if staged:
            git(root, "restore", "--source", head, "--staged", "--", *changes)
        changed = []
        for name in done:
            if read(root / name) == changes[name]:
                atomic(root / name, original[name])
            else:
                changed.append(name)
        if changed:
            raise RuntimeError(f"发版失败，以下文件被外部修改，已保留，请核对 {changed}。{error}") from error
        raise RuntimeError(f"发版失败，已回退本次变更。{error}") from error
    return [{"status": "PASS", "message": f"{tag} " + ("本地提交和标签已创建" if args.tag else "已写入文件，未提交或打标签")}, *notice]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="环境体检和本地发版")
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("doctor", "release"):
        sub = subs.add_parser(name)
        sub.add_argument("--project-root", type=Path, default=Path.cwd())
        sub.add_argument("--json", action="store_true")
        if name == "doctor":
            sub.add_argument("--codex-home", type=Path, default=os.getenv("CODEX_HOME") or Path.home()/".codex")
            sub.add_argument("--strict", action="store_true")
            sub.add_argument("--mode", choices=("all","kit","project","global","ci","release"),
                             default="all", help="默认兼容原综合体检，其他模式按运行场景缩小检查范围")
            sub.add_argument("--base")
            from templates.deploy.risk import LEVELS
            sub.add_argument("--risk", choices=LEVELS)
        else:
            group = sub.add_mutually_exclusive_group()
            group.add_argument("--bump", choices=("major", "minor", "patch"), default="patch")
            group.add_argument("--version")
            sub.add_argument("--tag", action="store_true")
            sub.add_argument("--dry-run", action="store_true")
    raise SystemExit(run(parser, lambda args: doctor(args) if args.command == "doctor" else release(args)))

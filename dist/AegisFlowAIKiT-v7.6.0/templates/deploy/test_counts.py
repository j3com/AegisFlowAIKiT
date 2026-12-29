"""Read evidence produced by this invocation, never an old report directory."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

PREFIX = "AI_KIT_TEST_RESULT="


def validate(result, required=(), *, show_missing=True):
    if not isinstance(result, dict) or type(result.get("passed")) is not int or result["passed"] < 1:
        raise ValueError("测试无实际通过用例，零用例或全跳过不可放行")
    if type(result.get("failed")) is not int or result["failed"] != 0:
        raise ValueError("测试失败或缺少 failed 计数")
    ids = result.get("ids", [])
    if not isinstance(ids, list) or not all(isinstance(s, str) and s.strip() for s in ids) or len(ids) > result["passed"]:
        raise ValueError("测试结果 ids 应列出实际通过的用例")
    if not isinstance(required, (list, tuple)) or not all(isinstance(s,str) and s.strip() for s in required):
        raise ValueError("required_tests 须为通过用例 ID 数组")
    skipped = result.get("skipped_ids", [])
    if not isinstance(skipped, list) or not all(isinstance(s,str) and s.strip() for s in skipped):
        raise ValueError("skipped_ids 须为非空字符串数组")
    missing = set(required) - (set(ids) - set(skipped))
    if missing:
        detail = ", ".join(sorted(missing)) if show_missing else f"{len(missing)} 项，请在受控环境核对登记与测试日志"
        raise ValueError("缺少必测用例 " + detail)
    return {"passed": result["passed"], "failed": 0, "ids": ids, "skipped_ids": skipped}


def unittest_count(stderr):
    """Count successes in the standard unittest CLI summary, excluding non-passes."""
    totals = re.findall(r"(?m)^Ran (\d+) tests? in [^\r\n]+$", stderr)
    status = re.search(r"(?m)^OK(?: \(([^()\r\n]+)\))?\s*\Z", stderr)
    if len(totals) != 1 or not status:
        raise ValueError("缺少唯一的 unittest 运行统计")
    passed = int(totals[0])
    if status[1]:
        for item in status[1].split(", "):
            count = re.fullmatch(r"(?:skipped|expected failures)=(\d+)", item)
            if not count:
                raise ValueError("无法核实 unittest 结果")
            passed -= int(count[1])
    if passed <= 0:
        raise ValueError("unittest 没有实际通过的用例，请核对目录、筛选条件和跳过项")
    if status[1] and re.search(r"skipped=[1-9]", status[1]):
        raise ValueError("unittest 专项存在跳过用例，请用默认入口逐项核实")
    return passed


def summary(text):
    lines = [line[len(PREFIX):] for line in text.splitlines() if line.startswith(PREFIX)]
    if len(lines) != 1:
        raise ValueError("测试命令必须输出唯一的 AI_KIT_TEST_RESULT 统计")
    from kit_core import unique_fields
    return validate(json.loads(lines[0], object_pairs_hook=unique_fields))


def junit(paths):
    passed = []
    skipped = []
    failed = 0
    for path in paths:
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            raise ValueError("测试 XML 无效") from exc
        for case in root.iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                failed += 1
            else:
                omit = case.find("skipped") is not None or case.get("status", "").strip().lower() in (
                    "notrun", "disabled", "skipped")
                target = skipped if omit else passed
                target.append(".".join(filter(None, [case.get("classname"), case.get("name")])))
    return validate({"passed":len(passed), "failed":failed, "ids":passed, "skipped_ids":skipped})


def console(text):
    if any(line.startswith(PREFIX) for line in text.splitlines()):
        return summary(text)
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    # Node TAP / spec, Jest, Vitest, Rust libtest and .NET.
    for pattern in (r"(?m)^[#ℹ] pass (\d+)\s*$",
                    r"(?m)^\s*Tests:\s*.*?(\d+)\s+passed\b",
                    r"(?m)^\s*Tests\s+.*?(\d+)\s+passed\b",
                    r"test result: ok\. (\d+) passed", r"\bPassed:\s*(\d+)"):
        values = re.findall(pattern, text)
        if values:
            count = sum(map(int, values))
            if re.search(r"(?m)^[#ℹ] (?:fail|cancelled) [1-9]", text):
                raise ValueError("存在失败或取消的用例")
            return validate({"passed":count, "failed":0})
    raise ValueError("无法确认实际通过数，请配置输出 AI_KIT_TEST_RESULT 的测试适配器")


def pytest_args(cmd, xml):
    options = [flag for flag in ("--strict-config", "--strict-markers") if flag not in cmd]
    return [*cmd, *options, "--junitxml=" + str(xml)]


def run_test(cwd, cmd, program):
    command = [program, *cmd[1:]]
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp)/"results.xml"
        if "pytest" in cmd:
            command = pytest_args(command, xml)
        if cmd[:2] == ["go","test"]:
            command.insert(2, "-json")
        if cmd[0].startswith("./gradlew"):
            command.append("--rerun-tasks")
        if cmd[0] == "ctest":
            command.extend(["--output-junit", str(xml)])
        start = time.time_ns()
        result = subprocess.run(command, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace")
        for line in result.stdout.splitlines():
            if not line.startswith(PREFIX):
                sys.stdout.write(line + "\n")
        sys.stderr.write(result.stderr)
        if result.returncode:
            raise ValueError("测试命令失败，退出码 " + str(result.returncode))
        from risk import interpreter_target
        if interpreter_target(cmd) == ("module", "unittest"):
            return validate({"passed": unittest_count(result.stderr), "failed": 0})
        if "pytest" in cmd:
            if not xml.is_file():
                raise ValueError("pytest 未生成本次 JUnit 报告")
            return junit([xml])
        if xml.exists():
            return junit([xml])
        if cmd[:2] == ["go","test"]:
            rows = [json.loads(s) for s in result.stdout.splitlines() if s.startswith("{")]
            ids = [r["Package"]+"."+r["Test"] for r in rows if r.get("Action") == "pass" and r.get("Test")]
            skipped = [r["Package"]+"."+r["Test"] for r in rows if r.get("Action") == "skip" and r.get("Test")]
            return validate({"passed":len(ids), "failed":0, "ids":ids, "skipped_ids":skipped})
        if cmd[0].startswith(("./gradlew", "./mvnw")) or cmd[0] == "mvn":
            folder = "test-results" if cmd[0].startswith("./gradlew") else "surefire-reports"
            return junit(p for p in cwd.rglob("TEST-*.xml") if folder in p.parts
                         and p.stat().st_mtime_ns >= start and not p.is_symlink() and p.resolve().is_relative_to(cwd))
        return console(result.stdout + "\n" + result.stderr)

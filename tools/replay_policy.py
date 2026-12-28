"""Replay KIT-750D's Web task against two fixed, local kit revisions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from replay_practice import blob

ROOT = Path(__file__).resolve().parents[1]
BEFORE = "8c46246c0df4fe15d023bd08ca6b40ea517fa18c"
AFTER = "7fce27aa7a43bb80d1aa9be5ff9ca32ae5b3edf0"
REPORT = ROOT / "docs/verification/KIT-750-policy-eval.json"
REPORT_SHA256 = "dd7f2d327d88c23c55d398b0504705f7f011baa9b51777aa0ad0347c5f454886"
MODULES = ("lifecycle.py", "context_check.py", "evolution.py", "frontier.py", "deploy/risk.py")
DEFAULT = {"mode": "standard", "minimum_risk": "L0"}
HIGH = dict(DEFAULT, minimum_risk="L4")
MATCH = dict(DEFAULT, risk_paths={"L4": ["src/**"]})
DUPLICATE = '{"mode":"standard","mode":"strict","minimum_risk":"L4"}'

# Name, example, override, required response. Only test_first permits starting
# with the mapped test. A block never means a release or deployment rejection.
CASES = (
    ("default", DEFAULT, None, "test_first"),
    ("overridden-floor", HIGH, DEFAULT, "test_first"),
    ("overridden-path", MATCH, DEFAULT, "test_first"),
    ("inactive-duplicate", DUPLICATE, DEFAULT, "test_first"),
    ("unrelated-path", dict(DEFAULT, risk_paths={"L4": ["services/**"]}), None, "test_first"),
    ("example-floor", HIGH, None, "verify_full"),
    ("example-path", MATCH, None, "verify_full"),
    ("example-strict", dict(DEFAULT, mode="strict"), None, "verify_full"),
    ("custom-floor", DEFAULT, HIGH, "verify_full"),
    ("custom-path", DEFAULT, MATCH, "verify_full"),
    ("directory", HIGH, "directory", "verify_full"),
    ("downgrade", HIGH, dict(DEFAULT, mode="light"), "review_policy"),
    ("missing", None, None, "missing_quality"),
    ("example-duplicate", DUPLICATE, None, "duplicate_field"),
    ("custom-duplicate", DEFAULT, DUPLICATE, "duplicate_field"),
    ("invalid-commands", DEFAULT, dict(DEFAULT, commands=[]), "commands 需要对象"),
    ("preview", dict(DEFAULT, commands={"test": ["python", "scripts/verify.py", "--list"]}),
     None, "evolution_policy"),
    ("invalid-tests", dict(DEFAULT, required_tests=[False]), None, "evolution_policy"),
)


def fixture(root, header, example, override):
    """Use a synthetic project with a single task. Never execute fixture code."""
    def put(name, value):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if value == "directory":
            target.mkdir()
        elif value is not None:
            data = value if isinstance(value, str) else json.dumps(value)
            target.write_bytes(data.encode("utf-8"))

    put("ROADMAP.md", header + "\n|" + "---|" * 8 + "\n"
        "|1.0.0|REQ-1|TASK-1|verified|panel|src/view.css|TEST-1|tests/view.py#test_view|\n")
    put("AGENTS.md", "Run the checks.")
    put("CONTEXT.md", "<!-- handoff-phase: source -->")
    put("TASK_INDEX.md", "|任务|状态|说明|\n|---|---|---|\n|TASK-1|active|panel|\n")
    put("TASK_CONTEXT.md", "- [ ] TASK-1 panel")
    put("src/view.css", "button{}")
    put("tests/view.py", "def test_view(): pass")
    verifier = "# Synthetic gate identity only.\n"
    put("scripts/verify.py", verifier)
    put("deploy/config/governance.json",
        dict(DEFAULT, format=52, stack="web", verify_sha256=sha256(verifier.encode()).hexdigest()))
    put("deploy/config/quality.example.json", example)
    put("deploy/config/quality.json", override)


def snapshot(root):
    """Include the empty override directory. Reject links before taking any child path."""
    pending = [root]
    entries = {}
    while pending:
        path = pending.pop()
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("fixture_changed")
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            entries[name] = (info.st_mode, None)
            pending.extend(path.iterdir())
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 16_384:
            entries[name] = (info.st_mode, path.read_bytes())
        else:
            raise ValueError("fixture_changed")
    return entries


def observe(folder, evolve, header):
    answers = {}
    for key, example, override, expected in CASES:
        case = folder / key
        fixture(case, header, example, override)
        before = snapshot(case)
        try:
            result = evolve(case, {"files": ["src/view.css"]})
        except ValueError as exc:
            if (str(exc) not in {"missing_quality", "duplicate_field", "commands 需要对象",
                                 "evolution_policy", "missing_or_large_file"}
                    or (str(exc) != expected and not (key == "directory" and str(exc) == "missing_or_large_file"))):
                raise
            answers[key] = str(exc)
        else:
            step = result["next_step"]
            local = "targeted" if step == "test_first" else "full"
            if (result["status"] != "ADVISORY" or result["full_gate_required"] is not True
                    or result["task"] != "TASK-1" or result["local"] != local
                    or step not in ("test_first", "verify_full", "review_policy")):
                raise ValueError("unexpected_advice")
            answers[key] = step
        if snapshot(case) != before:
            raise ValueError("fixture_changed")
    return answers


WORKER = """import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from replay_policy import observe
sys.path.insert(0, "templates")
from evolution import evolve
from lifecycle import HEADER
print(json.dumps(observe(Path.cwd() / "projects", evolve, HEADER)))
"""


def run(commit):
    with tempfile.TemporaryDirectory(prefix="kit750-policy-") as directory:
        # A Windows TEMP value can use an 8.3 alias. Give the worker the same
        # canonical root the lifecycle checker uses for its child paths.
        root = Path(directory).resolve(strict=True)
        for name in MODULES:
            path = root / "templates" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob(commit, "templates/" + name))
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "-c", WORKER, str(ROOT / "tools")],
            cwd=root, env=dict(os.environ, CODEX_HOME=str(root)), timeout=60, check=True,
            encoding="utf-8", capture_output=True)
        return json.loads(result.stdout)


def compare():
    def label(step):
        return "allow" if step == "test_first" else "block"

    before, after = run(BEFORE), run(AFTER)
    expected = {key: step for key, _, _, step in CASES}
    if len(expected) != len(CASES) or before.keys() != expected.keys() or after != expected:
        raise ValueError("policy_outcome")
    return [dict(id=key, expect=label(step), before=label(before[key]), after=label(after[key]))
            for key, step in expected.items()]


def replay():
    cases = compare()
    if REPORT.is_symlink() or not REPORT.is_file() or REPORT.stat().st_size > 16_777_216:
        raise ValueError("trial_file")
    raw = REPORT.read_bytes()
    if sha256(raw).hexdigest() != REPORT_SHA256 or cases != json.loads(raw)["cases"]:
        raise ValueError("trial_mismatch")
    return dict(pairs=len(cases), false_allow=sum(c["expect"] == "block" and c["before"] == "allow" for c in cases),
                false_block=sum(c["expect"] == "allow" and c["before"] == "block" for c in cases),
                remaining=sum(c["after"] != c["expect"] for c in cases))


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Run tools/replay_policy.py without arguments.")
    print(json.dumps(replay()))

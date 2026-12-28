"""Reproduce the fixed KIT-750 comparison from local Git objects, without network."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BEFORE = "847fa4962870d8a1d342946b3f98a150ab0e8adf"
AFTER = "9b0245e28407cf439ff33be564393089c4f57caf"
REPORT = "docs/verification/KIT-750-eval.json"
MODULES = ("acceptance.py", "kit_core.py", "quality_gate.py", "risk.py")


def blob(commit, path):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "cat-file", "blob", commit + ":" + path],
        cwd=ROOT, timeout=30, env=dict(os.environ, GIT_ALLOW_PROTOCOL="file", GIT_NO_LAZY_FETCH="1"))


def samples():
    # Extract literals only. Never run the test string or load commands from a receipt.
    tree = ast.parse(blob(AFTER, "tests/test_validation.py"))
    method, = (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
               and node.name == "test_signoff_rate_counts")
    probe = ast.parse(ast.literal_eval(method.body[0].value.args[0]))
    groups = {node.targets[0].id: ast.literal_eval(node.value) for node in probe.body
              if isinstance(node, ast.Assign) and node.targets[0].id in ("reject", "accept")}
    return [(f"{group}-{index:02}", expected, text)
            for group, expected in (("reject", "block"), ("accept", "allow"))
            for index, text in enumerate(groups[group], 1)]


def observe(texts):
    from acceptance import validate_results
    results = []
    for text in texts:
        record = dict(accepted_by="lab", date="2026-12-18",
                      results={"A": dict(status="PASS", evidence="LAB-1"),
                               "B": dict(status="PASS", evidence=text)})
        try:
            if validate_results(record, {"A", "B"}) is not True:
                raise RuntimeError("unexpected_result")
        except ValueError as exc:
            if str(exc) != "通过结论与证据冲突 B":
                raise
            results.append("block")
        else:
            results.append("allow")
    return results


WORKER = """import json, sys
sys.path.insert(0, sys.argv[1])
from replay_practice import observe
sys.path.insert(0, '.')
print(json.dumps(observe(json.load(sys.stdin))))
"""


def run(commit, rows):
    # Both historical module sets come from fixed commits in this trusted kit.
    with tempfile.TemporaryDirectory(prefix="kit750-replay-") as directory:
        for name in MODULES:
            (Path(directory) / name).write_bytes(blob(commit, "templates/deploy/" + name))
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "-c", WORKER, str(ROOT / "tools")],
            input=json.dumps([r[2] for r in rows]), cwd=directory, timeout=30,
            env=dict(os.environ, CODEX_HOME=directory), capture_output=True, check=True, encoding="utf8")
        return json.loads(result.stdout)


def replay():
    rows = samples()
    before = run(BEFORE, rows)
    after = run(AFTER, rows)
    cases = [dict(id=key, expect=expected, before=old, after=new)
             for (key, expected, _), old, new in zip(rows, before, after, strict=True)]
    reference = blob(AFTER, REPORT)
    if (ROOT / REPORT).read_bytes() != reference or cases != json.loads(reference)["cases"]:
        raise ValueError("trial_mismatch")
    def errors(outcome):
        return sum(c["expect"] == outcome and c["before"] != outcome for c in cases)
    return dict(pairs=len(cases), false_allow=errors("block"), false_block=errors("allow"),
                remaining=sum(c["expect"] != c["after"] for c in cases))


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Run tools/replay_practice.py without arguments.")
    print(json.dumps(replay()))

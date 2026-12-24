"""Read the Git index. Keep CLI output and diagnostics distinct from debug leftovers."""
import ast
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tokenize

MESSAGE = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([^)]+\))?!?: \S.{2,}$")
SUFFIXES = {".vue", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".py", ".kt", ".java", ".c", ".h", ".cpp", ".rs", ".go"}
COMMENT = re.compile(r"\bTODO\b")
FRAGMENTS = re.compile(r"""//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`""", re.S)
DEBUG = re.compile(r"\b(?:console\.log|println|print)\s*\(")


def findings(name, text):
    path = Path(name)
    output_allowed = (bool(set(path.parts) & {"tests", "test", "cli", "diagnostics", "scripts", "tools", "androidTest"})
                      or path.stem.startswith("test_") or path.stem.endswith(("Test", "_test"))
                      or path.stem in ("cli", "__main__"))
    if path.suffix.lower() == ".py":
        tree = ast.parse(text, filename=name)
        main_calls = set()
        for node in tree.body:
            if isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'":
                main_calls.update(ast.walk(node))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = ast.unparse(node.func)
                if func in ("pdb.set_trace", "breakpoint") or (func == "print" and not output_allowed
                        and node not in main_calls):
                    yield node.lineno
        for item in tokenize.generate_tokens(io.StringIO(text).readline):
            if item.type == tokenize.COMMENT and COMMENT.search(item.string):
                yield item.start[0]
    else:
        matches = list(FRAGMENTS.finditer(text))
        for match in matches:
            if match.group().startswith("/") and COMMENT.search(match.group()):
                yield text.count("\n", 0, match.start()) + 1
        if not output_allowed:
            code = FRAGMENTS.sub(lambda m: " " + "\n" * m.group().count("\n"), text)
            for match in DEBUG.finditer(code):
                yield code.count("\n", 0, match.start()) + 1


def check_index(base=None, head=None):
    return check_changes(base, head)[0]


def check_changes(base, head, *, push=False):
    if push and base is None:
        names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "-z", head, "--"])
    else:
        target = [base, head] if push else ([base + "..." + head] if base else ["--cached"])
        names = subprocess.check_output(["git", "diff", *target, "--diff-filter=ACMRT", "--name-only", "-z", "--"])
    failures = []
    scanned = 0
    for raw in names.split(b"\0"):
        name = os.fsdecode(raw)
        if not name or Path(name).suffix.lower() not in SUFFIXES:
            continue
        data = subprocess.check_output(["git", "show", (head or "") + ":" + name])
        if b"\0" in data:
            continue
        scanned += 1
        for num in sorted(set(findings(name, data.decode("utf-8-sig")))):
            failures.append(f"{name}:{num} 请检查调试输出或未完成标记")
    return failures, scanned


if __name__ == "__main__":
    if sys.argv[1] == "commit-msg":
        lines = Path(sys.argv[2]).read_text(encoding="utf-8-sig").splitlines()
        errors = [] if lines and MESSAGE.fullmatch(lines[0]) else ["提交信息示例 feat(ui): add dashboard"]
    else:
        errors = check_index()
    if errors:
        sys.exit("\n".join(errors))

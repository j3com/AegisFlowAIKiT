"""Verify a proposed or actual two-parent merge in a disposable local clone."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from templates.lifecycle import gate, load, need, text
from templates.portfolio import trace

TASK_ID = re.compile(r"\b(?:REQ|KIT|TASK|TEST)-[A-Za-z0-9._-]+")


def git(root, *args, message=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_AUTHOR_NAME="Merge preview", GIT_COMMITTER_NAME="Merge preview",
               GIT_AUTHOR_EMAIL="preview@example.invalid", GIT_COMMITTER_EMAIL="preview@example.invalid")
    p = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, *args], cwd=root,
                       env=env, input=(message or "").encode(), capture_output=True, timeout=90)
    need(p.returncode == 0, "git_" + args[0])
    return p.stdout.decode("utf8").removesuffix("\n")


def validate_message(task, title, body):
    need(TASK_ID.fullmatch(task), "task_format")
    need(title.splitlines() == [title] and title == title.strip()
         and re.match(r"[\w-]+(?:\([^)]+\))?!?: \S", title), "title_format")
    need(body == body.strip() and "\r" not in body, "body_format")
    message = title + ("\n\n" + body if body else "")
    need(task in TASK_ID.findall(title), "missing_task")
    return message


def verify(root, *, base, head, tree, task, title, body, source, actual=None):
    message = validate_message(task, title, body)
    ids = [base, head, tree] + ([actual] if actual is not None else [])
    need(all(re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", s) for s in ids), "full_ids_required")
    need(Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root, "git_root")
    need(git(root, "rev-parse", "--is-shallow-repository") == "false", "shallow_history")
    with tempfile.TemporaryDirectory(prefix="kit-merge-") as tmp:
        clone = Path(tmp).resolve() / "repo"
        git(root, "clone", "--shared", "--no-checkout", "--quiet", "-c", "core.autocrlf=false",
            str(root), str(clone))
        for oid in [base, head] + ([actual] if actual else []):
            need(git(clone, "cat-file", "-t", oid) == "commit" and
                 git(clone, "rev-parse", "--verify", oid) == oid, "not_commit")
        need(base != head and git(clone, "merge-base", base, head) == base, "update_branch")
        # Only accept a branch containing the entire target. Its tree is then deterministic.
        need(git(clone, "rev-parse", head + "^{tree}") == tree, "head_tree")
        revision = actual or git(clone, "commit-tree", tree, "-p", base, "-p", head,
                                 "-F", "-", message=message + "\n")
        need(git(clone, "show", "-s", "--format=%P", revision) == base + " " + head, "merge_parents")
        need(git(clone, "rev-parse", revision + "^{tree}") == tree, "merge_tree")
        need(git(clone, "cat-file", "commit", revision).partition("\n\n")[2] == message, "merge_message")
        git(clone, "checkout", "--quiet", "--detach", revision)
        need(git(clone, "rev-parse", "HEAD") == revision, "checkout_revision")
        data = load(clone, source)
        need(data.get("check") is True and data.get("vcs") == "git"
             and data.get("base") == base, "strict_range_required")
        version = text(clone, "VERSION").strip()
        need(data.get("version") == version, "trace_version")
        gate(clone, version)
        result = trace(clone, data)
        need(result["status"] == "PASS" and not result["dirty_inputs"], "trace_failed")
        return dict(status="PASS", mode="actual" if actual else "preview", revision=revision,
                    base=base, head=head, tree=tree, task=task, version=version,
                    routes=len(result["matrix"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("base", "head", "tree", "task", "title", "source"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--body", default="")
    parser.add_argument("--actual", help="Full merge commit from the target branch. Omit only for preview.")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(ROOT, **vars(args))))
        return 0
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps(dict(status="FAIL", reason=str(exc) if type(exc) is ValueError
                              else type(exc).__name__)))
        return 1


if __name__ == "__main__":
    sys.exit(main())

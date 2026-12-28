"""Replay the kit's two reviewed experiments on trusted local HEAD. No remote or release."""
import sys

# Do not let a local tools/json.py etc. shadow the standard library on direct invocation.
if __name__ == "__main__" and not getattr(sys.flags, "safe_path", sys.flags.isolated):
    del sys.path[:1]

import json
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
# Only the fixed kit experiments may be executed. Never run a command from a decision.
SCOPES = {"TEST-108": "templates/deploy/acceptance.py", "TEST-115": "tools/replay_policy.py"}
ACTIONS = ("resolve", "recheck", "regress", "evaluate", "withdrawn", "consult")
SCOPE = (".", ":(exclude,icase)*.zip")


class CheckError(ValueError):
    """Only fixed diagnostic codes from this module may be shown."""


def require(condition, reason):
    if not condition:
        raise CheckError(reason)


def compare(cases, before, current):
    require(len(cases) == len(before) == len(current) and len({c["id"] for c in cases}) == len(cases),
            "sample_count")
    expected = [c["expect"] for c in cases]
    require(set(expected) == {"allow", "block"} and all(a in ("allow", "block") for a in current),
            "outcome")
    require([c["after"] for c in cases] == expected and [c["before"] for c in cases] == before,
            "historical_result")

    def errors(values):
        return dict(false_allow=sum(a == "allow" and b == "block" for a, b in zip(values, expected)),
                    false_block=sum(a == "block" and b == "allow" for a, b in zip(values, expected)))

    return dict(pairs=len(cases), before=errors(before), current=errors(current))


def observe_current():
    """Run the checked-out policy, counting known rejections even on the wrong case."""
    import replay_policy as policy
    from templates import evolution, lifecycle as lc

    known = {"missing_quality", "duplicate_field", "commands 需要对象",
             "evolution_policy", "missing_or_large_file"}
    answers = {}
    with tempfile.TemporaryDirectory(prefix="kit-policy-current-") as directory:
        root = Path(directory).resolve(strict=True)
        for key, example, override, _ in policy.CASES:
            case = root / key
            policy.fixture(case, lc.HEADER, example, override)
            before = policy.snapshot(case)
            try:
                result = evolution.evolve(case, {"files": ["src/view.css"]})
            except ValueError as exc:
                if str(exc) not in known:
                    raise
                step = str(exc)
            else:
                step = result["next_step"]
                require(step in ("test_first", "verify_full", "review_policy")
                        and result["status"] == "ADVISORY" and result["full_gate_required"] is True
                        and result["task"] == "TASK-1"
                        and result["local"] == ("targeted" if step == "test_first" else "full"),
                        "unexpected_advice")
            require(policy.snapshot(case) == before, "fixture_changed")
            answers[key] = step
    return answers


def policy_results():
    import replay_policy as policy
    from templates import lifecycle as lc

    raw = lc.raw(ROOT, policy.REPORT.relative_to(ROOT).as_posix())
    require(lc.sha(raw) == policy.REPORT_SHA256, "historical_policy")
    cases = json.loads(raw, object_pairs_hook=lc.unique)["cases"]
    target = {key: step for key, _, _, step in policy.CASES}
    require(len(target) == len(policy.CASES) == 18, "policy_count")
    before, current = policy.run(policy.BEFORE), observe_current()
    require(before.keys() == current.keys() == target.keys(), "policy_ids")

    def labels(data):
        return ["allow" if data[k] == "test_first" else "block" for k in target]

    require([r["id"] for r in cases] == list(target) and [r["expect"] for r in cases] == labels(target),
            "policy_samples")
    # Two distinct destinations can both mean "block". Check the exact response too.
    return cases, labels(before), labels(current), sum(current[k] != target[k] for k in target)


def signoff_results(revision):
    import replay_practice as signoff
    from templates import lifecycle as lc

    cases = json.loads(signoff.blob(signoff.AFTER, signoff.REPORT), object_pairs_hook=lc.unique)["cases"]
    sample = signoff.samples()
    require(len(sample) == 85 and [(r["id"], r["expect"]) for r in cases] ==
            [(name, label) for name, label, _ in sample], "signoff_samples")
    before, current = signoff.run(signoff.BEFORE, sample), signoff.run(revision, sample)
    differences = sum(label != row["expect"] for row, label in zip(cases, current, strict=True))
    return cases, before, current, differences


def practice(root, test, cases):
    from templates import evolution, lifecycle as lc

    offset = 0
    while True:
        page = evolution.evolve(root, dict(files=[SCOPES[test]], limit=30, offset=offset))
        require(page["status"] == "ADVISORY" and page["full_gate_required"] is True, "gate_required")
        signal = next((s for s in page["signals"] if s["test"] == test), None)
        if signal is not None:
            break
        following = page["next_offset"]
        require(type(following) is int and following > offset, "missing_practice")
        offset = following
    action = signal["action"]
    require(action in ACTIONS, "advice")
    if action == "consult":
        # evolve verified the chain. Match the precise evaluation behind this advice.
        ledger = lc.load(root, "EVOLUTION.json")
        ref, = (r for r in ledger if r["sha256"] == signal["previous"])
        entry = evolution.parse(evolution.evidence(root, ref))
        require(entry["test"] == test and entry["action"] == "adopt", "decision")
        trial = evolution.parse(evolution.evidence(root, entry["evaluation"]))
        require(trial["cases"] == cases, "reviewed_samples")
    return action


def passed(item):
    return item["action"] == "consult" and not item["outcome_differences"] and not any(item["current"].values())


def evaluate(revision):
    checks = {}
    for test, results in (("TEST-108", signoff_results(revision)), ("TEST-115", policy_results())):
        cases, before, current, differences = results
        item = compare(cases, before, current)
        item.update(outcome_differences=differences, action=practice(ROOT, test, cases))
        checks[test] = item
    return dict(revision=revision, checks=checks)


def isolated_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL="file", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
               GIT_NO_REPLACE_OBJECTS="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return env


def git(root, *args):
    # Preflight cannot import merge_guard or any other code from a dirty tree.
    command = ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false", *args]
    proc = subprocess.run(command, cwd=root, env=isolated_env(), capture_output=True,
                          timeout=90, check=True)
    return proc.stdout.decode("utf8").removesuffix("\n")


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "incomplete_replay")
    return data


def clean_head(root):
    require(Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root, "git_root")
    require(git(root, "rev-parse", "--is-shallow-repository") == "false", "shallow_history")
    require(not git(root, "--no-optional-locks", "status", "--porcelain", "--untracked-files=all", "--", *SCOPE),
            "dirty_source")
    return git(root, "rev-parse", "--verify", "HEAD")


WORKER = """import json, sys
sys.path[:0] = ["tools", "."]
from replay_current import evaluate
print(json.dumps(evaluate(sys.argv[1])))
"""


def inspect_head(revision):
    # Use committed LF originals, independent of ignored files and local settings.
    with tempfile.TemporaryDirectory(prefix="kit-practices-") as directory:
        root = Path(directory).resolve()/"repo"
        git(ROOT, "clone", "--shared", "--quiet", "--no-checkout", "-c", "core.autocrlf=false",
            str(ROOT), str(root))
        git(root, "checkout", "--quiet", revision, "--", *SCOPE)
        require(git(root, "rev-parse", "--verify", "HEAD") == revision, "revision_changed")
        env = dict(isolated_env(), CODEX_HOME=directory)
        proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", WORKER, revision],
                              env=env, cwd=root, capture_output=True, timeout=180, check=True)
        return json.loads(proc.stdout, object_pairs_hook=unique)


def validate_item(test, item):
    # Fixed positive/negative populations and reviewed historical observations.
    if test == "TEST-108":
        blocked, allowed, history = 47, 38, dict(false_allow=25, false_block=20)
    else:
        blocked, allowed, history = 13, 5, dict(false_allow=9, false_block=0)
    require(set(item) == {"pairs", "before", "current", "outcome_differences", "action"}
            and item["action"] in ACTIONS and type(item["pairs"]) is int
            and item["pairs"] == blocked + allowed, "incomplete_replay")
    for counts in (item["before"], item["current"]):
        require(set(counts) == {"false_allow", "false_block"}
                and all(type(n) is int and n >= 0 for n in counts.values())
                and counts["false_allow"] <= blocked and counts["false_block"] <= allowed,
                "invalid_counts")
    require(item["before"] == history, "historical_result")
    differences = item["outcome_differences"]
    errors = sum(item["current"].values())
    # Only policy cases that must block can have more than one blocking destination.
    maximum = errors if test == "TEST-108" else blocked + item["current"]["false_block"]
    require(type(differences) is int and errors <= differences <= maximum, "invalid_counts")


def check():
    revision = clean_head(ROOT)
    data = inspect_head(revision)
    require(clean_head(ROOT) == revision and data["revision"] == revision, "revision_changed")
    require(set(data) == {"revision", "checks"}, "incomplete_replay")
    checks = data["checks"]
    require(set(checks) == set(SCOPES), "incomplete_replay")
    for test in SCOPES:
        validate_item(test, checks[test])
    ok = all(passed(item) for item in checks.values())
    return dict(status="PASS" if ok else "FAIL", revision=revision, checks=checks, full_gate_required=True)


def main(args):
    try:
        require(not args, "no_arguments_expected")
        data = check()
    except CheckError as error:
        data = dict(status="FAIL", reason=str(error))
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RuntimeError, subprocess.SubprocessError):
        data = dict(status="FAIL", reason="replay_unavailable")
    print(json.dumps(data, separators=(",", ":")))
    return int(data["status"] != "PASS")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

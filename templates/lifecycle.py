"""Roadmap, compact handoff and evidence checks. No shell, writes or AI calls."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import unicodedata


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def path_parts(name):
    parts = name.split("/")
    need(not any(x.casefold() in ("", ".", "..", ".git", ".svn") or x.endswith((" ", "."))
                 or not x.isprintable() or "\\" in x or ":" in x or x.lower().endswith(".zip")
                 for x in parts), "unsafe_path")
    return parts


def path(root, name):
    p = root
    for part in path_parts(name):
        p = p / part
        need(not p.is_symlink() and not (p.exists() and
             getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT), "link")
    need(p.resolve().is_relative_to(root), "outside")
    return p


def raw(root, name):
    p = path(root, name)
    need(p.is_file() and 0 < p.stat().st_size <= 16_777_216, "missing_or_large_file")
    return p.read_bytes()


def text(root, name):
    return raw(root, name).decode("utf-8-sig").replace("\r\n", "\n")


def unique(pairs):
    need(len(dict(pairs)) == len(pairs), "duplicate_field")
    return dict(pairs)


def load(root, name):
    return json.loads(text(root, name), object_pairs_hook=unique)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def proof(root, item):
    data = raw(root, item["file"])
    need(data.strip() and sha(data) == item["sha256"], "evidence_drift")
    return data


def version(v):
    need(re.fullmatch(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", v, re.ASCII), "invalid_version")
    return tuple(map(int, v.split(".")))


HEADER = "|版本|需求|任务|状态|验收条件|实现|测试|用例文件#标识|"


# Dots separate nonempty segments. A single sentence-ending period is punctuation.
ROUTE_ID = re.compile(r"(?<![\w.-])(?:REQ|KIT|TASK|TEST)-[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"
                      r"(?![\w-]|\.[\w.-])")


def has_case(read, implementation, case):
    source, _, marker = case.partition("#")
    return bool(marker and read(implementation).strip() and
                re.search(r"(?<!\w)"+re.escape(marker)+r"(?!\w)", read(source)))


def roadmap(root, release=None, trace=None, files=None, verify=True, document=None):
    def read(name):
        path(root, name)
        if files is None:
            return text(root, name)
        need(name in files, "unpublished_path")
        return files[name][0].decode("utf-8-sig")

    lines = (read("ROADMAP.md") if document is None else document).splitlines()
    need(lines.count(HEADER) == 1, "roadmap_header")
    table = lines[lines.index(HEADER)+1:]
    need(table and table[0] == "|---"*8+"|", "roadmap_separator")
    rows = {}
    for number, line in enumerate(table[1:], 1):
        if not line.strip():
            continue
        need(line.startswith("|") and line.endswith("|") and line.count("|") == 9,
             "roadmap_columns_"+str(number))
        v, req, task, status, ac, impl, test, case = (s.strip() for s in line[1:-1].split("|"))
        version(v)
        need(req.startswith("REQ-") and task.startswith(("TASK-", "KIT-")) and test.startswith("TEST-")
             and all(ROUTE_ID.fullmatch(token) for token in (req, task, test)) and test not in rows and ac
             and status in ("planned", "active", "blocked", "verified"), "roadmap_row_"+str(number))
        if verify and status == "verified":
            need(has_case(read, impl, case), "missing_case_"+test)
        if release and version(v) <= version(release):
            need(status == "verified", "outstanding_"+test)
        rows[test] = dict(version=v, requirement=req, task=task, status=status,
                          acceptance=ac, implementation=impl, case=case)
    if release is not None:
        version(release)
        target = {(r["requirement"], r["task"], k, r["acceptance"]) for k, r in rows.items() if r["version"] == release}
        need(target, "empty_release")
        if trace is not None:
            need(len(trace) == len(target) and target == {(r["requirement"], r["task"], r["test"], r["acceptance"]) for r in trace},
                 "roadmap_trace_mismatch")
    return rows


NEGATIVE_RESULT = re.compile(
    r"\b(?:fail(?:ed|ure)?|error|skip(?:ped)?|not[ _-]+(?:ok|pass(?:ed)?|run)|no[ _-]+pass)\b", re.I)


def passed_case(report, marker):
    """Require a definite verdict on every line that names this case."""
    if not marker:
        return False
    # Only the independently reviewed KIT-701 report used inline coverage notes.
    # This permits its original wording, never a new or edited free-form verdict.
    legacy = sha(report) == "6682e29c814b2fe5220ad72d26efbeaede8d44a85903c79b1076080c5fdc52cf"
    name = re.escape(marker)
    mentions = re.compile(r"(?<![A-Za-z0-9_])" + name + r"(?![A-Za-z0-9_])")
    receipt = re.compile(r"(?:- +)?" + name + r"[ \t]+(?:PASS|ok)")
    unittest_ok = re.compile(name + r" \((?:\w+\.)*" + name + r"\) \.\.\. ok")
    found = False
    for line in report.decode("utf-8-sig").splitlines():
        if not mentions.search(line):
            continue
        value = line.strip()
        if legacy:
            value = value.partition("，")[0]
        if not (receipt.fullmatch(value) or unittest_ok.fullmatch(value)):
            return False
        found = True
    return found


# Account identifiers are labels. Authenticating people remains the reviewer's job.
# A few invisible fillers and variation selectors have Unicode letter/mark types.
HIDDEN_LABEL = re.compile(r"[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164"
                          r"\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")


def actor_keys(value):
    """Return canonical party IDs or an empty set for an invalid declaration."""
    if not isinstance(value, str) or HIDDEN_LABEL.search(value):
        return set()
    normalized = unicodedata.normalize("NFKC", value)
    if HIDDEN_LABEL.search(normalized) or any(unicodedata.category(c)[0] == "C" or
                                              unicodedata.category(c) in ("Zl", "Zp") for c in normalized):
        return set()
    # Existing joint reviews use a spaced '+'. Keep mail aliases such as qa+lab intact.
    label = " ".join(normalized.split())
    parts = [part.strip() for part in re.split(r"(?<!\S)\+(?!\S)", label)]
    # A mark such as U+0345 can turn into a letter during case folding.
    if any(not any(c.isalnum() for c in part) or re.search(r"(?<!\S)\+|\+(?!\S)", part) for part in parts):
        return set()
    keys = {unicodedata.normalize("NFC", part.casefold()) for part in parts}
    return keys if len(keys) == len(parts) else set()


def independent_review(owner, reviewer):
    authors, reviewers = actor_keys(owner), actor_keys(reviewer)
    return bool(authors and reviewers and authors.isdisjoint(reviewers))


def run_identity(data):
    if "run_id" in data:
        value = data["run_id"]
        need(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value), "run_id")
        return value


def lessons(root, rows, release=None, *, expect_feedback_sha256=None):
    name = "IMPROVEMENTS.json"
    if expect_feedback_sha256 is not None:
        need(re.fullmatch(r"[0-9a-f]{64}", expect_feedback_sha256), "invalid_feedback_digest")
        need(path(root, name).is_file(), "missing_feedback")
        # Parse exactly the bytes checked against the independently supplied digest.
        data = raw(root, name)
        need(sha(data) == expect_feedback_sha256, "feedback_digest_mismatch")
        records = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
    else:
        records = load(root, name) if path(root, name).exists() else []
    need(isinstance(records, list), "feedback_format")
    result, runs = {}, set()
    for item in records:
        key, test = item["id"], item["test"]
        need(re.fullmatch(r"FIX-[\w-]+(?:\.[\w-]+)*", key) and key not in result and test in rows
             and item["symptom"].strip() and actor_keys(item["owner"]), "feedback_identity")
        row = rows[test]
        state = item["state"]
        need(state in ("open", "review", "closed"), "feedback_state")
        run = run_identity(item)
        if run:
            need((test, run) not in runs, "run_conflict")
            runs.add((test, run))
        if "recurrence_of" in item:
            prior = result.get(item["recurrence_of"])
            need(run and prior and prior["test"] == test and prior["state"] == "closed", "recurrence")
        before = proof(root, item["before"])
        if state != "open":
            after = proof(root, item["after"])
            marker = row["case"].partition("#")[2]
            need(before != after and item["cause"].strip() and item["prevention"].strip()
                 and item["rollback"].strip() and item["result"] == "PASS"
                 and passed_case(after, marker),
                 "feedback_regression")
        if state == "closed":
            need(independent_review(item["owner"], item["reviewer"])
                 and row["status"] == "verified", "feedback_review")
            proof(root, item["review"])
        elif release:
            need(version(row["version"]) > version(release), "unresolved_feedback")
        result[key] = dict(test=test, task=row["task"], state=state,
                           hint=item["prevention"] if state == "closed" else item["symptom"])
    return result


def gate(root, release=None, trace=None, *, expect_feedback_sha256=None):
    rows = roadmap(root, release, trace)
    if release and path(root, "LIFECYCLE.json").exists():
        history = load(root, "LIFECYCLE.json")
        need(history["version"] == release, "release_history_version")
        report = state(root, rows, history, expect_feedback_sha256=expect_feedback_sha256)
        need(not report["risks"] and report["phase"] not in ("source", "retire"), "release_history")
    return dict(items=len(rows), pending=[k for k, r in rows.items() if r["status"] != "verified"],
                lessons=lessons(root, rows, release, expect_feedback_sha256=expect_feedback_sha256))


def brief(root, task, budget, since):
    need(512 <= budget <= 12000, "budget_range")
    docs = {n: text(root, n+".md") for n in ("AGENTS", "CONTEXT", "TASK_CONTEXT", "TASK_INDEX", "ROADMAP")}
    if path(root, "ARCHITECTURE.md").exists():
        docs["ARCHITECTURE"] = text(root, "ARCHITECTURE.md")
    if __package__:
        from . import context_check as context
    else:
        import context_check as context
    need(hasattr(context, "index_cells"), "handoff_upgrade_required")
    current = context.outside_fences(docs["TASK_CONTEXT"])
    focus = re.findall(r"(?m)^\s*[-*] \[ \][ \t]+(.+)$", current)
    need(len(focus) == 1, "focus_count")
    active = context.TASK.match(focus[0].lstrip("`* "))
    need(active, "missing_focus_id")
    task = task or active[1]
    need(context.TASK.fullmatch(task), "task_id")
    index = {}
    column = 2
    for line in context.outside_fences(docs["TASK_INDEX"]).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = context.index_cells(line)
        match = context.TASK.search(cells[0])
        if not match:
            column = next((i for i, label in enumerate(cells) if label.casefold() in ("状态", "status")), column)
        elif match[1] in (task, active[1]):
            need(match[1] not in index, "unknown_or_duplicate_task")
            need(column >= len(cells) or cells[column].casefold() not in context.CLOSED, "closed_task")
            index[match[1]] = line
    need(task in index and active[1] in index, "unknown_or_duplicate_task")
    for entry in re.findall(r"(?m)^[ \t]*[-*] \[[xX]\][ \t]+(.+)$", current):
        done = context.TASK.match(entry.lstrip("`* "))
        need(not done or done[1] != active[1], "completed_focus")
    rows = roadmap(root, verify=False, document=docs["ROADMAP"])
    notes = lessons(root, rows)
    fingerprint = sha(json.dumps(["brief-v3", docs, notes, task, budget], sort_keys=True).encode())
    if fingerprint == since:
        return dict(unchanged=True, scope="handoff_only", fingerprint=fingerprint)
    lines = [index[task], "当前焦点 "+focus[0], "先读 AGENTS.md，另核对授权、源码与验证证据。"]
    relevant = {r["implementation"] for r in rows.values() if r["task"] == task and r["implementation"]}
    lines += [k+" "+n["hint"] for k, n in notes.items()
              if n["task"] == task or rows[n["test"]]["implementation"] in relevant]
    lines += [k+" "+r["status"]+" "+r["acceptance"]+" "+r["implementation"]
              for k, r in rows.items() if r["task"] == task]
    message = "\n".join(lines)
    return dict(task=task, fingerprint=fingerprint, input_chars=sum(map(len, docs.values())),
                truncated=len(message) > budget, summary=message[:budget])


PHASES = ["build", "release", "deploy", "accept", "operate", "retire"]


CONTRACT_VERSION = 1
REVIEW_PROTOCOL = 2
RETIREMENT_ACTIONS = ("migration", "revocation", "archive", "notification")


def verify_retirement(root, event):
    need(event.get("purpose", "completed") == "completed" and event.get("result", "PASS") == "PASS",
         "retirement_receipt")
    for action in RETIREMENT_ACTIONS:
        ref = event.get(action)
        need(isinstance(ref, dict) and set(ref) == {"file", "sha256"}, "retirement_reference")
        content = proof(root, ref)
        try:
            receipt = json.loads(content.decode("utf-8-sig"), object_pairs_hook=unique)
        except (UnicodeError, json.JSONDecodeError):
            raise ValueError("retirement_manual_review") from None
        need(isinstance(receipt, dict) and set(receipt) == {
            "version", "revision", "purpose", "result", "actions"}, "retirement_receipt")
        actions = receipt["actions"]
        need(receipt["version"] == event["version"] and receipt["revision"] == event["revision"]
             and receipt["purpose"] == "completed" and receipt["result"] == "PASS"
             and isinstance(actions, list) and action in actions
             and all(key in RETIREMENT_ACTIONS for key in actions)
             and len(actions) in (1, len(RETIREMENT_ACTIONS))
             and len(actions) == len(set(actions)), "retirement_receipt")


def state(root, rows, data, *, expect_feedback_sha256=None):
    v = data["version"]
    need(data["revision"].strip() and text(root, "VERSION").strip() == v, "state_version")
    phases, open_risks, links = [], set(), {}
    for e in data["events"]:
        kind = e["kind"]
        need(e["version"] == v and e["revision"] == data["revision"] and e["id"] not in links
             and e["owner"].strip() and e["id"].strip(), "event_identity")
        proof(root, e["proof"])
        tests = e.get("tests")
        need(isinstance(tests, list) and tests
             and all(isinstance(t, str) and t in rows and rows[t]["version"] == v for t in tests)
             and len(set(tests)) == len(tests), "event_scope")
        links[e["id"]] = tests
        need(phases != PHASES, "retired")
        if kind in ("incident", "risk"):
            need(kind == "risk" or "operate" in phases, "before_operation")
            open_risks.add(e["id"])
        elif kind == "correct":
            need(e["ref"] in open_risks and set(links[e["ref"]]) <= set(tests)
                 and e["cause"].strip() and e["action"].strip() and e["result"] == "PASS", "correction")
            open_risks.remove(e["ref"])
        else:
            need(not open_risks and kind == PHASES[len(phases)], "phase_order_or_risk")
            need(set(tests) == {k for k,r in rows.items() if r["version"] == v}, "partial_stage")
            if kind != "retire":
                need(e.get("purpose", "completed") == "completed" and e.get("result", "PASS") == "PASS",
                     "stage_receipt")
            if kind != "build":
                lessons(root, roadmap(root, v), v, expect_feedback_sha256=expect_feedback_sha256)
            if kind == "retire":
                verify_retirement(root, e)
            phases.append(kind)
    return dict(phase=phases[-1] if phases else "source", risks=sorted(open_risks), events=links,
                version=v, revision=data["revision"])


def propose(root, data):
    """Deduplicate observed failures. Return a draft, never accept or apply a fix."""
    rows = roadmap(root, verify=False)
    existing = lessons(root, rows)
    run = run_identity(data)
    records = load(root, "IMPROVEMENTS.json") if existing else []
    report = proof(root, data["before"]).decode("utf-8-sig")
    drafts = []
    for test, row in rows.items():
        marker = row["case"].partition("#")[2]
        if not marker or not any(re.search(r"(?<!\w)"+re.escape(marker)+r"(?!\w)", line)
                                 and NEGATIVE_RESULT.search(line)
                                 for line in report.splitlines()):
            continue
        prior = [k for k, item in existing.items() if item["test"] == test]
        if not run and any(r["test"] == test and r["before"]["sha256"] == data["before"]["sha256"]
                           for r in records):
            continue
        replay = next((r for r in records if run and r["test"] == test and r.get("run_id") == run), None)
        if replay:
            need(replay["before"]["sha256"] == data["before"]["sha256"], "run_conflict")
            continue
        if any(existing[k]["state"] != "closed" for k in prior):
            continue
        digest = data["before"]["sha256"]
        key = "FIX-"+test+"-"+digest[:12]
        extra = {}
        if run:
            key += "-"+sha(run.encode())[:16]
            need(key not in existing, "run_conflict")
            extra["run_id"] = run
            if prior:
                extra["recurrence_of"] = prior[-1]
        if key not in existing:
            drafts.append(dict(id=key, state="open", test=test, owner=data["owner"],
                               symptom=marker+" regression", before=data["before"], **extra))
    return dict(drafts=drafts)


def metrics_task(value):
    need(isinstance(value, str) and value.strip(), "sample_tasks")
    return value.strip()


def counters(point, keys):
    counts = {}
    for key in keys:
        value = point.get(key)
        need(type(value) is int and value >= 0, "counter")
        counts[key] = value
    need(point.get("cached_input_tokens", 0) <= point["input_tokens"], "cache_range")
    return counts


def time_basis(data, required):
    """Use one declared basis for every observation, including excluded work."""
    declared = "time_basis" in data
    need(declared or not required, "time_basis_required")
    basis = data.get("time_basis")
    need(not declared or basis in ("machine", "human"), "time_basis")
    for row in data["samples"]:
        for item in (row, row["before"], row["after"]):
            if item is not None and "time_basis" in item:
                need(declared and item["time_basis"] == basis, "time_basis")
    return {"time_basis": basis} if declared else {}


def timed_batch(samples, required):
    # Include failed and unpaired observations, even if the first timed point comes last.
    timed = any("elapsed_ms" in row[side] for row in samples
                for side in ("before", "after") if row[side] is not None)
    need(timed or not required, "elapsed_required")
    return timed


def add_seconds(counts):
    if "elapsed_ms" in counts:
        # Keep integer totals and half-millisecond medians representable before conversion.
        need(abs(counts["elapsed_ms"]) <= 10**15, "elapsed_range")
        counts["elapsed_seconds"] = counts["elapsed_ms"] / 1000


def metrics(data, *, require_elapsed=False, require_time_basis=False):
    """Paired measurements only. No tokenizer guesses or timing extrapolation."""
    samples = data["samples"]
    source = data.get("source", "unspecified")
    need(source in ("unspecified", "synthetic", "measured"), "sample_source")
    need(isinstance(samples, list), "sample_format")
    basis = time_basis(data, require_time_basis)
    timed = timed_batch(samples, require_elapsed)
    if not samples:
        return dict(samples=0, source="unknown", before=None, after=None, saved=None, **basis)

    tasks = set()
    keys = ["input_tokens", "output_tokens", "minutes", "reads"]
    if timed:
        keys.append("elapsed_ms")
    sides = ("before", "after")
    for optional in ("cached_input_tokens", "rework"):
        if any(optional in s[side] for s in samples for side in sides):
            keys.append(optional)
    totals = {side:dict.fromkeys(keys, 0) for side in sides}
    for s in samples:
        need(s.get("source", source) == source, "mixed_source")
        task = metrics_task(s.get("task"))
        need(task not in tasks, "sample_tasks")
        tasks.add(task)
        baseline = s["before"]
        fields = ["model", "scope"]
        if source == "measured" or any("acceptance" in s[side] for side in sides):
            fields.append("acceptance")
        for side in sides:
            point = s[side]
            need(point.get("source", source) == source, "mixed_source")
            need(metrics_task(point.get("task", task)) == task, "sample_tasks")
            need(point["passed"] is True and all(point.get(k) == baseline.get(k)
                 and isinstance(point.get(k), str) and point[k].strip() for k in fields), "incomparable")
            for key, value in counters(point, keys).items():
                totals[side][key] += value
    for total in totals.values():
        total["total_tokens"] = total["input_tokens"] + total["output_tokens"]
        if "cached_input_tokens" in total:
            total["uncached_input_tokens"] = total["input_tokens"] - total["cached_input_tokens"]
    saved = {k:totals["before"][k]-totals["after"][k] for k in totals["before"]}
    for counts in (*totals.values(), saved):
        add_seconds(counts)
    return dict(samples=len(samples), source=source, **totals, saved=saved, **basis)


def study(data, *, require_elapsed=False, require_time_basis=False):
    """Report all observed work separately from comparable successful pairs."""
    from statistics import median
    cohort, source, samples = data["cohort"], data["source"], data["samples"]
    need(cohort in ("kit", "project") and source in ("measured", "synthetic"), "study_scope")
    need(isinstance(samples, list), "sample_format")
    basis = time_basis(data, require_time_basis)
    sides = ("before", "after")
    keys = ("input_tokens", "output_tokens", "minutes", "reads", "cached_input_tokens", "rework")
    if timed_batch(samples, require_elapsed):
        keys += ("elapsed_ms",)
    failed = dict.fromkeys(sides, 0)
    observed = {side:dict.fromkeys((*keys, "total_tokens", "points"), 0) for side in sides}
    seen, pairs, deltas = set(), [], []
    unpaired = 0
    for sample in samples:
        task = metrics_task(sample.get("task"))
        need(task not in seen, "sample_tasks")
        seen.add(task)
        present = [side for side in sides if sample[side] is not None]
        need(present, "empty_sample")
        baseline = sample[present[0]]
        for obj in [sample] + [sample[k] for k in present]:
            need(obj.get("cohort", cohort) == cohort and obj.get("source", source) == source, "study_scope")
            need(metrics_task(obj.get("task", task)) == task, "sample_tasks")
        for side in present:
            point = sample[side]
            need(type(point.get("passed")) is bool and all(
                isinstance(point.get(k), str) and point[k].strip() and point[k] == baseline.get(k)
                for k in ("model", "scope", "acceptance")), "incomparable")
            failed[side] += int(not point["passed"])
            for key, value in counters(point, keys).items():
                observed[side][key] += value
            observed[side]["points"] += 1
            observed[side]["total_tokens"] += point["input_tokens"] + point["output_tokens"]
        if len(present) < 2:
            unpaired += 1
        elif all(sample[k]["passed"] for k in sides):
            pairs.append(sample)
            deltas.append(metrics(dict(source=source, samples=[sample], **basis))["saved"])
    for counts in observed.values():
        add_seconds(counts)
    middle = None
    if deltas:
        middle = {k:median(d[k] for d in deltas) for k in deltas[0] if k != "elapsed_seconds"}
        add_seconds(middle)
    return dict(cohort=cohort, source=source if samples else "unknown", included=len(pairs),
                excluded=len(samples)-len(pairs), unpaired=unpaired, failed=failed, observed=observed,
                paired=metrics(dict(source=source, samples=pairs, **basis)), median_saved=middle, **basis,
                benefit="unknown" if source != "measured" or not pairs or len(pairs) != len(samples)
                else "review_required")


READ_PLAN_BUDGET = 1200


def read_plan(root, data, budget=READ_PLAN_BUDGET):
    """Only defer optional reading when a complete same-session input set still matches."""
    if __package__:
        from . import context_check as context
    else:
        import context_check as context
    need(getattr(context, "READING_SCOPE", None) == 1, "handoff_upgrade_required")
    summary = brief(root, None, budget, None)
    handoff = context.inspect(root, reading=True)
    for issue in handoff["issues"]:
        # Legacy projects may still read everything, but strict checks remain mandatory.
        need(issue["code"] == "missing_phase", issue["code"])
    selected = select_tests(root, data)
    risk = data["risk"]
    need(risk in ("L0", "L1", "L2", "L3", "L4"), "risk")
    required = {"AGENTS.md", "CONTEXT.md", "TASK_CONTEXT.md", "TASK_INDEX.md", "ROADMAP.md"}
    for name in ("ARCHITECTURE.md", "VERIFICATION_CHEATSHEET.md", "VERSION", "IMPROVEMENTS.json",
                 "LIFECYCLE.json", "docs/engineering/WORKFLOW.md", "docs/engineering/PROFILE.md"):
        if path(root, name).exists():
            required.add(name)
    for field in ("required", "optional"):
        names = data[field]
        need(isinstance(names, list) and all(isinstance(n, str) and n.strip() for n in names), "reading_list")
    required.update(handoff["cards"])
    required.update(data["files"])
    required.update(data["required"])
    rows = roadmap(root, verify=False)
    # Invalid routes still define reading obligations, never runnable evidence.
    for test in (*selected["focus"], *selected["invalid"]):
        required.add(rows[test]["implementation"])
        required.add(rows[test]["case"].partition("#")[0])
    optional = set(data["optional"])
    for name in required | optional:
        path(root, name)
        parts = name.split("/")
        for i in range(len(parts)):
            rule = "/".join(parts[:i]+["AGENTS.md"])
            if path(root, rule).exists():
                required.add(rule)
    # Validate spellings before resolving aliases. On Windows resolve returns on-disk case.
    if sys.platform == "win32":
        origin = root.resolve()
        required = {(root/name).resolve().relative_to(origin).as_posix() for name in required}
        optional = {(root/name).resolve().relative_to(origin).as_posix() for name in optional}
    all_files = sorted(required | optional)
    sizes, hashes = {}, {}
    for name in all_files:
        content = raw(root, name)
        need(b"\x00" not in content, "non_text")
        sizes[name] = len(content.decode("utf-8-sig"))
        hashes[name] = sha(content)
    fingerprint = sha(json.dumps(["read-v2", summary["fingerprint"], risk, sorted(required),
                                  selected, hashes], sort_keys=True).encode())
    # Select the first blocking condition. Reporting and selection share one decision.
    if handoff["blocked"]:
        reason = "blocked"
    elif handoff["status"] != "PASS":
        reason = "missing_phase"  # All other handoff issues were rejected above.
    elif risk not in ("L0", "L1", "L2"):
        reason = "high_risk"
    elif summary["truncated"]:
        reason = "truncated"
    elif selected["local"] != "targeted":
        reason = "invalid_route" if selected["invalid"] else "unmapped"
    elif data.get("since") is None:
        reason = "first_read"
    elif data.get("same_session") is not True:
        reason = "different_session"
    elif data["since"] != fingerprint:
        reason = "fingerprint_changed"
    else:
        reason = "reused"
    reuse = reason == "reused"
    chosen = sorted(required) if reuse else all_files
    # A required original, test or directory rule cannot count as optional.
    effective = optional - required
    optional_chars = sum(sizes[n] for n in effective)
    return dict(mode="targeted" if reuse else "full", reason=reason, fingerprint=fingerprint,
                optional_files=len(effective), optional_chars=optional_chars,
                deferred_files=len(effective) if reuse else 0, deferred_chars=optional_chars if reuse else 0,
                read=chosen, full_chars=sum(sizes.values()), read_chars=sum(sizes[k] for k in chosen),
                cases=selected["cases"], full_gate_required=True)


PATTERNS = {
    "test-verdict": "Require an explicit verdict for every named regression.",
    "commit-evidence": "Bind route and test evidence to a committed revision.",
    "lock-review": "Review changes to the complete dependency lock entry.",
    "restore-check": "Test restoration after an unsuccessful health check.",
}


def exchange(root, data):
    """Emit a catalog reference or a reviewed local draft. Never transfer files or apply rules."""
    need(data.get("consent") is True, "exchange_consent")
    action = data["action"]
    if action == "export":
        notes = lessons(root, roadmap(root))
        need(data["pattern"] in PATTERNS and notes.get(data["fix"], {}).get("state") == "closed",
             "exchange_source")
        return dict(schema=1, pattern=data["pattern"])

    proposal = data["proposal"]
    need(set(proposal) == {"schema", "pattern"} and type(proposal["schema"]) is int
         and proposal["schema"] == 1 and proposal["pattern"] in PATTERNS, "exchange_schema")
    pattern = proposal["pattern"]
    previous = raw(root, "EXCHANGE.json")
    ledger = json.loads(previous.decode("utf-8-sig"), object_pairs_hook=unique)
    need(isinstance(ledger, dict) and set(ledger) <= PATTERNS.keys(), "exchange_ledger")
    for entry in ledger.values():
        need(entry["state"] in ("active", "withdrawn") and version(entry["version"])
             and re.fullmatch("[a-f0-9]{64}", entry["review"]), "exchange_ledger")
    current = text(root, "VERSION").strip()
    version(current)
    prior = ledger.get(pattern)
    if prior:
        need(prior["state"] == "active" and
             (action == "withdraw" or action == "migrate" and version(current) > version(prior["version"])),
             "exchange_transition")
    else:
        need(action == "adopt", "exchange_transition")

    review = json.loads(proof(root, data["review"]), object_pairs_hook=unique)
    need(independent_review(review["owner"], review["reviewer"]), "self_review")
    need(review["action"] == action and review["version"] == current and review["pattern"] == pattern
         and review["decision"] == "approved" and review["previous"] == sha(previous)
         and review["regression"] == data["regression"]["sha256"], "exchange_review")
    row = roadmap(root).get(review["test"])
    need(row and row["version"] == current and row["status"] == "verified", "exchange_test")
    receipt = json.loads(proof(root, data["regression"]), object_pairs_hook=unique)
    need(isinstance(receipt, dict) and all(receipt.get(k) == review[k] for k in
         ("action", "version", "test", "pattern", "previous")), "exchange_receipt")
    verdict = receipt.get("verdict")
    need(isinstance(verdict, str) and passed_case(verdict.encode("utf8"), row["case"].partition("#")[2]),
         "feedback_regression")
    ledger[pattern] = dict(state="withdrawn" if action == "withdraw" else "active",
                           version=current, review=data["review"]["sha256"])
    return dict(status="DRAFT", pattern=pattern, guidance=PATTERNS[pattern], ledger=ledger)


def import_trace(root):
    """Emit missing rows only. Never rewrite a project-owned roadmap."""
    plan = load(root, "deploy/config/trace.json")
    version(plan["version"])
    existing = roadmap(root)
    drafts, conflicts, seen = [], [], set()
    for entry in plan["trace"]:
        test = entry["test"]
        values = [plan["version"], entry["requirement"], entry["task"], "planned",
                  entry["acceptance"], "", test, ""]
        need(all("|" not in v and v.isprintable() for v in values), "manual_markdown_required")
        if test in seen:
            conflicts.append(test)
        elif test not in existing:
            drafts.append("|"+"|".join(values)+"|")
        elif any(existing[test][key] != entry[key] for key in ("requirement", "task", "acceptance")) or (
                existing[test]["version"] != plan["version"]):
            conflicts.append(test)
        seen.add(test)
    return dict(drafts=drafts, conflicts=conflicts, status="FAIL" if conflicts else "DRAFT")


def select_tests(root, data):
    """Narrow local feedback only. Never modify CI or the required release plan."""
    rows = roadmap(root, verify=False)
    files = data["files"]
    need(isinstance(files, list) and files and all(isinstance(f, str) and f.strip() for f in files),
         "no_changes")
    changes = set(files)
    hits, mapped, invalid = {}, set(), []
    documents = {}

    def read(name):
        if name not in documents:
            documents[name] = text(root, name)
        return documents[name]

    for test, row in rows.items():
        overlap = changes & {row["implementation"], row["case"].partition("#")[0]}
        if not overlap:
            continue
        mapped.update(overlap)
        try:
            valid = row["status"] == "verified" and has_case(read, row["implementation"], row["case"])
        except (OSError, ValueError, RuntimeError):
            valid = False
        if valid:
            hits[test] = row["case"]
        else:
            invalid.append(test)
    gaps = sorted(changes - mapped)
    return dict(focus=hits, cases=sorted(set(hits.values())), unmapped=gaps, invalid=invalid,
                local="full" if gaps or invalid or not hits else "targeted", full_gate_required=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices="check brief status evolve propose metrics study read-plan exchange import-trace select trace adopt modules revisions system claims dependencies recovery".split())
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--input")
    parser.add_argument("--release")
    parser.add_argument("--require-time-basis", action="store_true",
                        help="metrics/study: require time_basis (machine or human) on the batch")
    parser.add_argument("--require-elapsed-ms", action="store_true",
                        help="metrics/study: require millisecond timing for all observed points")
    parser.add_argument("--require-contracts", action="store_true",
                        help="require paired lifecycle/portfolio scripts and checked online rollback for system")
    parser.add_argument("--expect-feedback-sha256", metavar="HEX",
                        help="check: require IMPROVEMENTS.json matching an independently reviewed SHA-256")
    parser.add_argument("--task")
    parser.add_argument("--budget", type=int,
                        help=f"summary characters (512-12000, brief 1800, read-plan {READ_PLAN_BUDGET})")
    parser.add_argument("--since")
    parser.add_argument("--fingerprints", action="store_true", help="modules: emit a rule snapshot")
    parser.add_argument("--compare", metavar="FILE", help="modules: compare with a saved rule snapshot")
    args = parser.parse_args()
    root = args.root.resolve()
    cmd = args.command
    need(not args.require_time_basis or cmd in ("metrics", "study"), "time_basis_option")
    need(not args.require_elapsed_ms or cmd in ("metrics", "study"), "elapsed_option")
    need(args.expect_feedback_sha256 is None or cmd == "check", "feedback_digest_option")
    need(args.release is None or cmd in ("check", "status"), "release_option")
    need((args.task is None and args.since is None) or cmd == "brief", "brief_option")
    need(not (args.fingerprints and args.compare is not None), "module_options")
    need(cmd == "modules" or not args.fingerprints and args.compare is None, "module_options")
    if args.require_contracts:
        need(cmd in ("system", "dependencies", "check", "status", "trace"), "contract_option")
    if cmd == "evolve":
        if __package__:
            from . import evolution
        else:
            import evolution
        need(getattr(evolution, "REVIEW_PROTOCOL", None) == REVIEW_PROTOCOL, "review_upgrade_required")
        return evolution.evolve(root, load(root, args.input) if args.input is not None else {})
    if args.input is None:
        args.input = "LIFECYCLE.json"
    if cmd == "import-trace":
        return import_trace(root)
    if cmd == "select":
        return select_tests(root, load(root, args.input))
    if cmd == "propose":
        return propose(root, load(root, args.input))
    if cmd == "exchange":
        return exchange(root, load(root, args.input))
    if cmd in ("metrics", "study"):
        measure = metrics if cmd == "metrics" else study
        return measure(load(root, args.input), require_elapsed=args.require_elapsed_ms,
                       require_time_basis=args.require_time_basis)
    if cmd == "read-plan":
        budget = READ_PLAN_BUDGET if args.budget is None else args.budget
        return read_plan(root, load(root, args.input), budget)
    if cmd == "brief":
        return brief(root, args.task, 1800 if args.budget is None else args.budget, args.since)
    if cmd != "check" or args.require_contracts:
        if __package__:
            from . import portfolio
        else:
            import portfolio
    if args.require_contracts:
        need(getattr(portfolio, "CONTRACT_VERSION", None) == CONTRACT_VERSION, "contract_upgrade_required")
    if cmd == "check":
        release = text(root, "VERSION").strip() if args.release == "current" else args.release
        report = gate(root, release, expect_feedback_sha256=args.expect_feedback_sha256)
        report["lessons"] = {k:v["state"] for k,v in report["lessons"].items()}
        return report
    if cmd == "claims":
        need(getattr(portfolio, "REVIEW_PROTOCOL", None) == REVIEW_PROTOCOL, "review_upgrade_required")
    if cmd in ("trace", "revisions", "system"):
        need(getattr(portfolio, "ROUTE_ID", None) == ROUTE_ID, "trace_helper_upgrade_required")
    if cmd == "modules" and (args.fingerprints or args.compare is not None):
        need(getattr(portfolio, "MODULE_SCOPE", None) == "module_rules_v1", "module_helper_upgrade_required")
        previous = None
        if args.compare is not None:
            previous = load(root, args.compare)
            need(isinstance(previous, dict), "module_snapshot")
        return portfolio.modules(root, load(root, args.input), fingerprints=args.fingerprints, previous=previous)
    if cmd == "status":
        if __package__:
            from . import context_check
        else:
            import context_check
        release = text(root, "VERSION").strip() if args.release == "current" else args.release
        report = gate(root, release)
        report["context"] = context_check.inspect(root, strict=True)
        report["lessons"] = {k:v["state"] for k,v in report["lessons"].items()}
        if path(root, args.input).exists():
            report.update(state(root, roadmap(root), load(root, args.input)))
            need(not release or release == report["version"], "release_mismatch")
        else:
            need(args.input == "LIFECYCLE.json" and not args.release, "missing_history")
            report.update(phase="unrecorded")
        if report["context"]["issues"] or report.get("risks"):
            report["status"] = "FAIL"
        return report
    data = load(root, args.input)
    if cmd == "system" and args.require_contracts:
        need(data.get("rollback_mode") == "online", "online_contract_required")
    return getattr(portfolio, cmd)(root, data)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = main()
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        sys.exit(int(result.get("status") == "FAIL"))
    except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, RuntimeError) as error:
        print(json.dumps(dict(status="FAIL", reason=str(error) if type(error) is ValueError
                              else type(error).__name__)))
        sys.exit(1)

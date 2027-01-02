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


def lessons(root, rows, release=None, *, expect_feedback_sha256=None, evidence_meta=None):
    name = "IMPROVEMENTS.json"
    if expect_feedback_sha256 is not None:
        need(re.fullmatch(r"[0-9a-f]{64}", expect_feedback_sha256), "invalid_feedback_digest")
        need(path(root, name).is_file(), "missing_feedback")
        # Parse exactly the bytes checked against the independently supplied digest.
        data = raw(root, name)
        need(sha(data) == expect_feedback_sha256, "feedback_digest_mismatch")
    else:
        data = raw(root, name) if path(root, name).exists() else b"[]"
    records = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
    need(isinstance(records, list), "feedback_format")
    if evidence_meta is not None:
        evidence_meta.update(digest=sha(data), recurring=set())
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
            if evidence_meta is not None:
                evidence_meta["recurring"].add(key)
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


def gate(root, release=None, trace=None, *, expect_feedback_sha256=None, include_advice=False):
    rows = roadmap(root, release, trace)
    if release and path(root, "LIFECYCLE.json").exists():
        history = load(root, "LIFECYCLE.json")
        need(history["version"] == release, "release_history_version")
        report = state(root, rows, history, expect_feedback_sha256=expect_feedback_sha256)
        need(not report["risks"] and report["phase"] not in ("source", "retire"), "release_history")
    evidence_meta = {}
    notes = lessons(root, rows, release, expect_feedback_sha256=expect_feedback_sha256,
                    evidence_meta=evidence_meta)
    report = dict(items=len(rows), pending=[k for k, r in rows.items() if r["status"] != "verified"],
                  lessons=notes)
    if include_advice:
        highlight(report, assess(root, advice_task(root), rows, notes, evidence_meta))
    return report


# Fixed vocabulary only. Never copy text, paths or instructions from a finding.
CHOICES = {
    # question, impact, preferred remediation, fallback, verification
    "security": ("告警影响当前交付吗？", "已有安全告警", "核实影响并隔离风险点", "暂停相关交付请安全负责人复核", "复跑获准检查及回归"),
    "dependency": ("依赖来源或版本变了吗？", "已有依赖告警", "核实锁文件与审批", "保留已审版本并隔离变更", "重验清单及依赖测试"),
    "incident": ("故障仍可复现吗？", "已有故障记录", "隔离复现并定位首个异常", "暂停变更并评审恢复方案", "复测原场景及恢复路径"),
    "test": ("失败能稳定复现吗？", "已有测试告警", "保留失败证据并定向复测", "核对环境与基线", "同条件复测并跑全量"),
    "rework": ("返工源自哪个验收条件？", "已有返工记录", "补验收示例和防复发测试", "拆小任务先复核边界", "同口径对照返工和用量"),
    "invalid_report": ("有匹配任务的有效摘要吗？", "告警状态未知", "核对来源、任务、时间与格式", "暂停相关判断并人工复核", "更新授权摘要后重评"),
    "open": ("首个失败条件是什么？", "反馈未解决", "复现后补失败用例再修订", "保留阻塞并补证据", "复测原用例并独立审核"),
    "recurrence": ("上次的防复发措施漏了什么？", "已关闭问题复发", "对照两次运行补边界用例", "隔离受影响变更并复核", "新旧场景复测并独立审核"),
    "review": ("有独立审查证据吗？", "修订待复核", "比对前后证据并请独立审查", "保留待审并补充回归", "核验回执与关闭条件"),
    "blocked": ("解除阻塞还缺什么？", "验收受阻", "补齐前置条件后复验", "隔离受阻范围并保留待证", "复核任务与路线状态"),
    "pending": ("验收条件可执行吗？", "路线尚未验证", "补测试并按条件执行", "拆分未满足的验收项", "核验用例和路线"),
    "unmapped": ("变更由哪些用例覆盖？", "存在未映射的变更", "补路线和防漏用例", "先全量回归并人工复核", "重跑选择与完整门禁"),
    "missing_case": ("验证入口仍存在吗？", "路线证据失效", "恢复实现或测试映射", "暂挂该路线并核实变更", "复跑用例和路线检查"),
    "gate": ("哪一项检查最先失败？", "验收证据不完整", "定位首个失败并补证据", "保留阻塞请独立复核", "重跑原检查和完整门禁"),
}
SIGNALS = ("security", "incident", "test", "dependency", "rework")


def quality_signals(root, task, rows):
    """Optional local summary, never proof of safety or permission to act."""
    import datetime as dt
    try:
        p = path(root, ".ai-kit/quality-signals.json")
        try:
            info = p.lstat()
        except FileNotFoundError:
            return "not_supplied", [], None
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= 65536, "report_file")
        with p.open("rb") as stream:
            raw_data = stream.read(65537)
        need(len(raw_data) == info.st_size, "report_size")
        data = json.loads(raw_data.decode("utf-8-sig"), object_pairs_hook=unique)
        need(isinstance(data, dict) and set(data) == {"task", "checked_utc", "findings"}
             and task and data["task"] == task, "report_scope")
        stamp = data["checked_utc"]
        need(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp), "report_time")
        checked = dt.datetime.fromisoformat(stamp[:-1]+"+00:00")
        entries = data["findings"]
        need(isinstance(entries, list) and len(entries) <= 128, "report_limit")
        findings = []
        for entry in entries:
            need(isinstance(entry, dict) and set(entry) <= {"kind", "test", "priority"}
                 and entry["kind"] in SIGNALS and entry["priority"] in ("P0", "P1", "P2"), "finding")
            if "test" in entry:
                need(rows[entry["test"]]["task"] == task, "report_test")
            findings.append((entry["kind"], entry["priority"], entry.get("test")))
        age = dt.datetime.now(dt.timezone.utc) - checked
        if not dt.timedelta() <= age <= dt.timedelta(hours=24):
            return "stale", [("invalid_report", "P1", None)], stamp
        return "current", findings, stamp
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, OverflowError):
        return "invalid", [("invalid_report", "P1", None)], None


def advice_task(root):
    # check can be installed standalone. Never import an adjacent project helper here.
    try:
        body = text(root, "TASK_CONTEXT.md")
    except (OSError, ValueError, RuntimeError):
        return None
    focus, fence = [], ""
    for line in body.splitlines():
        content = line.strip()
        if fence:
            if len(content) >= len(fence) and not content.strip(fence[0]):
                fence = ""
            continue
        opening = re.match(r"`{3,}|~{3,}", content)
        if opening:
            fence = opening[0]
            continue
        entry = re.match(r"[-*] \[ \][ \t]+(.+)$", content)
        if entry:
            focus.append(entry[1].lstrip("[`* "))
    if len(focus) == 1:
        match = re.match(r"[A-Z][A-Z0-9_]*-[A-Za-z0-9_.-]*\d[A-Za-z0-9_.-]*(?![\w-])", focus[0], re.ASCII)
        if match:
            return match[0]
    return None


def assess(root, task, rows, notes, evidence_meta, scope=None):
    external, findings, stamp = quality_signals(root, task, rows)
    related = {test for test, row in rows.items() if row["task"] == task}
    if scope is not None:
        need(isinstance(scope, dict) and set(scope) == {"files"}, "advice_scope")
        selection = select_tests(root, scope, rows=rows)
        related.update(selection["focus"])
        related.update(selection["invalid"])
        if selection["unmapped"]:
            findings.append(("unmapped", "P1", None))
        for test in selection["invalid"]:
            if rows[test]["status"] == "verified":
                findings.append(("missing_case", "P0", test))
    for test, row in rows.items():
        if row["status"] == "blocked":
            findings.append(("blocked", "P1", test))
        elif row["status"] != "verified" and test in related:
            findings.append(("pending", "P2", test))
    for key, note in notes.items():
        if note["state"] != "closed":
            kind = "recurrence" if key in evidence_meta["recurring"] and note["state"] == "open" else note["state"]
            findings.append((kind, "P1", note["test"]))
    best = {}
    for kind, priority, test in findings:
        best[kind, test] = min(priority, best.get((kind, test), priority))
    order = {k: i for i, k in enumerate(CHOICES)}
    ranked = sorted((priority, 0 if test in related else 1 if not test else 2, order[kind], kind, test or "")
                    for (kind, test), priority in best.items())
    digest = sha(json.dumps(["advice-v1", task, external, stamp, ranked, scope, rows,
                             evidence_meta["digest"]], sort_keys=True).encode())
    return dict(status="ADVISORY", external=external, fingerprint=digest, total=len(ranked)), ranked


def card(row, compact=False):
    priority, _, _, kind, test = row
    result = dict(priority=priority, kind=kind, choose=True)
    if test:
        result["test"] = test if len(test) <= 64 else "sha256:"+sha(test.encode())[:16]
    if not compact:
        result.update(zip(("question", "why", "first", "alternative", "verify"), CHOICES[kind]))
    return result


def highlight(result, assessment, repeated=False):
    info, ranked = assessment
    if ranked and (not repeated or ranked[0][0] == "P0"):
        result["advice"] = dict(total=info["total"], **card(ranked[0], repeated))
    return result


def advise(root, scope, budget, since, offset):
    need(512 <= budget <= 12000, "budget_range")
    rows = roadmap(root, verify=False)
    evidence_meta = {}
    notes = lessons(root, rows, evidence_meta=evidence_meta)
    report, ranked = assess(root, advice_task(root), rows, notes, evidence_meta, scope)
    same = since == report["fingerprint"]
    need(offset == 0 or same and 0 < offset < len(ranked), "advice_page_changed")
    if same and not offset:
        return highlight(dict(report, unchanged=True), (report, ranked), True)
    report.update(items=[], next_offset=None)
    for i in range(offset, len(ranked)):
        report["items"].append(card(ranked[i]))
        report["next_offset"] = i + 1 if i + 1 < len(ranked) else None
        if len(json.dumps(report, ensure_ascii=False, separators=(",", ":"))) > budget:
            report["items"].pop()
            report["next_offset"] = i
            need(report["items"], "budget_range")
            break
    return report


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
    active = context.TASK.match(focus[0].lstrip("[`* "))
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
        done = context.TASK.match(entry.lstrip("[`* "))
        need(not done or done[1] != active[1], "completed_focus")
    rows = roadmap(root, verify=False, document=docs["ROADMAP"])
    evidence_meta = {}
    notes = lessons(root, rows, evidence_meta=evidence_meta)
    advice = assess(root, task, rows, notes, evidence_meta)
    fingerprint = sha(json.dumps(["brief-v4", docs, advice[0], task, budget], sort_keys=True).encode())
    if fingerprint == since:
        return highlight(dict(unchanged=True, scope="handoff_only", fingerprint=fingerprint), advice, True)
    lines = [index[task], "当前焦点 "+focus[0], "先读 AGENTS.md，另核对授权、源码与验证证据。"]
    relevant = {r["implementation"] for r in rows.values() if r["task"] == task and r["implementation"]}
    lines += [k+" "+n["hint"] for k, n in notes.items()
              if n["task"] == task or rows[n["test"]]["implementation"] in relevant]
    lines += [k+" "+r["status"]+" "+r["acceptance"]+" "+r["implementation"]
              for k, r in rows.items() if r["task"] == task]
    message = "\n".join(lines)
    result = dict(task=task, fingerprint=fingerprint, input_chars=sum(map(len, docs.values())),
                  truncated=len(message) > budget, summary=message[:budget])
    return highlight(result, advice)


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


def check_cohort(data):
    cohort = data.get("cohort")
    need(cohort in ("kit", "project"), "study_scope")
    for row in data["samples"]:
        for item in (row, row["before"], row["after"]):
            if item is not None:
                need(item.get("cohort", cohort) == cohort, "study_scope")


def metrics(data, *, require_elapsed=False, require_time_basis=False, require_cohort=False):
    """Paired measurements only. No tokenizer guesses or timing extrapolation."""
    samples = data["samples"]
    source = data.get("source", "unspecified")
    need(source in ("unspecified", "synthetic", "measured"), "sample_source")
    need(isinstance(samples, list), "sample_format")
    if require_cohort:
        check_cohort(data)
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
    need(source in ("synthetic", "measured"), "study_scope")
    need(isinstance(samples, list), "sample_format")
    check_cohort(data)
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
            need(obj.get("source", source) == source, "study_scope")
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
            deltas.append(metrics(dict(cohort=cohort, source=source, samples=[sample], **basis), require_cohort=True)["saved"])
    for counts in observed.values():
        add_seconds(counts)
    middle = None
    if deltas:
        middle = {k:median(d[k] for d in deltas) for k in deltas[0] if k != "elapsed_seconds"}
        add_seconds(middle)
    return dict(cohort=cohort, source=source if samples else "unknown", included=len(pairs),
                excluded=len(samples)-len(pairs), unpaired=unpaired, failed=failed, observed=observed,
                paired=metrics(dict(cohort=cohort, source=source, samples=pairs, **basis), require_cohort=True), median_saved=middle, **basis,
                benefit="unknown" if source != "measured" or not pairs or len(pairs) != len(samples)
                else "review_required")


AUDIT_SIDES = ("before", "after")
AUDIT_CONDITIONS = ("model", "scope", "acceptance")
AUDIT_USAGE = ("input_tokens", "output_tokens", "cached_input_tokens", "reads", "rework",
               "passed", "acceptance_ref", "read_plan_ref")


def audit_fields(row, fields):
    need(isinstance(row, dict) and set(row) == set(fields), "audit_fields")


def audit_id(value):
    need(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value), "audit_id")
    return value


def audit_plan(register, outcomes, receipts):
    audit_fields(register, ("comparison_id", "cohort", "source", "conditions_ref", "usage_owner", "tasks"))
    audit_id(register["comparison_id"])
    audit_id(register["conditions_ref"])
    need(register["cohort"] in ("kit", "project") and register["source"] in ("synthetic", "measured"),
         "audit_scope")
    need(isinstance(register["tasks"], list) and isinstance(outcomes, dict)
         and isinstance(receipts, dict), "audit_plan")
    counts = dict(not_run=0, excluded=0)
    tasks, observed, used = set(), {}, set()
    for spec in register["tasks"]:
        audit_fields(spec, ("task", "order", *AUDIT_CONDITIONS))
        task = audit_id(spec["task"])
        need(task not in tasks and task in outcomes and spec["order"] in ("AB", "BA"), "audit_plan")
        tasks.add(task)
        for key in AUDIT_CONDITIONS:
            audit_id(spec[key])
        row = outcomes[task]
        need(isinstance(row, dict), "audit_outcome")
        if "status" in row:
            audit_fields(row, ("status", "reason"))
            need(row["status"] in counts, "audit_outcome")
            audit_id(row["reason"])
            counts[row["status"]] += 1
            continue
        audit_fields(row, AUDIT_SIDES)
        need(any(row[s] is not None for s in AUDIT_SIDES), "audit_absent")
        observed[task] = spec
        for side in AUDIT_SIDES:
            if row[side] is None:
                continue
            uid = audit_id(row[side])
            need(uid in receipts and uid not in used, "audit_usage")
            used.add(uid)
            receipt = receipts[uid]
            audit_fields(receipt, ("task", "side", *AUDIT_USAGE))
            need((receipt["task"], receipt["side"]) == (task, side), "audit_binding")
            need(type(receipt["passed"]) is bool and all(
                type(receipt[k]) is int and 0 <= receipt[k] <= 10**15
                for k in ("input_tokens", "output_tokens", "cached_input_tokens", "reads", "rework")),
                "audit_counter")
            audit_id(receipt["acceptance_ref"])
            audit_id(receipt["read_plan_ref"])
    need(tasks == outcomes.keys() and used == receipts.keys(), "audit_population")
    return observed, counts


def audit_work(clock, basis):
    # Each worker's net time is the union of work minus the union of pauses.
    from collections import defaultdict
    events = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for kind, field in enumerate(("work", "pauses")):
        need(isinstance(clock[field], list), "audit_interval")
        for span in clock[field]:
            need(isinstance(span, list) and len(span) == 3, "audit_interval")
            worker, start, end = span
            need(worker == "machine" if basis == "machine" else
                 isinstance(worker, str) and re.fullmatch(r"P[1-9][0-9]{0,15}", worker), "audit_worker")
            need(type(start) is type(end) is int and 0 <= start < end <= 10**15, "audit_interval")
            events[worker][start][kind] += 1
            events[worker][end][kind] -= 1
    need(clock["work"], "audit_interval")
    for worker, changes in events.items():
        working = paused = last = 0
        for t, (dw, dp) in sorted(changes.items()):
            need(not paused or working, "audit_pause")
            if working and not paused:
                yield worker, last, t
            working += dw
            paused += dp
            last = t


def audit_clock(batch, point, clock, windows):
    basis = batch["time_basis"]
    common = ("usage_ref", "time_basis")
    timed = batch["precision"] == "ms"
    audit_fields(clock, (*common, "work", "pauses") if timed else (*common, "minutes"))
    need(clock["time_basis"] == basis and clock["usage_ref"] == point["usage_ref"], "audit_clock")
    if timed:
        elapsed = 0
        for worker, a, b in audit_work(clock, basis):
            elapsed += b - a
            if basis == "human":
                windows.setdefault(worker, []).append((a, b))
        need(type(point["elapsed_ms"]) is int and point["elapsed_ms"] == elapsed, "audit_elapsed")
        minutes = (elapsed + (59999 if batch["rounding"] == "ceil" else 0)) // 60000
    else:
        minutes = clock["minutes"]
    need(type(minutes) is type(point["minutes"]) is int and 0 <= minutes <= 10**15
         and point["minutes"] == minutes, "audit_minutes")


def audit_batch(batch, data, observed, used_clocks):
    audit_fields(batch, ("comparison_id", "conditions_ref", "cohort", "source", "time_basis", "precision",
                         "rounding", "origin", "samples"))
    need(all(batch[k] == data["register"][k] for k in ("comparison_id", "conditions_ref", "cohort", "source")), "audit_scope")
    timed = batch["precision"] == "ms"
    if timed:
        audit_id(batch["origin"])
        need(batch["rounding"] in ("floor", "ceil"), "audit_rounding")
    else:
        need(batch["precision"] == "minutes" and batch["rounding"] is None
             and batch["origin"] is None, "audit_precision")
    windows, seen = {}, set()
    fields = (*AUDIT_CONDITIONS, *AUDIT_USAGE, "usage_ref", "clock_ref", "minutes")
    need(isinstance(batch["samples"], list), "audit_samples")
    for row in batch["samples"]:
        audit_fields(row, ("task", "order", *AUDIT_SIDES))
        task = audit_id(row["task"])
        need(task in observed and task not in seen, "audit_tasks")
        seen.add(task)
        need(row["order"] == observed[task]["order"], "audit_order")
        for side in AUDIT_SIDES:
            uid, point = data["outcomes"][task][side], row[side]
            if uid is None:
                need(point is None, "audit_absent")
                continue
            audit_fields(point, (*fields, "elapsed_ms") if timed else fields)
            need(point["usage_ref"] == uid and all(point[k] == observed[task][k]
                 for k in AUDIT_CONDITIONS), "audit_comparison")
            receipt = data["receipts"][uid]
            need(all(type(point[k]) is type(receipt[k]) and point[k] == receipt[k]
                     for k in AUDIT_USAGE), "audit_receipt")
            cid = audit_id(point["clock_ref"])
            need(cid not in used_clocks and cid in data["clocks"], "audit_clock")
            used_clocks.add(cid)
            audit_clock(batch, point, data["clocks"][cid], windows)
    need(seen == observed.keys(), "audit_tasks")
    for spans in windows.values():
        spans.sort()
        need(all(b <= c for (_, b), (c, _) in zip(spans, spans[1:])), "audit_overlap")


def reconcile(data):
    """Check one comparison bundle without opening evidence references or emitting identifiers."""
    audit_fields(data, ("register", "outcomes", "receipts", "clocks", "batches"))
    register, batches = data["register"], data["batches"]
    observed, counts = audit_plan(register, data["outcomes"], data["receipts"])
    need(isinstance(data["clocks"], dict) and isinstance(batches, list) and 1 <= len(batches) <= 2,
         "audit_batches")
    seen, clocks = set(), set()
    for batch in batches:
        need(isinstance(batch, dict) and batch.get("time_basis") in ("human", "machine")
             and batch["time_basis"] not in seen, "audit_basis")
        seen.add(batch["time_basis"])
        audit_batch(batch, data, observed, clocks)
    owner = register["usage_owner"]
    need(owner in seen and clocks == data["clocks"].keys(), "audit_population")
    times = {}
    for batch in batches:
        result = study(batch, require_time_basis=True)
        basis = batch["time_basis"]
        observed_cost = result["observed"]
        if basis == owner:
            total = sum(observed_cost[s]["total_tokens"] for s in AUDIT_SIDES) if observed else None
            saved = result["paired"]["saved"]
        times[basis] = dict(included=result["included"], excluded=result["excluded"],
                            failed=result["failed"], unpaired=result["unpaired"],
                            overlap="checked" if basis == "human" and observed and
                            batch["precision"] == "ms" else "unknown")
        for side in AUDIT_SIDES:
            cost = observed_cost[side]
            times[basis][side+"_minutes"] = cost["minutes"] if cost["points"] else None
            times[basis][side+"_ms"] = cost.get("elapsed_ms") if cost["points"] else None
    return dict(status="PASS", source=register["source"], benefit="unknown", usage_owner=owner,
                registered=len(register["tasks"]), unique_receipts=len(data["receipts"]),
                total_tokens=total, paired_saved_tokens=saved["total_tokens"] if saved else None,
                times=times, **counts)


READ_PLAN_BUDGET = 1200


def read_plan(root, data, budget=READ_PLAN_BUDGET, *, inventory=None):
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
    if inventory is not None:
        inventory.update({name: hashes[name] for name in sorted(required)})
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


def select_tests(root, data, *, rows=None):
    """Narrow local feedback only. Never modify CI or the required release plan."""
    if rows is None:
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


def cycle_feedback(records, ranked, rows, task, files):
    """Offer one reproducible feedback item, never a choice on behalf of the user."""
    if not ranked or ranked[0][3] not in ("open", "recurrence"):
        return None
    test = ranked[0][4]
    row = rows[test]
    if row["task"] != task or not set(files).intersection((row["implementation"], row["case"].partition("#")[0])):
        return None
    matches = [(i, item) for i, item in enumerate(records)
               if item["test"] == test and item["state"] == "open"]
    if len(matches) != 1 or not run_identity(matches[0][1]):
        return None
    i, item = matches[0]
    return dict(index=i, id=item["id"], run_id=item["run_id"], test=test)


def cycle_baseline(records, target, rows, digest):
    if not target:
        return None
    i = target["index"]
    need(i < len(records), "cycle_history")
    item = records[i]
    need(all(item.get(k) == target[k] for k in ("id", "run_id", "test")), "cycle_identity")
    identity = {k: item.get(k) for k in ("id", "owner", "symptom", "test", "run_id", "before", "recurrence_of")}
    return digest([records[:i], identity, rows[item["test"]]])


def cycle_before(root, item, marker):
    try:
        lines = proof(root, item["before"]).decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return False
    return lines == [item["id"] + " " + item["run_id"], marker + " FAIL"]


def comparison_start(root, target, records, rows, multiple, allowed):
    if not target:
        return "multiple" if multiple else "no_target"
    if not allowed:
        return "blocked"
    marker = rows[target["test"]]["case"].partition("#")[2]
    return "ready" if cycle_before(root, records[target["index"]], marker) else "invalid_before"


def compare_cycle(root, previous, since, choice, current, records, rows, digest):
    # The independent --since value binds the snapshot, not the surrounding display fields.
    old = load(root, previous)["snapshot"]
    need(since and digest(old) == since and old["protocol"] == "cycle-v1", "cycle_anchor")
    need(choice in ("first", "alternative", "defer"), "cycle_choice")
    need(old["task"] == current["task"], "cycle_scope")
    target = old["target"]
    need(target and old["can_compare"], "cycle_target")
    i, count = target["index"], old["count"]
    need(len(records) >= count and digest(records[i+1:count]) == old["tail"] and
         cycle_baseline(records, target, rows, digest) == old["baseline"], "cycle_history")
    item = records[i]
    result = dict(choice=choice, state=item["state"], test=target["test"], next_step="reassess")
    marker = rows[target["test"]]["case"].partition("#")[2]
    identity = item["id"] + " " + item["run_id"]
    need(cycle_before(root, item, marker), "cycle_before")
    if current["paused"]:
        result["next_step"] = "wait_for_resume"
        return result
    need(old["scope"] == current["scope"], "cycle_scope")
    if (not current["can_compare"] or current["external"] != old["external"] or count != len(records)
            or current["attention"] > (item["state"] != "closed")
            or current["findings"] > (item["state"] != "closed")):
        return result
    if choice == "defer":
        need(item["state"] == "open", "cycle_deferred")
        result["next_step"] = "deferred"
        return result
    if item["state"] == "open":
        result["next_step"] = "reproduce"
        return result
    # Reuse lessons' verdict and identity checks. Require run-specific receipts for v8 comparisons.
    binding = " ".join((identity, choice, since, current["work"]))
    after = proof(root, item["after"]).decode("utf-8-sig").splitlines()
    need(after == [binding, marker + " PASS"], "cycle_result")
    if item["state"] == "review":
        result["next_step"] = "independent_review"
        return result
    review = proof(root, item["review"]).decode("utf-8-sig").splitlines()
    need(review == [binding + " APPROVE"] and
         len({item[k]["sha256"] for k in ("before", "after", "review")}) == 3, "cycle_review")
    result["next_step"] = "full_gate"
    return result


def cycle(root, data, since=None, compare=None, *, check_git=False):
    """One offline task assessment. An advisory never accepts changes or updates project state."""
    if __package__:
        from . import evolution as ev
    else:
        import evolution as ev
    need(getattr(ev, "REVIEW_PROTOCOL", None) == REVIEW_PROTOCOL, "review_upgrade_required")
    fields = {"files", "risk", "required", "optional"}
    need(isinstance(data, dict) and fields <= data.keys() <= fields | {"same_session", "choice"}
         and type(data.get("same_session", False)) is bool, "cycle_input")
    need((compare is not None) == ("choice" in data) and
         (compare is None or "same_session" not in data), "cycle_choice")
    need(since is None or re.fullmatch("[0-9a-f]{64}", since), "cycle_anchor")
    changes = {key: data[key] for key in fields}
    files = changes["files"]
    if check_git:
        if __package__:
            from . import portfolio
        else:
            import portfolio
        need(hasattr(portfolio, "cycle_git_scope"), "cycle_git_upgrade_required")
        need(isinstance(files, list) and all(isinstance(n, str) for n in files), "cycle_input")
        observed = portfolio.cycle_git_scope(root, files)
    request = dict(files=files, risk=data["risk"])
    def policy_state():
        return [sha(raw(root, n)) if path(root, n).exists() else None for n in
                ("deploy/config/governance.json", "deploy/config/quality.json",
                 "deploy/config/quality.example.json", "docs/engineering/PROFILE.md")]
    policy = policy_state()
    if check_git and observed[3]:
        # Ordinary feedback is already a required original. Mapped implementation,
        # test or practice inputs must also participate in normal test selection.
        ledger = "IMPROVEMENTS.json"
        routes = roadmap(root, verify=False)
        inputs = ev.practice_inputs(root, routes)
        need(not any(ledger.casefold() == name.casefold() for test, row in routes.items()
                     for name in ev.primary_files(row).union(inputs.get(test, ()))), "cycle_git_incomplete")
        need(request["risk"] in ev.LEVELS, "evolution_risk")
        request["risk"] = max(request["risk"], ev.profile(root, [ledger])[3])
    project = ev.evolve(root, request)
    task = project["active_task"]
    need(task and project["task"] == task, "cycle_task")
    risk = project["risk_floor"]
    controls = ["deploy/config/governance.json", "deploy/config/quality.json",
                "deploy/config/quality.example.json", "EVOLUTION.json", "EVOLUTION_INPUTS.json", "FRONTIER.json"]
    controls = [n for n in controls if path(root, n).exists()]
    need(isinstance(data["required"], list), "reading_list")
    reading = dict(changes, risk=risk, required=data["required"] + controls)
    inventory = {}
    plan = read_plan(root, reading, inventory=inventory)
    rows = roadmap(root, verify=False)
    meta = {}
    notes = lessons(root, rows, evidence_meta=meta)
    name = "IMPROVEMENTS.json"
    payload = raw(root, name) if path(root, name).exists() else b"[]"
    need(sha(payload) == meta["digest"], "feedback_drift")
    records = json.loads(payload.decode("utf-8-sig"), object_pairs_hook=unique)
    info, ranked = assess(root, task, rows, notes, meta, {"files": files})
    target = cycle_feedback(records, ranked, rows, task, files)
    if target and (len(ranked) != 1 or project["attention"] != 1):
        target = None
    digest = ev.digest
    action = project["next_step"]
    can_compare = (action not in ("confirm_task", "wait_for_resume", "review_policy", "map_tests")
                   and plan["reason"] not in ("blocked", "missing_phase", "invalid_route", "unmapped")
                   and info["external"] in ("current", "not_supplied"))
    mutable = {path(root, n).resolve().relative_to(root).as_posix() for n in files}
    rules = {n for n in inventory if n.split("/")[-1] == "AGENTS.md"}
    fixed = rules | set(controls) | set(data["required"]) | {
        "TASK_CONTEXT.md", "TASK_INDEX.md", "CONTEXT.md", "ROADMAP.md", "VERSION"}
    fixed |= set(inventory) - mutable
    fixed.discard("IMPROVEMENTS.json")
    protected = {n: h for n, h in inventory.items() if n in fixed}
    scope = digest([task, changes, project["profile"], risk, protected])
    if check_git:
        # Bind the opt-in and HEAD, not the mutable status of files being repaired.
        scope = digest([scope, "git-worktree-v1", observed[0]])
    work = digest({n: h for n, h in inventory.items() if n != "IMPROVEMENTS.json"})
    snapshot = dict(protocol="cycle-v1", task=task, scope=scope, work=work, target=target, count=len(records),
                    baseline=cycle_baseline(records, target, rows, digest),
                    tail=digest(records[target["index"]+1:]) if target else None,
                    can_compare=can_compare, paused=action == "wait_for_resume",
                    attention=project["attention"], findings=len(ranked),
                    external=info["external"], inputs=digest([project, plan["fingerprint"], info]))
    fingerprint = digest(snapshot)
    local = "full" if ranked or project["local"] == "full" or not can_compare else "targeted"
    report = dict(status="ADVISORY", task=task, risk=risk, local=local, full_gate_required=True,
                  fingerprint=fingerprint, next_step=action, snapshot=snapshot)
    if check_git:
        report["git_paths"] = observed[2]
    if ranked:
        # can_compare also controls validation after closing the last open item.
        # A new comparison additionally requires a single eligible opening target.
        multiple = (len(ranked) > 1 or project["attention"] > 1
                    or sum(r["state"] == "open" for r in records) > 1)
        report["comparison_start"] = comparison_start(root, target, records, rows, multiple, can_compare)
        report["advice"] = dict(total=len(ranked), **card(ranked[0]))
        if action not in ("wait_for_resume", "confirm_task", "review_policy"):
            report["next_step"] = "choose"
    if project["attention"]:
        signal = project["signals"][0]
        report["practice"] = {k: signal[k] for k in ("test", "action", "reasons") if k in signal}
    if compare is not None:
        report["comparison"] = compare_cycle(root, compare, since, data["choice"], snapshot,
                                              records, rows, digest)
        report["next_step"] = report["comparison"]["next_step"]
    # Use the final stability observation itself to decide whether to defer reading.
    repeat = compare is None and data.get("same_session") and since == fingerprint and local == "targeted"
    final_input = dict(reading, since=plan["fingerprint"], same_session=True) if repeat else reading
    need(policy_state() == policy and ev.evolve(root, request) == project, "cycle_drift")
    final_plan = read_plan(root, final_input)
    need(final_plan["fingerprint"] == plan["fingerprint"], "cycle_drift")
    if check_git:
        need(portfolio.cycle_git_scope(root, files) == observed, "cycle_git_drift")
    if repeat and final_plan["mode"] == "targeted":
        del report["snapshot"]
        report["unchanged"] = True
    plan = final_plan
    report["reading"] = {k: plan[k] for k in ("mode", "reason", "deferred_files", "deferred_chars")}
    report["reading"]["fingerprint"] = plan["fingerprint"]
    report["cases"] = len(plan["cases"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices="check brief cycle advise status evolve propose metrics study reconcile read-plan exchange import-trace select trace adopt modules revisions system claims dependencies recovery".split())
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--input")
    parser.add_argument("--release")
    parser.add_argument("--require-cohort", action="store_true", help="metrics: require kit/project group")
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
    parser.add_argument("--offset", type=int, help="advise: continue with --since")
    parser.add_argument("--fingerprints", action="store_true", help="modules: emit a rule snapshot")
    parser.add_argument("--check-git", action="store_true", help="cycle: check paths against a trusted Git worktree")
    parser.add_argument("--compare", metavar="FILE", help="modules: compare rules, cycle: compare a pinned start report")
    args = parser.parse_args()
    try:
        return dispatch(args)
    except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, RuntimeError):
        if args.command not in ("check", "status") or __name__ != "__main__":
            raise
        # Legacy consumers require the exact status/reason object on stdout.
        print(json.dumps({"advice": card(("P0", 0, 0, "gate", ""))},
                         ensure_ascii=False, separators=(",", ":")), file=sys.stderr)
        raise


def dispatch(args):
    root = args.root.resolve()
    cmd = args.command
    need(not args.require_cohort or cmd == "metrics", "cohort_option")
    need(not args.require_time_basis or cmd in ("metrics", "study"), "time_basis_option")
    need(not args.require_elapsed_ms or cmd in ("metrics", "study"), "elapsed_option")
    need(args.expect_feedback_sha256 is None or cmd == "check", "feedback_digest_option")
    need(args.release is None or cmd in ("check", "status"), "release_option")
    need(args.offset is None or cmd == "advise", "offset_option")
    need(not args.check_git or cmd == "cycle", "cycle_git_option")
    if cmd == "cycle":
        need(args.input and args.task is None and args.budget is None and not args.fingerprints
             and not args.require_contracts, "cycle_option")
        return cycle(root, load(root, args.input), args.since, args.compare, check_git=args.check_git)
    if cmd == "advise":
        need(args.task is None and not args.fingerprints and args.compare is None
             and not args.require_contracts, "advice_option")
        scope = load(root, args.input) if args.input is not None else None
        need(args.input is None or isinstance(scope, dict), "advice_scope")
        return advise(root, scope,
                      1200 if args.budget is None else args.budget, args.since, args.offset or 0)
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
    need(cmd != "reconcile" or args.budget is None, "budget_option")
    need(cmd != "reconcile" or args.input is not None, "audit_input")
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
    if cmd == "reconcile":
        return reconcile(load(root, args.input))
    if cmd in ("metrics", "study"):
        timing = dict(require_elapsed=args.require_elapsed_ms, require_time_basis=args.require_time_basis)
        data = load(root, args.input)
        if cmd == "metrics":
            return metrics(data, require_cohort=args.require_cohort, **timing)
        return study(data, **timing)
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
        report = gate(root, release, expect_feedback_sha256=args.expect_feedback_sha256, include_advice=True)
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
        report = gate(root, release, include_advice=True)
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
            report["advice"] = card(("P0", 0, 0, "gate", ""))
        return report
    data = load(root, args.input)
    if cmd == "system" and args.require_contracts:
        need(data.get("rollback_mode") == "online", "online_contract_required")
    return getattr(portfolio, cmd)(root, data)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        result = main()
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        sys.exit(int(result.get("status") == "FAIL"))
    except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, RuntimeError) as error:
        print(json.dumps(dict(status="FAIL", reason=str(error) if type(error) is ValueError
                              else type(error).__name__)))
        sys.exit(1)

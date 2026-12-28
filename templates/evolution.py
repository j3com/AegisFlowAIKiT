"""Read-only, project-scoped learning. No external commands, writes or network."""
import datetime as dt
import json
from functools import lru_cache
from pathlib import Path, PurePosixPath
from importlib.util import module_from_spec, spec_from_file_location
import re
import unicodedata

if __package__:
    from . import context_check as context, lifecycle as lc
    from . import frontier
else:
    import context_check as context
    import lifecycle as lc
    import frontier

REVIEW_PROTOCOL = 2
SOURCES = frontier.SOURCES

need = lc.need
LEVELS = ("L0", "L1", "L2", "L3", "L4")
MODES = ("light", "standard", "strict")
STACKS = {"general", "web", "android", "robot", "backend", "embedded"}
ROLES = {"android-robot", "android-remote", "robot-edge", "robot-platform", "robot-simulation"}
HEX = re.compile("[0-9a-f]{64}")
TTL = 90
LEDGER = "EVOLUTION.json"
PROFILE = "docs/engineering/PROFILE.md"
# Unicode letters or symbols which explicitly represent a filler or a blank.
BLANK_GLYPHS = frozenset("\u115f\u1160\u2800\u3164\uffa0")


def digest(value):
    return lc.sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def optional(root, name, default):
    return lc.load(root, name) if lc.path(root, name).exists() else default


def path_risk(files, policy, declaration):
    # Load the checker paired with this trusted script, never code under --root.
    here = Path(__file__).resolve().parent
    folder = here.parent if here.name == "scripts" else here
    target = lc.path(folder, "deploy/risk.py")
    need(target.is_file(), "risk_upgrade_required")
    spec = spec_from_file_location("evolution_risk", target)
    rules = module_from_spec(spec)
    spec.loader.exec_module(rules)
    conflict = False
    if policy:
        need(hasattr(rules, "command_issues") and hasattr(rules, "visual_patterns"), "risk_upgrade_required")
        need(not rules.command_issues(policy), "evolution_policy")
        rules.visual_patterns(policy)
        conflict = bool(declaration and rules.policy_issues(declaration, policy))
    configured = rules.path_rules(policy, "risk_paths")
    rules.path_rules(policy, "impact_paths")
    levels = [rules.classify(name) for name in files]
    levels.extend(level for level, patterns in configured.items()
                  if any(rules.matches(name, patterns) for name in files))
    return max(levels, default="L2"), conflict


def checked_text(raw, reason="non_text"):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(reason) from None
    # Newlines, tabs and form feeds are legal source whitespace. A BOM or
    # zero-width formatting by itself does not provide any readable evidence.
    need(not re.search(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]", text)
         and any(ch not in BLANK_GLYPHS and unicodedata.category(ch)[0] in "LNPS" for ch in text), reason)
    return text


def quality_policy(root, declaration):
    # Match deploy/kit_core.config("quality"). Never hide a broken override.
    for name in ("quality.json", "quality.example.json"):
        path = "deploy/config/" + name
        if lc.path(root, path).is_file():
            policy = lc.load(root, path)
            need(isinstance(policy, dict) and policy.get("mode") in MODES
                 and policy.get("minimum_risk") in LEVELS, "evolution_profile")
            return name, policy
    # The kit itself and minimal, pre-install project descriptions have no verifier.
    need("verify_sha256" not in declaration, "missing_quality")
    return None, {}


def project_sources(stack, extra, roles):
    topics = dict(android="android", web="web", robot="ros2", backend="backend", embedded="embedded")
    stacks = [stack, extra]
    if roles:
        stacks.append("robot")
    if any(role.startswith("android-") for role in roles):
        stacks.append("android")
    sources = list(dict.fromkeys(topics[key] for key in stacks if key in topics))
    sources += ["agent-evals", "harness", "ssdf"]
    need(set(sources) <= SOURCES.keys(), "frontier_upgrade_required")
    return sources


def profile(root, files):
    name = "deploy/config/governance.json"
    declaration = optional(root, name, {})
    stack, mode, floor, extra = "unknown", "standard", "L0", None
    if lc.path(root, name).exists():
        need(isinstance(declaration, dict) and declaration.get("format") == 52, "evolution_profile")
        stack, extra = declaration.get("stack"), declaration.get("profile")
        mode, floor = declaration.get("mode"), declaration.get("minimum_risk")
        need(isinstance(stack, str) and stack in STACKS
             and (extra is None or isinstance(extra, str) and extra in STACKS)
             and mode in MODES and floor in LEVELS, "evolution_profile")
    elif lc.path(root, "tools/candidate.json").is_file() and lc.path(root, "templates/lifecycle.py").is_file():
        stack, mode, floor = "kit", "strict", "L3"
    source, policy = quality_policy(root, declaration)
    mode = max(mode, policy.get("mode", mode), key=MODES.index)
    content = checked_text(lc.raw(root, PROFILE)).replace("\r\n", "\n") if lc.path(root, PROFILE).exists() else ""
    declared = declaration.get("roles", [])
    need(isinstance(declared, list) and all(isinstance(role, str) and role in ROLES for role in declared)
         and len(set(declared)) == len(declared), "evolution_profile")
    # Keep old project guides useful, even if a hand-maintained guide omits a declared role.
    documented = re.findall(r"(?m)^- ([a-z-]+) · ", context.outside_fences(content))
    roles = sorted(set(declared) | ROLES.intersection(documented))
    hardware = bool(roles or {stack, extra} & {"robot", "embedded"})
    floor = max(floor, policy.get("minimum_risk", floor), "L3" if hardware else "L0")
    project = dict(stack=stack, roles=roles, mode=mode, minimum_risk=floor)
    if extra is not None:
        project["profile"] = extra
    # Preserve the original digest for projects with no quality file, including the kit.
    inputs = [declaration, content, policy]
    if source:
        inputs.append(source)
    detected, conflict = path_risk(files, policy, declaration)
    if conflict:
        project["policy_conflict"] = True
    return project, project_sources(stack, extra, roles), digest(inputs), detected, source


def evidence(root, ref, reason="non_text"):
    need(isinstance(ref, dict) and set(ref) == {"file", "sha256"}, "evolution_reference")
    return checked_text(lc.proof(root, ref), reason)


def parse(raw):
    return json.loads(raw, object_pairs_hook=lc.unique)


def experiment(root, entry, today):
    source = entry["source"]
    need(isinstance(source, dict) and set(source) == {"id", "checked", "sha256"}
         and (source["id"] in SOURCES or source["id"] == "project") and HEX.fullmatch(source["sha256"]), "evolution_source")
    try:
        when = dt.date.fromisoformat(source["checked"])
    except (ValueError, TypeError):
        raise ValueError("evolution_date") from None
    need(when.isoformat() == source["checked"] and when <= today, "evolution_date")
    if source["id"] == "project":
        need(source["sha256"] == entry["basis"], "evolution_source")
    rule = entry["practice"]
    need(rule["file"].endswith(".md"), "evolution_practice")
    evidence(root, rule, "evolution_practice")
    result = parse(evidence(root, entry["evaluation"]))
    need(set(result) == {"test", "marker", "basis", "previous", "source", "practice", "cases", "verdict"}
         and result["source"] == source and result["previous"] == entry["previous"]
         and result["test"] == entry["test"] and result["basis"] == entry["basis"]
         and HEX.fullmatch(entry["basis"]) and result["practice"] == rule["sha256"]
         and isinstance(result["verdict"], str) and len(result["verdict"].strip().splitlines()) == 1
         and lc.passed_case(result["verdict"].encode(), result["marker"]),
         "evolution_regression")
    cases = result["cases"]
    need(isinstance(cases, list) and 2 <= len(cases) <= 1000, "evolution_pairs")
    seen, labels, fixed = set(), set(), 0
    for case in cases:
        need(isinstance(case, dict) and set(case) == {"id", "expect", "before", "after"}
             and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", case["id"]) and case["id"] not in seen
             and case["before"] in ("allow", "block") and case["after"] == case["expect"], "evolution_pairs")
        seen.add(case["id"])
        labels.add(case["expect"])
        fixed += case["before"] != case["after"]
    need(labels == {"allow", "block"} and fixed, "evolution_pairs")
    return dict(pairs=len(seen), corrected=fixed, age_days=(today-when).days, marker=result["marker"])


def review(root, rows, entry, ledger, today, *, signed):
    fields = {"test", "action", "previous"}
    action, test = entry["action"], entry["test"]
    prior = ledger.get(test, {})
    need(test in rows and "previous" in entry and entry["previous"] == prior.get("hash"), "evolution_chain")
    if signed:
        fields.update(("owner", "reviewer"))
        need(lc.independent_review(entry["owner"], entry["reviewer"]), "self_review")
    if action == "adopt":
        fields.update(("basis", "source", "evaluation", "practice"))
    else:
        need(action == "withdraw" and prior.get("action") == "adopt", "evolution_transition")
    need(set(entry) == fields, "evolution_fields")
    return experiment(root, entry, today) if action == "adopt" else {}


def practice_inputs(root, rows):
    """Project-owned, bounded and exact. No glob expansion or import discovery."""
    table = optional(root, "EVOLUTION_INPUTS.json", {})
    need(isinstance(table, dict) and table.keys() <= rows.keys(), "evolution_inputs")
    result = {}
    for test, names in table.items():
        need(isinstance(names, list) and 1 <= len(names) <= 16, "evolution_inputs")
        row = rows[test]
        reserved = {row["implementation"].casefold(), row["case"].partition("#")[0].casefold(),
                    "evolution_inputs.json"}
        for name in names:
            need(isinstance(name, str) and name.casefold() not in reserved
                 and not any(ch in name for ch in "*?[]")
                 and PurePosixPath(name).name.casefold() != "agents.md", "evolution_inputs")
            lc.path_parts(name)
            reserved.add(name.casefold())
        result[test] = frozenset(names)
    return result


def primary_files(row):
    return {row["implementation"], row["case"].partition("#")[0]}


def rules_for(names):
    return {str(p/"AGENTS.md") for name in names for p in PurePosixPath(name).parents}


def ledger_identity(root):
    """Compare only local paths, reserving the name even before the first append."""
    ledger = lc.path(root, LEDGER)
    present = ledger.is_file()

    @lru_cache(maxsize=None)
    def matches(name):
        if name.casefold() == LEDGER.casefold():
            return True
        if not present:
            return False
        path = lc.path(root, name)
        return path.is_file() and path.samefile(ledger)

    return matches


def feedback_files(records):
    """Only the evidence references verified by lifecycle.lessons are binding."""
    yield "IMPROVEMENTS.json"
    for record in records:
        yield record["before"]["file"]
        if record["state"] != "open":
            yield record["after"]["file"]
        if record["state"] == "closed":
            yield record["review"]["file"]


def practice_files(row, extra):
    names = primary_files(row).union(extra)
    return names | rules_for(names)


def dependency_hits(rows, inputs, files, ledger):
    """Match reported changes, including deletion of a previous declaration."""
    folded = {name.casefold() for name in files}
    hits = {test for test, names in inputs.items() if any(n.casefold() in folded for n in names)}
    if "evolution_inputs.json" in folded:
        # The old list may be gone. Recompute known practices from the ledger.
        hits.update(inputs.keys() | ledger.keys())
    guides = {n for n in folded if PurePosixPath(n).name == "agents.md"}
    affected = set()
    if guides:
        for test, row in rows.items():
            related = primary_files(row).union(inputs.get(test, ())) - {"", "-"}
            if any(rule.casefold() in guides for rule in rules_for(related)):
                affected.add(test)
        # Rules affect risk even before the first practice. Do not select
        # additional historical files merely to classify a guide change.
        hits.update(affected.intersection(ledger.keys() | inputs.keys()))
    return hits, affected


def reported_paths(root, files):
    """Retain the reported spelling of deletions. Resolve only existing names."""
    result = {}
    for name in set(files):
        path = lc.path(root, name)
        result[name] = path.resolve().relative_to(root).as_posix() if path.exists() else name
    return result


def mapped_spellings(root, spellings, rows):
    """Match either spelling only when the checkout resolves it to a reported path."""
    names = set(spellings) | set(spellings.values())
    folded = {name.casefold() for name in names}
    alternatives = {name for row in rows.values() for name in primary_files(row)
                    if name not in names and name.casefold() in folded}
    aliases = reported_paths(root, alternatives)
    return {**spellings, **{name: actual for name, actual in aliases.items() if actual in names}}


def adjacent_tests(spellings, gaps, rows, inputs):
    """Match neighbors per route without counting a path as its own neighbor."""
    by_folder = {}
    for raw in gaps:
        if raw.casefold() == "evolution_inputs.json" or PurePosixPath(raw).name.casefold() == "agents.md":
            continue
        name = spellings[raw]
        by_folder.setdefault(PurePosixPath(name.casefold()).parent, set()).add(name)
    affected = set()
    if by_folder:
        for test, row in rows.items():
            names = primary_files(row).union(inputs.get(test, ())) - {"", "-"}
            related = {spellings.get(name, name) for name in names}
            for name in related:
                changes = by_folder.get(PurePosixPath(name.casefold()).parent)
                if changes and not changes.issubset(related):
                    affected.add(test)
                    break
    return affected


def review_paths(root, paths, rows, inputs, matches, proposed, affected):
    """Risk includes reviewed implementations. Test selection stays on the raw change list."""
    risks = paths.copy()
    reviewed = set()
    for test, row in rows.items():
        impl = row["implementation"]
        if impl in paths or test in matches or test == proposed or test in affected:
            risks.update(inputs.get(test, ()))
            if impl not in ("", "-"):
                risks.add(impl)
                # Cross-task alerts use declarations only, never historical files.
                if matches.get(test) != "project" or test == proposed or test in affected:
                    reviewed.add(impl)
        if test == proposed:
            reviewed.update(primary_files(row) - {"", "-"})
            reviewed.update(inputs.get(test, ()))
    risks.update(reviewed)
    risks.update(reported_paths(root, reviewed).values())
    return risks


def scope(root, requested, files, rows, hits):
    active, paused, legacy, indexed = None, False, False, None
    if lc.path(root, "TASK_CONTEXT.md").exists() or lc.path(root, "TASK_INDEX.md").exists():
        # A historical scope may be reviewed but may never replace the active task.
        active = lc.brief(root, None, 512, None)["task"]
        handoff = context.inspect(root, reading=True)
        for issue in handoff["issues"]:
            need(issue["code"] == "missing_phase", issue["code"])
        legacy = bool(handoff["issues"])
        paused = handoff["blocked"]
        need("task_ids" in handoff, "handoff_upgrade_required")
        indexed = frozenset(handoff["task_ids"])
        if requested and requested != active:
            need(any(row["task"] == requested for row in rows.values()), "unknown_or_duplicate_task")
    task = requested or active
    changed = set(files)
    paths = {r["implementation"] for test, r in rows.items()
             if (test in hits or r["task"] in (task, active) or r["case"].partition("#")[0] in changed)
             and r["implementation"] not in ("", "-")}
    return task, active, paused, legacy, indexed, paths | changed


def saved_reports(root, names, observations, now):
    need(isinstance(names, list) and len(names) <= len(SOURCES), "evolution_observation")
    reports = {}
    for name in names:
        need(isinstance(name, str) and name, "evolution_observation")
        need(hasattr(frontier, "validate_report"), "frontier_upgrade_required")
        report = frontier.validate_report(lc.load(root, name), now)
        key = report["id"]
        need(key not in reports and key not in observations, "evolution_observation")
        reports[key] = report
    return reports


def registered_sources(root, now):
    """The approved page digest and the bytes of a local observation are distinct."""
    table = optional(root, "FRONTIER.json", {})
    need(isinstance(table, dict) and table.keys() <= SOURCES.keys(), "evolution_observation")
    approved, pinned = {}, {}
    for key, entry in table.items():
        digest = entry.get("sha256") if isinstance(entry, dict) else entry
        need(isinstance(digest, str) and HEX.fullmatch(digest), "evolution_observation")
        approved[key] = digest
        if isinstance(entry, str):
            continue
        ref = entry.get("report")
        need(set(entry) == {"sha256", "report"} and isinstance(ref, dict) and set(ref) == {"file", "sha256"}
             and isinstance(ref["file"], str) and ref["file"]
             and isinstance(ref["sha256"], str) and HEX.fullmatch(ref["sha256"]), "evolution_observation")
        need(hasattr(frontier, "validate_report"), "frontier_upgrade_required")
        path = lc.path(root, ref["file"])
        need(path.is_file(), "missing_or_large_file")
        need(path.stat().st_nlink == 1, "link")
        report = frontier.validate_report(parse(evidence(root, ref)), now)
        need(report["id"] == key, "frontier_report")
        pinned[key] = report
    return approved, pinned


class SourceChecks:
    """Combine reviewed project receipts and observations for this invocation."""
    def __init__(self, root, observations, names, now):
        self.observations = observations
        # Check pinned file identities before a transient input can name the same file.
        self.approved, self.pinned = registered_sources(root, now)
        self.supplied = saved_reports(root, names, observations, now)

    def issues(self, source):
        key, expected = source["id"], source["sha256"]
        if key == "project":
            return []
        if key not in self.approved:
            return ["source_missing"]
        # A newer matching observation may not erase another unresolved change.
        reports = [items[key] for items in (self.pinned, self.supplied) if key in items]
        if (self.approved[key] != expected or self.observations.get(key, expected) != expected
                or any(r["status"] == "changed" or r["sha256"] not in (None, expected) for r in reports)):
            return ["source_changed"]
        if any(not r["sha256"] for r in reports):
            return ["source_unconfirmed"]
        if any(r["checked"].isoformat() < source["checked"] for r in reports):
            return ["report_older"]
        return []


def source_alerts(ledger, checks):
    """Check the latest adoption for every test before filtering by task."""
    alerts = {}
    for test, entry in ledger.items():
        if entry["action"] != "adopt":
            continue
        issues = checks.issues(entry["source"])
        if entry["age_days"] > TTL:
            issues.append("practice_expired")
        if issues:
            alerts[test] = issues
    return alerts


def source_summary(ledger, alerts, today):
    """Count each active test once, independently of signal pagination."""
    summary = {}
    for test, entry in ledger.items():
        if entry["action"] != "adopt":
            continue
        key = entry["source"]["id"]
        expiry = (today + dt.timedelta(days=TTL + 1 - entry["age_days"])).isoformat()
        group = summary.setdefault(key, dict(active=0, due=0, first_expiry=expiry))
        group["active"] += 1
        group["due"] += int(test in alerts)
        group["first_expiry"] = min(group["first_expiry"], expiry)
    return summary


def practice_advice(item, row, prior, *, adjacent, conflict):
    """Choose a reusable practice only after the current basis is available."""
    if not prior:
        item["action"] = "regress" if item["occurrences"] else "evaluate"
    elif prior["action"] == "withdraw":
        item["action"] = "withdrawn"
    else:
        reasons = item.get("reasons", [])
        if adjacent:
            reasons.append("unmapped_neighbor")
        if conflict:
            reasons.append("policy_conflict")
        if prior["basis"] != item["basis"] or prior["marker"] != row["case"].partition("#")[2]:
            reasons.append("basis_changed")
        if reasons:
            item.update(action="recheck", reasons=reasons)
        else:
            item.update(action="consult", practice=prior["practice"]["file"], source=prior["source"]["id"])


def evolve(root, data):
    need(getattr(lc, "REVIEW_PROTOCOL", None) == REVIEW_PROTOCOL, "review_upgrade_required")
    fields = {"task", "files", "risk", "limit", "offset", "proposal", "observations", "source_reports", "source_review"}
    need(isinstance(data, dict) and set(data) <= fields and isinstance(data.get("source_review", False), bool),
         "evolution_request")
    task, files, risk = data.get("task"), data.get("files", []), data.get("risk", "L0")
    limit, observations = data.get("limit", 5), data.get("observations", {})
    need(type(limit) is int and 1 <= limit <= 30, "evolution_limit")
    offset = data.get("offset", 0)
    need(type(offset) is int and offset >= 0, "evolution_offset")
    need(risk in LEVELS, "evolution_risk")
    need("task" not in data or (lc.ROUTE_ID.fullmatch(task) and task.startswith(("TASK-", "KIT-"))),
         "evolution_task")
    need(isinstance(files, list) and all(isinstance(n, str) for n in files), "evolution_files")
    spellings = reported_paths(root, files)
    need(isinstance(observations, dict) and all(k in SOURCES and HEX.fullmatch(v) for k, v in observations.items()),
         "evolution_observation")
    now = dt.datetime.now(dt.timezone.utc)
    source_checks = SourceChecks(root, observations, data.get("source_reports", []), now)
    # Verify the structure globally. Open implementation and case files only for
    # matching advice. The separate release gate still checks every verified row.
    rows = lc.roadmap(root, verify=False)
    inputs = practice_inputs(root, rows)
    spellings = mapped_spellings(root, spellings, rows)
    changed = set(spellings) | set(spellings.values())
    records = optional(root, "IMPROVEMENTS.json", [])
    feedback = lc.lessons(root, rows)
    need(records == optional(root, "IMPROVEMENTS.json", []), "feedback_drift")
    originals = {item["id"]: item for item in records}
    by_test = {}
    for key, item in feedback.items():
        by_test.setdefault(item["test"], []).append(key)
    today = now.date()
    ledger = {}
    history = optional(root, LEDGER, [])
    need(isinstance(history, list), "evolution_ledger")
    for ref in history:
        entry = parse(evidence(root, ref))
        result = review(root, rows, entry, ledger, today, signed=True)
        ledger[entry["test"]] = dict(entry, hash=ref["sha256"], **result)

    def unresolved(test):
        return [k for k in by_test.get(test, []) if feedback[k]["state"] != "closed"]

    hits, rule_hits = dependency_hits(rows, inputs, changed, ledger)
    task, active, paused, legacy, indexed, paths = scope(root, task, changed, rows, hits)
    proposal = data.get("proposal")
    proposed = proposal.get("test") if isinstance(proposal, dict) else None
    target = rows.get(proposed, {}).get("task")
    other_task = active is not None and (task != active or target not in (None, active))
    scoped = bool(paths or any(row["task"] == task for row in rows.values()))
    selected = lc.select_tests(root, data) if files else None
    gaps = set(selected["unmapped"]) if selected else set()
    adjacent = adjacent_tests(spellings, gaps, rows, inputs)

    # Select signals before computing risk. An auxiliary input can raise the
    # floor, but never expands the paths eligible for local-only test selection.
    scopes = {PurePosixPath(n).parent for n in paths} - {PurePosixPath(".")}
    alerts = source_alerts(ledger, source_checks)
    matches = {}
    for test, row in rows.items():
        keys = by_test.get(test, [])
        prior = ledger.get(test)
        impl = row["implementation"]
        if changed & primary_files(row):
            match = "file"
        elif test in hits:
            match = "input"
        elif task and row["task"] == task:
            match = "task"
        elif test == proposed:
            match = "proposal"
        elif impl in paths:
            match = "shared"
        elif PurePosixPath(impl).parent in scopes or (prior and test in adjacent):
            match = "directory"
        elif not scoped or unresolved(test) or test in alerts:
            match = "project"
        else:
            continue
        if keys or prior or match in ("file", "input", "task", "proposal"):
            matches[test] = match
    risk_paths = review_paths(root, paths, rows, inputs, matches, proposed, adjacent | rule_hits)
    project, sources, declaration, detected, policy_source = profile(root, risk_paths)
    floor = max(project["minimum_risk"], risk, detected)
    conflict = project.get("policy_conflict", False)

    # Recompute after each change. Never rely on a cached assessment or execute a rule.
    checksums = {}

    @lru_cache(maxsize=4)
    def read_case(name):
        # Reuse a few adjacent mappings within this invocation only. Validate and
        # hash the same bytes; re-reading an evicted file must not change its basis.
        raw = lc.raw(root, name)
        checksum = lc.sha(raw)
        need(checksums.setdefault(name, checksum) == checksum, "evolution_drift")
        return checked_text(raw)

    def file_digest(name):
        if name not in checksums:
            if lc.path(root, name).exists():
                raw = lc.raw(root, name)
                checked_text(raw)
                checksums[name] = lc.sha(raw)
            else:
                checksums[name] = None
        return checksums[name]

    @lru_cache(maxsize=None)
    def require_input(name):
        path = lc.path(root, name)
        # Windows can open a differently cased alias (or a short filename).
        # Classifying that spelling instead of MotorControl.py can lower risk.
        need(path.is_file() and path.resolve().relative_to(root).as_posix() == name
             and path.stat().st_nlink == 1, "evolution_inputs")

    # Appending must preserve every pinned observation, even another test's.
    # PROFILE is already part of declaration; do not hash its bytes twice.
    is_ledger = ledger_identity(root)
    pinned = any(map(is_ledger, feedback_files(records)))
    project_cycle = pinned or is_ledger(PROFILE)

    @lru_cache(maxsize=None)
    def circular(test):
        return project_cycle or any(map(is_ledger, practice_files(rows[test], inputs.get(test, ()))))

    def basis(test):
        names = practice_files(rows[test], inputs.get(test, ()))
        row = rows[test]
        need(lc.has_case(read_case, row["implementation"], row["case"]),
             "missing_case_"+test)
        extra = inputs.get(test, ())
        for name in extra:
            require_input(name)
        evidence_files = {n:file_digest(n) for n in names}
        need(all(evidence_files[n] for n in extra), "evolution_inputs")
        material = ["evolve-v1", project, declaration, test, row, evidence_files,
                    {key:originals[key] for key in by_test.get(test, [])}]
        if extra:
            material.append(sorted(extra))
        return digest(material)

    assessment = None
    if "proposal" in data:
        stats = review(root, rows, proposal, ledger, today, signed=False)
        test = proposal["test"]
        need(not pinned, "evolution_ledger_dependency")
        if proposal["action"] == "adopt":
            need(indexed is None or target in indexed, "evolution_task_unindexed")
            need(rows[test]["status"] == "verified" and not unresolved(test), "evolution_pending")
            need(stats["marker"] == rows[test]["case"].partition("#")[2], "evolution_regression")
            need(not circular(test) and not is_ledger(proposal["practice"]["file"])
                 and not is_ledger(proposal["evaluation"]["file"]), "evolution_ledger_dependency")
            need(not conflict and test not in adjacent and proposal["basis"] == basis(test) and stats["age_days"] <= TTL
                 and not source_checks.issues(proposal["source"]),
                 "evolution_stale")
        assessment = dict(state="needs_review", test=test, action=proposal["action"], **stats)
        if indexed is not None and target in indexed and target != active:
            assessment["review_task"] = target

    withdrawing = assessment["test"] if assessment and assessment["action"] == "withdraw" else None
    signals = []
    for test, match in matches.items():
        row, keys, prior = rows[test], by_test.get(test, []), ledger.get(test)
        pending = unresolved(test)
        item = dict(test=test, match=match, occurrences=len(keys), previous=prior["hash"] if prior else None,
                    input_count=len(inputs.get(test, ())))
        if keys:
            item["fix"] = (pending or keys)[-1]
        unindexed = indexed is not None and row["task"] not in indexed
        if test in alerts:
            item.update(source=prior["source"]["id"], reasons=alerts[test].copy())
            if not unindexed:
                item["review_task"] = row["task"]
        if unindexed:
            item.setdefault("reasons", []).append("unindexed_task")
        alert_only = match == "project" and test in alerts
        if row["status"] == "verified" and not alert_only and circular(test):
            item["action"] = "resolve"
            item.setdefault("reasons", []).append("ledger_dependency")
        elif pending or unindexed or row["status"] != "verified":
            item["action"] = "resolve"
        elif test == withdrawing:
            item["action"] = "resolve"
            item.setdefault("reasons", []).append("withdrawal_pending")
        elif alert_only:
            # An alert is not permission to open unrelated historical material.
            item["action"] = "recheck"
        elif withdrawing:
            # Shared missing inputs cannot prevent a withdrawal. Do not issue
            # any other advice for reuse until a separate ordinary assessment.
            item["action"] = "recheck"
            item.setdefault("reasons", []).append("review_separately")
        else:
            item["basis"] = basis(test)
            practice_advice(item, row, prior, adjacent=test in adjacent, conflict=conflict)
        signals.append(item)
    order = ("resolve", "recheck", "withdrawn", "consult", "regress", "evaluate")
    relevance = ("file", "input", "task", "proposal", "shared", "directory", "project")
    signals.sort(key=lambda i: (order.index(i["action"]), relevance.index(i["match"]), -i["occurrences"], i["test"]))
    blocked = sum(s["action"] in ("resolve", "recheck") for s in signals)
    need(not offset or offset < len(signals), "evolution_offset")
    stop = offset + limit
    unmapped = len(gaps)
    full = (paused or other_task or legacy or withdrawing or not active or not selected or selected["local"] == "full"
            or blocked or conflict or floor >= "L3" or project["mode"] == "strict"
            or project["stack"] == "unknown" or offset or len(signals) > limit)
    report = dict(status="ADVISORY", task=task, active_task=active, profile=project, risk_floor=floor, sources=sources,
                  policy_source=policy_source,
                  source_checks={key: r["status"] for key, r in source_checks.supplied.items()},
                  next_step=("wait_for_resume" if paused else "confirm_task" if other_task else
                             "review_policy" if conflict else "review_alerts" if blocked else
                             "map_tests" if not rows or unmapped else
                             "scope_changes" if not files else "verify_full" if full else "test_first"),
                  local="full" if full else "targeted", full_gate_required=True, proposal=assessment,
                  signals=signals[offset:stop], deferred=max(0, len(signals)-stop), attention=blocked,
                  next_offset=stop if stop < len(signals) else None, unmapped=unmapped)
    if source_checks.pinned:
        report["pinned_checks"] = {key: r["status"] for key, r in source_checks.pinned.items()}
    if data.get("source_review"):
        report["source_review"] = source_summary(ledger, alerts, today)
    return report

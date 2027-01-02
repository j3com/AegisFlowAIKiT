"""Read local metadata and independently exported reports, never run project scripts."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree

if __package__:
    from . import lifecycle
    from .lifecycle import load, need, path, proof, raw, roadmap, sha, state, text, unique, version
else:
    import lifecycle
    from lifecycle import load, need, path, proof, raw, roadmap, sha, state, text, unique, version


REVIEW_PROTOCOL = 2
ROUTE_ID = getattr(lifecycle, "ROUTE_ID", None)
MODES = ("light", "standard", "strict")


def adopt(root, data):
    level = data["mode"]
    need(level in MODES, "mode")
    names = ["AGENTS.md", "TASK_INDEX.md", "TASK_CONTEXT.md", "CONTEXT.md", "ROADMAP.md",
             "scripts/lifecycle.py", "scripts/portfolio.py"]
    if level != "light":
        names += ["deploy/config/governance.json", "scripts/verify.py", "scripts/context_check.py"]
    if level == "strict":
        names += ["deploy/config/trace.json", "docs/operations/TEMPLATE.md"]
    manifest = ".ai-kit/manifest.json"
    files = load(root, manifest)["files"] if path(root, manifest).exists() else {}
    inventory, conflicts = {}, []
    for name in sorted(set(names) | set(files)):
        p = path(root, name)
        actual = sha(p.read_bytes()) if p.is_file() else None
        inventory[name] = actual
        if actual and files.get(name, {}).get("sha") != actual:
            conflicts.append(name)
    previous = data.get("before", {})
    return dict(mode=level, inventory=inventory, preserve=conflicts,
                missing=[k for k in names if not inventory[k]],
                changed=sorted(k for k in previous.keys() | inventory.keys()
                               if previous and previous.get(k) != inventory.get(k)))


def scopes(root, paths):
    result = []
    for name in paths:
        p = path(root, name)
        need(p.relative_to(root).as_posix() == name, "noncanonical_scope")
        key = name.casefold()+"/"
        need(not any(key.startswith(x) or x.startswith(key) for x in result), "overlapping_scope")
        result.append(key)
    need(result, "empty_scope")


MODULE_SCOPE = "module_rules_v1"


def module_rule_paths(name):
    parts = name.split("/")
    return ["/".join(parts[:i])+"/AGENTS.md" for i in range(1, len(parts)+1)]


def module_changes(root, previous, current):
    """Compare only with a full snapshot. Never treat a delta as a new baseline."""
    need(isinstance(previous, dict) and previous.get("scope") == MODULE_SCOPE, "module_snapshot")
    old = previous.get("modules")
    need(isinstance(old, dict) and old and all(isinstance(n, str) for n in old), "module_snapshot")
    scopes(root, old)
    for name, row in old.items():
        need(isinstance(row, dict) and row.get("mode") in MODES
             and row.get("verify") == ["--module", name]
             and isinstance(row.get("rules"), list) and row["rules"]
             and isinstance(row.get("fingerprint"), str)
             and re.fullmatch("[0-9a-f]{64}", row["fingerprint"]), "module_snapshot")
        # Check historical paths lexically. A removed rule need not exist now.
        rules = row["rules"]
        candidates = module_rule_paths(name)
        need(rules == [candidates[-1]] or
             rules == ["AGENTS.md"]+[n for n in candidates if n in rules], "module_snapshot")
    changed = sorted(name for name, row in current.items() if old.get(name) != row)
    reread = list(dict.fromkeys(rule for name in changed for rule in current[name]["rules"]))
    return dict(scope="module_changes_v1", changed=changed, removed=sorted(old.keys()-current.keys()),
                reread=reread, full_gate_required=True)


def modules(root, data, *, fingerprints=False, previous=None):
    """Keep the original root/leaf listing unless rule tracking is requested."""
    need(not (fingerprints and previous is not None), "module_options")
    tracking = fingerprints or previous is not None
    children = data["modules"]
    scopes(root, [c["path"] for c in children])
    result = {}
    digests = {}

    def rule_digest(name):
        # Shared ancestors are read only once per command, never across calls.
        if name not in digests:
            content = raw(root, name)
            need(content.decode("utf-8-sig").strip(), "no_rules")
            digests[name] = sha(content)
        return digests[name]

    for c in children:
        name = c["path"]
        base = path(root, name)
        need(base.is_dir(), "module_missing")
        mode = c.get("mode", data["mode"])
        need(mode in MODES and data["mode"] in MODES, "mode")
        need(MODES.index(mode) >= MODES.index(data["mode"]), "module_downgrade")
        independent = c.get("independent", False)
        if tracking:
            need(type(independent) is bool, "independent")
        rules = [] if independent is True else ["AGENTS.md"]
        candidates = module_rule_paths(name) if tracking and not independent else [name+"/AGENTS.md"]
        rules.extend(n for n in candidates if path(root, n).exists())
        need(rules, "no_rules")
        entries = [(n, rule_digest(n)) for n in rules]
        row = dict(mode=mode, rules=rules, verify=["--module", name])
        if tracking:
            identity = [MODULE_SCOPE, name, data["mode"], mode, independent, entries]
            row["fingerprint"] = sha(json.dumps(identity, separators=(",", ":")).encode())
        result[name] = row
    if previous is not None:
        return module_changes(root, previous, result)
    if fingerprints:
        return dict(scope=MODULE_SCOPE, modules=result)
    return dict(modules=result)


def order(rows):
    pending = {r["id"]: set(r["needs"]) for r in rows}
    need(pending and len(pending) == len(rows) and all(pending), "duplicate_or_empty")
    done = []
    while pending:
        ready = sorted(k for k, deps in pending.items() if deps.issubset(done))
        need(ready, "cycle_or_missing_dependency")
        for key in ready:
            done.append(key)
            del pending[key]
    return done


def claims(root, data):
    need(getattr(lifecycle, "REVIEW_PROTOCOL", None) == REVIEW_PROTOCOL, "review_upgrade_required")
    tasks = data["tasks"]
    sequence = order(tasks)
    scopes(root, [p for t in tasks for p in t["paths"]])
    need(len({t["branch"].casefold() for t in tasks}) == len(tasks), "branch_conflict")
    merged = {t["id"] for t in tasks if t["state"] == "merged"}
    ready = []
    for task in tasks:
        status = task["state"]
        need(status in ("claimed", "reviewed", "merged") and lifecycle.actor_keys(task["owner"])
             and task["paths"] and task["branch"].strip() not in ("", "main"), "claim")
        if status != "claimed":
            need(lifecycle.independent_review(task["owner"], task["reviewer"]), "self_review")
            proof(root, task["review"])
            if set(task["needs"]) <= merged:
                if status != "merged":
                    ready.append(task["id"])
            else:
                need(status != "merged", "merge_order")
    return dict(order=sequence, ready=sorted(ready, key=sequence.index))


def call(root, *args, strict=False):
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    if strict:
        env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    try:
        p = subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=20, check=True)
    except subprocess.SubprocessError:
        raise ValueError("vcs_command_failed") from None
    need(not strict or not p.stderr, "vcs_incomplete")
    return p.stdout.decode("utf8")


def cycle_git_scope(root, files):
    """Check declared working paths in a trusted Git checkout. Never read old blobs."""
    def git(*args):
        try:
            return call(root, "git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
                        "-c", "core.untrackedCache=false", *args, strict=True)
        except (ValueError, OSError):
            raise ValueError("cycle_git_unavailable") from None

    # Empty prefix only at the root. Reject unborn HEAD and parent repositories.
    revision = git("rev-parse", "--show-prefix", "--verify", "HEAD")
    need(re.fullmatch(r"\n(?:[a-f0-9]{40}|[a-f0-9]{64})\n", revision), "cycle_git_root")
    status = git("status", "--porcelain=v1", "--no-renames", "--ignore-submodules=none", "-z", "-uall")
    rows = status.split("\0")
    need(rows.pop() == "", "cycle_git_status")
    changed = set()
    for row in rows:
        code, name = row[:2], row[3:]
        need(row[2:3] == " " and name and "U" not in code and code not in ("AA", "DD"),
             "cycle_git_status")
        need("D" not in code, "cycle_git_removed")
        need(code == "??" or re.fullmatch("[ AM][ AM]", code) and code != "  ", "cycle_git_status")
        changed.add(name)
    missing = changed.difference(files)
    # The ledger has an independent history check. The caller must assess its
    # risk and any declared route dependencies before allowing implicit use.
    need(not missing or missing == {"IMPROVEMENTS.json"}, "cycle_git_incomplete")
    need(all(path(root, name).is_file() for name in changed), "cycle_git_status")
    return revision.strip(), sha(status.encode()), len(rows), bool(missing)


def xml(data):
    need("<!" not in data, "xml_declaration")
    try:
        return ElementTree.fromstring(data)
    except ElementTree.ParseError:
        raise ValueError("xml_error") from None


def revisions(root, data):
    need(ROUTE_ID is not None, "trace_helper_upgrade_required")
    log = []
    if data["vcs"] == "git":
        def git(*args):
            return call(root, "git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull, *args)
        need(Path(git("rev-parse", "--show-toplevel").strip()).resolve() == root, "git_root")
        head = git("rev-parse", "HEAD").strip()
        dirty = git("status", "--porcelain", "--no-renames", "-z")
        changes = [s[3:] for s in dirty.split("\0") if s]
        base = data.get("base")
        if base:
            need(re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", base), "base")
            git("merge-base", "--is-ancestor", base, head)
        ids = git("rev-list", "--max-count=501", base+".."+head if base else "-1", head).split()
        need(0 < len(ids) <= 500, "empty_or_large_history")
        for oid in ids:
            msg = git("show", "-s", "--format=%B", oid)
            files = git("diff-tree", "--root", "--no-commit-id", "-r", "-m", "--name-only", "-z", oid)
            log.append((oid, msg, sorted(set(files.split("\0"))-{""})))
    else:
        need(data["vcs"] == "svn", "vcs")
        def svn(*args):
            return xml(call(root, "svn", "--non-interactive", "--no-auth-cache", *args, "--xml", "."))
        offline = "info" in data or "status" in data
        info_xml = xml(text(root, data["info"])) if offline else svn("info", "--depth", "infinity")
        status_xml = xml(text(root, data["status"])) if offline else svn("status", "--ignore-externals")
        need(info_xml.tag == "info" and status_xml.tag == "status", "svn_reports")
        info = info_xml.findall("entry")
        need(info and len({e.attrib["revision"] for e in info}) == 1, "mixed_revision")
        head = info[0].attrib["revision"]
        need(re.fullmatch(r"0|[1-9][0-9]*", head), "svn_revision")
        changes = [e.attrib["path"] for e in status_xml.iter("entry")]
        # No network access. The caller exports svn log -v --xml separately.
        report = xml(text(root, data["log"]))
        need(report.tag == "log", "svn_log")
        base = int(data.get("base", int(head)-1))
        seen = set()
        for e in report.findall("logentry"):
            oid = e.attrib["revision"]
            need(re.fullmatch(r"[1-9][0-9]*", oid) and oid not in seen, "svn_revision")
            seen.add(oid)
            need(base < int(oid) <= int(head), "svn_range")
            files = [p.text for p in e.findall("paths/path")]
            need(files and all(files), "svn_verbose_log_required")
            log.append((oid, e.findtext("msg", ""), files))
        need(log and head in {x[0] for x in log}, "svn_log_incomplete")
    records = []
    for oid, msg, files in log:
        ids = sorted(set(ROUTE_ID.findall(msg)))
        if data.get("check"):
            need(re.match(r"[\w-]+(?:\([^)]+\))?!?: \S", msg) and ids, "commit_policy")
        records.append(dict(revision=oid, ids=ids, files=files))
    return dict(revision=head, changes=changes, commits=records,
                source="export" if data["vcs"] == "svn" and offline else "checkout")


CONTRACT_VERSION = 1


def pinned_contract(base, repo, revision):
    """Read regular files from an exact local Git commit without switching the checkout."""
    def git(*args):
        return call(base, "git", "--no-replace-objects", *args).strip()

    need(git("cat-file", "-t", revision) == "commit", "rollback_commit")
    files = {}
    for name in ("VERSION", "rollback-contract.json"):
        row = git("ls-tree", revision, "--", name)
        need(row.startswith(("100644 blob ", "100755 blob ")), "rollback_contract_missing")
        blob = row.split()[2]
        need(0 < int(git("cat-file", "-s", blob)) <= 65536, "rollback_contract_size")
        files[name] = git("cat-file", "blob", blob)
    contract = json.loads(files["rollback-contract.json"], object_pairs_hook=unique)
    need(isinstance(contract, dict) and set(contract) == {"id", "version", "accepts"}
         and contract["id"] == repo["id"] and contract["version"] == files["VERSION"]
         and isinstance(contract["accepts"], dict), "rollback_contract")
    version(contract["version"])
    for allowed in contract["accepts"].values():
        need(isinstance(allowed, list) and allowed and all(isinstance(v, str) for v in allowed)
             and len(set(allowed)) == len(allowed), "rollback_versions")
        for value in allowed:
            version(value)
    return contract["version"], contract["accepts"]


def check_transitions(sequence, current, target):
    """A changed provider can invalidate a consumer already rolled back."""
    def compatible(graph):
        order([dict(id=name, needs=deps) for name, (_, deps) in graph.items()])
        return all(graph[dep][0] in allowed for _, deps in graph.values()
                   for dep, allowed in deps.items())

    need(compatible(target), "rollback_target")
    active = current.copy()
    for name in sequence:
        active[name] = target[name]
        need(compatible(active), "rollback_transition")


def system(root, data):
    mode = data.get("rollback_mode", "order")
    need(mode in ("order", "online"), "rollback_mode")
    repos = data["repos"]
    sequence = order(repos)
    scopes(root, [r["path"] for r in repos])
    versions = {r["id"]: r["version"] for r in repos}
    pins = {}
    for r in repos:
        base = path(root, r["path"])
        need("info" not in r and "status" not in r, "live_checkout_required")
        actual = revisions(base, r)
        need(not actual["changes"] and actual["revision"] == r["pin"]
             and text(base, "VERSION").strip() == r["version"], "repository_drift")
        version(r["version"])
        need(set(r["needs"]) == set(r["accepts"]) and all(
             versions[k] in r["accepts"][k] and isinstance(r["accepts"][k], list)
             for k in r["needs"]), "incompatible")
        rollback = r["rollback"]
        need(rollback != r["pin"] and (r["vcs"] != "git" or len(rollback) == len(r["pin"]))
             and re.fullmatch(
             r"[a-f0-9]{40}|[a-f0-9]{64}" if r["vcs"] == "git" else r"[0-9]+", rollback), "rollback_pin")
        if r["vcs"] == "git":
            call(base, "git", "--no-replace-objects", "merge-base", "--is-ancestor", rollback, r["pin"])
        else:
            need(int(rollback) < int(r["pin"]), "rollback_order")
        pins[r["id"]] = r["pin"]
    result = json.loads(proof(root, data["joint"]), object_pairs_hook=unique)
    need(result == {"pins": pins, "result": "PASS"}, "joint_evidence")
    targets = {repo["id"]: repo["rollback"] for repo in repos}
    rollback = [(name, targets[name]) for name in reversed(sequence)]
    if mode == "online":
        current, target = {}, {}
        for repo in repos:
            need(repo["vcs"] == "git", "rollback_git_required")
            name = repo["id"]
            base = path(root, repo["path"])
            current[name] = pinned_contract(base, repo, repo["pin"])
            need(current[name] == (repo["version"], repo["accepts"]), "rollback_current")
            target[name] = pinned_contract(base, repo, repo["rollback"])
        check_transitions([name for name, _ in rollback], current, target)
    return dict(release=sequence, pins=pins, rollback=rollback,
                rollback_check="online_compatible" if mode == "online" else "unverified")


def python_inventory(lock, licenses):
    """One exact distribution per normalized name for a single target environment."""
    need(isinstance(lock, dict) and set(lock) == {"format", "distributions"}
         and lock["format"] == "python" and isinstance(lock["distributions"], list)
         and lock["distributions"], "python_inventory")
    entries, components = {}, {}
    for entry in lock["distributions"]:
        need(isinstance(entry, dict) and set(entry) == {"name", "version", "license", "source", "sha256"}
             and all(isinstance(v, str) and v and v == v.strip() for v in entry.values()), "python_entry")
        need(re.fullmatch(r"[a-z0-9](?:[a-z0-9._-]*[a-z0-9])?", entry["name"], re.I | re.ASCII),
             "python_name")
        name = re.sub(r"[-_.]+", "-", entry["name"]).lower()
        need(name not in entries, "python_duplicate")
        need(re.fullmatch(r"[0-9]+(?:[.][0-9]+)*(?:(?:a|b|rc)[0-9]+)?(?:[.]post[0-9]+)?(?:[.]dev[0-9]+)?",
                          entry["version"]), "python_version")
        need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", entry["source"])
             and re.fullmatch(r"[a-f0-9]{64}", entry["sha256"]), "python_origin")
        need(isinstance(licenses, list) and entry["license"] in licenses, "license_policy")
        entries[name] = entry
        components[name] = dict(type="library", name=name, version=entry["version"],
                                hashes=[{"alg": "SHA-256", "content": entry["sha256"]}],
                                licenses=[{"license": {"name": entry["license"]}}])
    return components, entries


def dependencies(root, data):
    kind = data.get("format", "npm")
    need(kind in ("npm", "python"), "dependency_format")

    def assets(name):
        content = raw(root, name)
        lock = json.loads(content.decode("utf-8-sig"), object_pairs_hook=unique)
        if kind == "python":
            components, entries = python_inventory(lock, data["licenses"])
            return components, entries, None, sha(content)
        need(isinstance(lock, dict) and "distributions" not in lock
             and lock.get("format", "npm") == "npm", "dependency_format")
        packages = {}
        for key, entry in lock["packages"].items():
            if not key:
                continue
            name = entry.get("name") or key.split("node_modules/")[-1]
            need(isinstance(data["licenses"], list) and name and entry["version"]
                 and entry.get("license") and entry["license"] in data["licenses"], "license_policy")
            packages[key] = dict(type="library", name=name, version=entry["version"],
                                 licenses=[{"license": {"name": entry["license"]}}])
        need(packages, "empty_inventory")
        # Compare complete entries, but keep URLs and lock metadata out of the SBOM.
        entries = {k: json.dumps(v, sort_keys=True) for k, v in lock["packages"].items() if k}
        metadata = {k:v for k, v in lock.items() if k != "packages"}
        return packages, entries, json.dumps([lock["packages"].get(""), metadata], sort_keys=True), sha(content)

    current, entries, metadata, digest = assets(data["lock"])
    old, previous = {}, metadata
    if data.get("previous"):
        need(not path(root, data["lock"]).samefile(path(root, data["previous"])), "dependency_baseline")
        _, old, previous, _ = assets(data["previous"])
    delta = sorted(k for k in entries.keys() | old.keys() if entries.get(k) != old.get(k))
    if metadata != previous:
        delta.insert(0, "")  # npm uses the empty package path for the root.
    need(digest == sha(raw(root, data["lock"])), "lock_changed")
    scan = json.loads(proof(root, data["scan"]), object_pairs_hook=unique)
    need(scan["lock"] == digest and scan["tool"].strip() and scan["result"] == "PASS"
         and scan["findings"] == [], "scan_failed")
    if delta:
        need(isinstance(data.get("approval"), dict), "dependency_review")
        review = json.loads(proof(root, data["approval"]), object_pairs_hook=unique)
        need(review["lock"] == digest and review["changes"] == delta and review["reviewer"].strip()
             and review["result"] == "approved", "dependency_review")
    return dict(changes=delta, sbom=dict(bomFormat="CycloneDX", specVersion="1.5",
                version=1, components=list(current.values())))


def recovery_time(value):
    from datetime import datetime
    # fromisoformat truncates fractional seconds and can normalize invalid offsets.
    need(isinstance(value, str), "drill_time")
    match = re.fullmatch(
        r"(?P<date>[0-9]{4}(?:-?[0-9]{2}-?[0-9]{2}|-?W[0-9]{2}(?:-?[1-7])?))"
        r"[Tt ](?P<time>[0-9]{2}(?::?[0-9]{2}){0,2})"
        r"(?:[.,](?P<fraction>[0-9]{1,6})0*)?"
        r"(?P<zone>Z|[+-][0-9]{2}(?::?[0-5][0-9]){0,2})", value)
    need(match, "drill_time")
    local = match["date"] + "T" + match["time"]
    if match["fraction"]:
        need(len(match["time"].replace(":", "")) == 6, "drill_time")
        # Give Python 3.10 exactly six digits without changing the original receipt.
        local += "." + match["fraction"].ljust(6, "0")
    try:
        return datetime.fromisoformat(local + ("+00:00" if match["zone"] == "Z" else match["zone"]))
    except ValueError as exc:
        raise ValueError("drill_time") from exc


def recovery(root, data):
    from datetime import datetime, timezone
    need(all(type(data[k]) is int and data[k] >= 0 for k in ("rpo", "rto")), "invalid_target")
    stamps = [recovery_time(data[k]) for k in ("checkpoint", "failure", "restored", "retain_until")]
    now = datetime.now(timezone.utc)
    need(all(t.tzinfo for t in stamps)
         and stamps[0] <= stamps[1] <= stamps[2] <= now < stamps[3], "drill_time")
    rpo, rto = [(y-x).total_seconds() for x, y in zip(stamps, stamps[1:3])]
    need(rpo <= data["rpo"] and rto <= data["rto"], "recovery_target")
    need(not path(root, data["backup"]["file"]).samefile(path(root, data["restored_data"]["file"]))
         and proof(root, data["backup"]) == proof(root, data["restored_data"]), "restore_mismatch")
    receipt = json.loads(proof(root, data["receipt"]), object_pairs_hook=unique)
    need(all(record.get("purpose", "completed") == "completed" for record in (data, receipt)),
         "recovery_purpose")
    need(receipt["site"].strip() and receipt["reviewer"].strip() and data["custodian"].strip()
         and receipt["result"] == "PASS" and receipt["sha256"] == data["backup"]["sha256"]
         and receipt["restored"] == data["restored"], "site_receipt")
    return dict(rpo=rpo, rto=rto, checked="records_only")


def inherited_change(root, data, head, test, implementation):
    """Only explicit, unchanged, pre-range Git sources may bridge old commit messages."""
    source = data["inherited"][test]
    base = data.get("base")
    need(data["vcs"] == "git" and base and re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", source),
         "inheritance_base")

    def git(*args):
        return call(root, "git", "--literal-pathspecs", *args).strip()

    origin = git("log", "-1", "--no-merges", "--format=%H", base, "--", implementation)
    need(origin == source, "inheritance_origin")
    obj = git("rev-parse", "--verify", source+":"+implementation)
    need(obj == git("rev-parse", "--verify", base+":"+implementation)
         == git("rev-parse", "--verify", head+":"+implementation), "inheritance_drift")
    need(not git("log", "-1", "--format=%H", base+".."+head, "--", implementation),
         "modified_in_range")
    return dict(revision=source, ids=[], files=[implementation], inherited=True, blob=obj)


def uncommitted_inputs(root, revision, inputs):
    """Match regular files against the target tree, even when Git status hides them."""
    names = sorted(inputs)
    objects = {}
    for start in range(0, len(names), 64):
        records = call(root, "git", "--no-replace-objects", "--literal-pathspecs", "ls-tree",
                       "-z", revision, "--", *names[start:start+64])
        for record in records.split("\0"):
            if record:
                meta, name = record.split("\t", 1)
                mode, kind, oid = meta.split()
                if mode in ("100644", "100755") and kind == "blob":
                    objects[name] = oid

    def matches(name):
        if name not in objects:
            return False
        data = raw(root, name)
        # Compare Git blob IDs without executing clean filters. Permit text checkout EOLs.
        for value in (data, data.replace(b"\r\n", b"\n")):
            digest = hashlib.sha1() if len(revision) == 40 else hashlib.sha256()
            digest.update(b"blob %d\0" % len(value))
            digest.update(value)
            if digest.hexdigest() == objects[name]:
                return True
        return False

    return {name for name in names if not matches(name)}


def trace(root, data):
    rev = revisions(root, data)
    rows = roadmap(root)
    history = state(root, rows, data) if "events" in data else None
    if history:
        need(history["revision"] == rev["revision"], "stale_history")
    matrix, gaps, reverse = {}, [], {}

    # Unrelated local files need not invalidate an otherwise bound trace.
    def normalized(name):
        return os.path.normcase(os.path.normpath(name))

    changed = {normalized(f) for f in rev["changes"]}

    def dirty(name):
        target = normalized(name)
        return any(target == c or target.startswith(c + os.sep) for c in changed)

    mismatches = set()
    if data["vcs"] == "git" and data.get("check"):
        inputs = {"ROADMAP.md", "VERSION"}
        for row in rows.values():
            if row["version"] == data["version"] and row["status"] == "verified":
                inputs.update((row["implementation"], row["case"].partition("#")[0]))
        mismatches = uncommitted_inputs(root, rev["revision"], inputs)
        if "VERSION" not in mismatches and text(root, "VERSION").strip() != data["version"]:
            mismatches.add("VERSION")
    dirty_inputs = set()
    inherited = data.get("inherited", {})
    need(isinstance(inherited, dict) and inherited.keys() <= {
        k for k, row in rows.items() if row["version"] == data["version"]}, "unknown_inheritance")
    for k, r in rows.items():
        if r["version"] != data["version"]:
            continue
        hits = [c for c in rev["commits"] if set(c["ids"]) & {r["task"], k, r["requirement"]}
                and any(f == r["implementation"] or (data["vcs"] == "svn" and f == data["prefix"].rstrip("/")+"/"+r["implementation"]) for f in c["files"])]
        if k in inherited:
            need(not hits, "unexpected_inheritance")
            hits = [inherited_change(root, data, rev["revision"], k, r["implementation"])]
        events = [e for e, tests in (history or {}).get("events", {}).items() if k in tests]
        matrix[k] = dict(**r, commits=hits, events=events)
        for ref in events + [c["revision"] for c in hits]:
            reverse.setdefault(ref, []).append(k)
        inputs = ("ROADMAP.md", "VERSION", r["implementation"], r["case"].partition("#")[0])
        modified = {f for f in inputs if f and (f in mismatches or dirty(f))}
        dirty_inputs.update(modified)
        if modified or not hits or r["status"] != "verified":
            gaps.append(k)
    need(matrix, "no_trace")
    risks = history["risks"] if history else []
    return dict(matrix=matrix, reverse=reverse, gaps=gaps, risks=risks, changes=rev["changes"],
                dirty_inputs=sorted(dirty_inputs),
                status="FAIL" if gaps or risks else "PASS")

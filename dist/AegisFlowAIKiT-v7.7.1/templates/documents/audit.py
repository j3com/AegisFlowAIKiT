"""Read a bounded list of authorized sources. Never run changes, build or approve."""
from collections import defaultdict
import json
import re
from kit_core import ROOT, child, require, sha, unique_fields, token
import document_set as docs

TOOL_OWNERS = {}


def record(name, limit=docs.MAX_SOURCE):
    value = json.loads(docs.source_bytes(child(ROOT, name), limit).decode("utf-8-sig"),
                       object_pairs_hook=unique_fields)
    require(isinstance(value, dict), "DOC_JSON")
    return value


def ownership(profile, issues):
    state = ".ai-kit/manifest.json"
    if not child(ROOT, state).exists():
        return "unknown"
    manifest = record(state, 16 * 1024 * 1024)
    config = manifest["config"]
    policy = config["documents"]
    require(TOOL_OWNERS and "project" in config and type(policy["schemaVersion"]) is int
            and policy == dict(schemaVersion=1, profile=profile, catalog=docs.CATALOG), "DOC_REGISTRATION")
    for name, owner in TOOL_OWNERS.items():
        path = child(ROOT, name)
        item = manifest["files"].get(name, {})
        if (item.get("owner") != owner or item.get("shared") or not path.is_file()
                or path.stat().st_nlink != 1 or sha(path) != item.get("sha")):
            issues.append(dict(code="DOC_TOOL", tool=name))
    return "registered" if not issues else "conflict"


def path_key(name):
    # Identifiers only. Do not follow, stat or read changed files (including deletions).
    require(isinstance(name, str) and name.isprintable() and len(name) <= 1024
            and not re.search(r'[\\:*?"<>|~]', name)
            and all(part not in ("", ".", "..") and part == part.strip() and not part.endswith(".")
                    and part.casefold() not in (".git", ".ai-kit") for part in name.split("/")), "DOC_PATH")
    return name


def rules_for(cat):
    index = defaultdict(list)
    if not child(ROOT, docs.MAP).exists():
        return index
    table = record(docs.MAP)
    require(set(table) == {"schemaVersion", "product", "edition", "rules"}
            and type(table["schemaVersion"]) is int and table["schemaVersion"] == 1
            and table["product"] == cat["product"] and table["edition"] == cat["edition"]
            and isinstance(table["rules"], list) and 0 < len(table["rules"]) <= 5000, "DOC_MAP")
    rows = {r["id"]: r for r in cat["documents"]}
    seen = set()
    for rule in table["rules"]:
        require(isinstance(rule, dict) and set(rule) ==
                {"path", "document", "chapter", "requirement", "test"}, "DOC_RULE")
        path = path_key(rule["path"])
        row = rows[rule["document"]]
        identity = (path, row["id"], rule["chapter"], rule["requirement"], rule["test"])
        require(identity not in seen and row["applicability"] != "na"
                and rule["chapter"] in row.get("chapters", [])
                and rule["requirement"] in row["requirements"] and rule["test"] in row["tests"]
                and re.fullmatch(r"REQ-[\w.-]+", rule["requirement"])
                and re.fullmatch(r"TEST-[\w.-]+", rule["test"]), "DOC_RULE")
        seen.add(identity)
        index[path].append(rule)
    return index


def impact(changes, rows, index):
    require(changes == docs.CHANGES, "DOC_CHANGES")
    data = record(changes)
    files = data["files"]
    require(set(data) == {"files"} and isinstance(files, list) and 0 < len(files) <= 2000
            and len({path_key(f) for f in files}) == len(files), "DOC_CHANGES")
    sources = {path: row["id"] for row in rows.values() for path in [row["source"], *row["assets"]]}
    affected, unmapped = [], []
    for pos, name in enumerate(files, 1):
        start = len(affected)
        if name in sources:
            affected.append(dict(change=pos, document=sources[name], reason="source"))
        for rule in index.get(name, []):
            if rule["document"] in rows:
                affected.append(dict(change=pos, document=rule["document"], chapter=rule["chapter"],
                                     requirement=rule["requirement"], test=rule["test"], reason="mapping"))
        if len(affected) == start:
            unmapped.append(pos)
    return affected, unmapped


def audit(profile, audience, changes):
    issues = []
    state = ownership(profile, issues)
    if audience == "customer":
        for issue in issues:
            issue.pop("tool", None)
    product = token(record(docs.CATALOG)["product"])
    cat, _ = docs.catalog(profile, product)
    rows = {row["id"]: row for row in cat["documents"] if docs.visible(row, audience)}
    require(rows, "DOC_EMPTY")
    _, headings, bodies, _ = docs.sources(rows.values())
    for row in rows.values():
        name = docs.safe_name(row["source"])
        docs.render(name, bodies[name], headings, {docs.safe_name(a) for a in row["assets"]})
    index = rules_for(cat)
    affected, unmapped = impact(changes, rows, index) if changes is not None else ([], [])
    return dict(status="REVIEW" if issues or unmapped else "PLAN" if changes else "PASS",
                audience=audience, ownership=state, documents=list(rows), issues=issues,
                applicability={ident: row["applicability"] for ident, row in rows.items()},
                affected=[] if issues else affected, unmapped=unmapped, executed=False, full_gate_required=True,
                field_acceptance="NOT_ASSERTED")

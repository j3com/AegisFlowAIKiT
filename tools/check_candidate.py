"""Verify the candidate or published source against separately reviewed facts."""
import json
import os
import re
import sys

from merge_guard import ROOT, git
from common.baseline import FILES, FOLDERS, RECORD, record
from templates.context_check import inspect
from templates.lifecycle import gate, load, need, proof, sha, text, version
from tools.publish_dist import snapshot


def publication_base(root, pins, candidate):
    maintenance = pins["maintenance"]
    if pins["version"] != "7.3.5":
        return maintenance
    # PR #28 carried both the previous release handoff and this candidate.
    # Require the exact two single-parent steps in addition to the merge parents.
    base = pins["release"]
    trace = load(root, "docs/verification/KIT-735-merge-trace.json")
    need(trace == dict(vcs="git", version="7.3.5", base=base, check=True)
         and trace["check"] is True
         and git(root, "show", "-s", "--format=%P", maintenance) == base
         and git(root, "show", "-s", "--format=%P", candidate) == maintenance,
         "publication_chain")
    return base


def verify_publication(root, pins, head):
    published = pins["published"]
    need(isinstance(published, dict) and set(published) == {
        "commit", "head", "tree", "evidence", "manifest"}, "publication_fields")
    commit, candidate, tree = (published[k] for k in ("commit", "head", "tree"))
    need(all(re.fullmatch(r"[a-f0-9]{40}", oid) for oid in (commit, candidate, tree))
         and all(re.fullmatch(r"[a-f0-9]{64}", published[k]) for k in ("manifest", "evidence")),
         "publication_ids")
    base = publication_base(root, pins, candidate)
    need(git(root, "show", "-s", "--format=%P", commit) == base + " " + candidate,
         "publication_parents")
    git(root, "merge-base", "--is-ancestor", base, candidate)
    git(root, "merge-base", "--is-ancestor", commit, head)
    need(git(root, "rev-parse", commit+"^{tree}") == tree ==
         git(root, "rev-parse", candidate+"^{tree}"), "publication_tree")
    name = "docs/verification/BASELINE-" + pins["version"] + ".md"
    report = proof(root, dict(file=name, sha256=published["evidence"])).decode("utf8")
    markers = re.findall(r"(?m)^<!-- (project-version|release-commit): (.*) -->$", report)
    need(sorted(markers) == [("project-version", pins["version"]), ("release-commit", commit)] and
         all(value in report for value in (base, candidate, tree, published["manifest"])),
         "publication_record")

    # A maintenance commit changes HEAD, but must preserve file modes and payload.
    need(not git(root, "diff", "--no-ext-diff", "--name-only", commit, head,
                 "--", *sorted(FILES | FOLDERS)), "publication_files")
    revision, current, files = snapshot(root)
    need(revision == head and current == pins["version"], "publication_revision")
    del files[RECORD]
    manifest = json.dumps(record(commit, current, files), sort_keys=True, ensure_ascii=False, indent=2)
    need(sha((manifest + "\n").encode()) == published["manifest"], "publication_manifest")
    return commit


def check_directory(root, pins):
    current = [line for line in text(root, "ARCHITECTURE.md").splitlines()
               if "当前正式发布目录" in line]
    expected = pins["version"] if "published" in pins else pins["baseline"]
    need(len(current) == 1 and re.fullmatch(
        r"[│├└─\s]*AegisFlowAIKiT-v" + re.escape(expected) + r"/\s+当前正式发布目录\s*",
        current[0]), "directory_version")


def check_trace(root, candidate, maintenance):
    names = {"7.2.0": "KIT-720", "7.2.1": "KIT-721A", "7.3.0": "KIT-730", "7.3.1": "KIT-731",
             "7.3.2": "KIT-732", "7.3.3": "KIT-733", "7.3.4": "KIT-734", "7.3.5": "KIT-735",
             "7.3.6": "KIT-736", "7.4.0": "KIT-740", "7.4.1": "KIT-741", "7.4.2": "KIT-742",
             "7.5.0": "KIT-750", "7.6.0": "KIT-760", "7.7.0": "KIT-770",
             "7.7.1": "KIT-771", "7.8.0": "KIT-780", "7.8.1": "KIT-781", "8.0.0": "KIT-800",
             "8.1.0": "KIT-810"}
    need(candidate in names, "trace_version")
    trace = load(root, "docs/verification/" + names[candidate] + "-trace.json")
    need(isinstance(trace, dict) and trace.get("check") is True
         and trace == dict(vcs="git", version=candidate, base=maintenance, check=True),
         "maintenance_record")


def verify(root, pins, expected_head=None):
    candidate, baseline = pins["version"], pins["baseline"]
    release, maintenance = pins["release"], pins["maintenance"]
    need(version(candidate) > version(baseline) and text(root, "VERSION").strip() == candidate,
         "candidate_version")
    for name in ("README_AI_KIT.md", "版本说明.md"):
        title = text(root, name).splitlines()[0]
        need(re.findall(r"\b\d+\.\d+\.\d+\b", title.replace(" v", " ")) == [candidate],
             "documentation_version")
    check_directory(root, pins)
    handoff = inspect(root, strict=True, expect_version=candidate)
    need(handoff["status"] == "PASS", "invalid_handoff")
    phase = handoff["phase"]
    allowed = ("source", "released") if "published" in pins else ("candidate",)
    need(phase in allowed, "handoff_phase")
    head = git(root, "rev-parse", "HEAD")
    need(expected_head is None or expected_head == head, "checkout_revision")
    need(release != maintenance and all(re.fullmatch("[a-f0-9]{40}", oid)
         for oid in (release, maintenance)), "reference_ids")
    for oid in (release, maintenance):
        need(git(root, "show", oid+":VERSION").strip() == baseline, "reference_version")
    evidence = text(root, "docs/verification/BASELINE-"+baseline+".md")
    need("发布提交为 "+release in evidence and git(root, "rev-parse", release+"^{tree}") in evidence,
         "release_record")
    check_trace(root, candidate, maintenance)
    git(root, "merge-base", "--is-ancestor", release, maintenance)
    git(root, "merge-base", "--is-ancestor", maintenance, head)
    need(re.fullmatch("[0-9a-f]{64}", pins["feedback"]), "feedback_pin")
    report = gate(root, candidate, expect_feedback_sha256=pins["feedback"])
    published = verify_publication(root, pins, head) if "published" in pins else None
    if phase == "released":
        need(inspect(root, strict=True, expect_version=candidate,
                     expect_commit=published)["status"] == "PASS", "handoff_commit")
    return dict(status="PASS", revision=head, phase=phase, published=published,
                version=candidate, routes=report["items"],
                release=release, maintenance=maintenance, feedback=pins["feedback"])


if __name__ == "__main__":
    try:
        print(json.dumps(verify(ROOT, load(ROOT, "tools/candidate.json"), os.environ.get("GITHUB_SHA"))))
    except (ValueError, KeyError, TypeError, OSError, IndexError) as error:
        print(json.dumps(dict(status="FAIL", reason=str(error))))
        sys.exit(1)

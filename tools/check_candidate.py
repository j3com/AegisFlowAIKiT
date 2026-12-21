"""Match candidate documentation and feedback to separately reviewed release facts."""
import json
import os
from pathlib import Path
import re
import sys

from merge_guard import ROOT, git
from templates.lifecycle import gate, load, need, text, version


def verify(root, pins, expected_head=None):
    candidate, baseline = pins["version"], pins["baseline"]
    release, maintenance = pins["release"], pins["maintenance"]
    need(version(candidate) > version(baseline) and text(root, "VERSION").strip() == candidate,
         "candidate_version")
    for name in ("README_AI_KIT.md", "版本说明.md"):
        title = text(root, name).splitlines()[0]
        need(re.findall(r"\b\d+\.\d+\.\d+\b", title.replace(" v", " ")) == [candidate],
             "documentation_version")
    current = [line.split("/")[-2].strip().split()[-1] for line in
               text(root, "ARCHITECTURE.md").splitlines() if "当前正式发布目录" in line]
    need(current == ["AegisFlowAIKiT-v"+baseline], "directory_version")
    head = git(root, "rev-parse", "HEAD")
    need(expected_head is None or expected_head == head, "checkout_revision")
    need(release != maintenance and all(re.fullmatch("[a-f0-9]{40}", oid)
         for oid in (release, maintenance)), "reference_ids")
    for oid in (release, maintenance):
        need(git(root, "show", oid+":VERSION").strip() == baseline, "reference_version")
    evidence = text(root, "docs/verification/BASELINE-"+baseline+".md")
    need("发布提交为 "+release in evidence and git(root, "rev-parse", release+"^{tree}") in evidence,
         "release_record")
    need(load(root, "docs/verification/KIT-720-trace.json")["base"] == maintenance, "maintenance_record")
    git(root, "merge-base", "--is-ancestor", release, maintenance)
    git(root, "merge-base", "--is-ancestor", maintenance, head)
    need(re.fullmatch("[0-9a-f]{64}", pins["feedback"]), "feedback_pin")
    report = gate(root, candidate, expect_feedback_sha256=pins["feedback"])
    return dict(status="PASS", revision=head, version=candidate, routes=report["items"],
                release=release, maintenance=maintenance, feedback=pins["feedback"])


if __name__ == "__main__":
    try:
        print(json.dumps(verify(ROOT, load(ROOT, "tools/candidate.json"), os.environ.get("GITHUB_SHA"))))
    except (ValueError, KeyError, TypeError, OSError, IndexError) as error:
        print(json.dumps(dict(status="FAIL", reason=str(error))))
        sys.exit(1)

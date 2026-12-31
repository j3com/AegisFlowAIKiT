"""Read-only comparison of local maintenance edits across a source release and its archive."""

import argparse
import hashlib
import json
import os
from contextlib import contextmanager
import re
import stat
import subprocess
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import check_dist
import publish_dist as pub


class Mismatch(ValueError):
    """Only these fixed codes may be printed. Git and file errors can contain private paths."""


def require(condition, code):
    if not condition:
        raise Mismatch(code)


@contextmanager
def local_git():
    # Keep git status from refreshing the index. Do not fetch missing objects or
    # let caller-supplied repository selectors redirect the audit to another tree.
    isolated = dict(GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
                    GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
                    GIT_CONFIG_KEY_0="core.fsmonitor", GIT_CONFIG_VALUE_0="false")
    remove = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
              "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS",
              "GIT_ICASE_PATHSPECS", "GIT_CONFIG_PARAMETERS", "GIT_OBJECT_DIRECTORY",
              "GIT_ALTERNATE_OBJECT_DIRECTORIES")
    saved = {k: os.environ.get(k) for k in (*isolated, *remove)}
    try:
        for k in remove:
            os.environ.pop(k, None)
        os.environ.update(isolated)
        yield
    finally:
        for k, value in saved.items():
            if value is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = value


def file_digest(root, name):
    pub.check_name(name)
    path = root
    for part in name.split("/"):
        path /= part
        pub.check_path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "unsafe_local_file")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        require(os.path.samestat(before, os.fstat(stream.fileno())), "workspace_changed")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    after = path.lstat()
    require(os.path.samestat(before, after) and
            (before.st_size, before.st_mtime_ns, before.st_mode) ==
            (after.st_size, after.st_mtime_ns, after.st_mode), "workspace_changed")
    return digest.hexdigest(), stat.S_IMODE(after.st_mode)


def observe(root, pending):
    indexed = pub.git(root, "ls-files", "-v", "-z", "--", ".", ":(exclude,icase)*.zip")
    require(all(row.startswith(b"H ") for row in indexed.split(b"\0") if row),
            "hidden_index_entry")
    raw = pub.git(root, "--no-optional-locks", "status", "--porcelain=v1", "--no-renames",
                  "--ignore-submodules=none", "-z", "-uall", "--", ".", ":(exclude,icase)*.zip")
    local = []
    remaining = set(pending)
    for row in raw.split(b"\0"):
        if not row:
            continue
        require(row[:3] in (b" M ", b"?? "), "unsupported_status")
        name = row[3:].decode("utf-8")
        if name in remaining:
            require(row[:2] == b"??", "unexpected_dist")
            remaining.remove(name)
        else:
            require(name.split("/", 1)[0].casefold() != "dist", "unexpected_dist")
            require(name != "tools/candidate.json", "registration_changed")
            local.append((name, row[:2].decode("ascii"), *file_digest(root, name)))
    require(not remaining, "incomplete_pending")
    return sorted(local)


def fingerprint(source, version, records):
    # The source commit binds the proof to a single release, including an empty workspace.
    payload = ["kit-workspace-v1", source, version, records]
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def check_merge(root, revision, first, reason):
    parents = pub.git(root, "show", "-s", "--format=%P", revision).decode().split()
    require(len(parents) == 2 and parents[0] == first, reason)
    require(pub.git(root, "rev-parse", revision + "^{tree}") ==
            pub.git(root, "rev-parse", parents[1] + "^{tree}"), reason)
    return parents[1]


def audit(root, phase, expect=None, *, approved_head):
    with local_git():
        return _audit(root, phase, expect, approved_head)


def _audit(root, phase, expect, approved_head):
    require(phase in ("before", "pending", "archived"), "invalid_phase")
    if phase == "before":
        require(expect is None, "unexpected_proof")
    else:
        require(isinstance(expect, str) and re.fullmatch("[a-f0-9]{64}", expect), "missing_proof")

    require(pub.git(root, "rev-parse", "--is-shallow-repository").strip() == b"false",
            "incomplete_history")
    head, version, files = pub.snapshot(root)
    require(head == approved_head, "head_changed")
    source = pub.git(root, "log", "-1", "--first-parent", "--format=%H", head,
                     "--", "VERSION").decode().strip()
    require(re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", source), "missing_source")
    pins = json.loads(pub.git(root, "show", head + ":tools/candidate.json"))
    require(isinstance(pins, dict) and pins.get("version") == version, "registration_changed")
    candidate = check_merge(root, source, pins.get("maintenance"), "source_parents")
    require(pub.git(root, "merge-base", pins["maintenance"], candidate).decode().strip()
            == pins["maintenance"], "source_parents")
    directory = "dist/" + pub.NAME + "-v" + version
    target = root / directory
    pub.check_path(root / "dist")
    pub.check_path(target)
    pending = {directory + "/" + name for name in files} if phase == "pending" else set()
    local = observe(root, pending)
    digest = fingerprint(source, version, local)
    require(expect is None or digest == expect, "workspace_changed")

    if phase == "archived":
        published = pins.get("published")
        require(isinstance(published, dict) and published.get("commit") == source,
                "registration_changed")
        require(published.get("head") == candidate and published.get("tree") ==
                pub.git(root, "rev-parse", source + "^{tree}").decode().strip(),
                "registration_changed")
        archive = pub.git(root, "log", "-1", "--first-parent", "--format=%H", head,
                          "--", directory).decode().strip()
        require(bool(archive), "archive_parents")
        branch = check_merge(root, archive, source, "archive_parents")
        require(pub.git(root, "merge-base", source, branch).decode().strip() == source,
                "archive_parents")
        paths = pub.git(root, "diff", "--no-renames", "--name-only", "-z", source, head,
                        "--", "dist").decode().split("\0")
        require({n for n in paths if n} == {directory + "/" + n for n in files},
                "unexpected_dist")
        require(not pub.git(root, "diff", "--name-only", source, head, "--",
                            *sorted(pub.FILES | pub.FOLDERS)), "release_changed")
        entries = check_dist.tree(root, head, directory)
        check_dist.compare(root, target, version, source,
                           {n.split("/", 2)[2]: pair for n, pair in entries.items()})
        manifest = published.get("manifest")
    else:
        require(head == source and "published" not in pins and
                not check_dist.tree(root, head, directory), "unexpected_phase")
        if phase == "before":
            require(not os.path.lexists(target), "target_exists")
        else:
            pub.verify(target, files)
            manifest = hashlib.sha256(files[pub.RECORD][0]).hexdigest()

    require(observe(root, pending) == local, "workspace_changed")
    if phase == "before":
        require(not os.path.lexists(target), "target_exists")
    else:
        # HEAD and the porcelain path list do not detect same-size edits to ?? files.
        expected_tree = {}
        for name, (payload, executable) in files.items():
            expected = manifest if name == pub.RECORD else hashlib.sha256(payload).hexdigest()
            expected_tree[name] = expected
            actual, mode = file_digest(root, directory + "/" + name)
            require(actual == expected, "release_changed")
            if os.name == "posix":
                require(bool(mode & stat.S_IXUSR) == executable, "release_mode_changed")
        # Check the directory again: an ignored extra has no porcelain row.
        pub.verify_tree(target, expected_tree)
    require(pub.git(root, "rev-parse", "HEAD").decode().strip() == head, "head_changed")
    return dict(status="PASS", phase=phase, version=version, source=source, head=head,
                local_count=len(local), files=len(files), workspace_sha256=digest)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Mismatch("invalid_arguments")


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--phase", choices=("before", "pending", "archived"), required=True)
    parser.add_argument("--head", required=True, help="independently approved full commit ID")
    parser.add_argument("--expect", help="workspace_sha256 from the approved before check")
    try:
        args = parser.parse_args()
        result = audit(pub.ROOT, args.phase, args.expect, approved_head=args.head)
    except Mismatch as error:
        result = dict(status="FAIL", reason=str(error))
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError):
        result = dict(status="FAIL", reason="verification_failed")
    print(json.dumps(result, sort_keys=True))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    sys.exit(main())

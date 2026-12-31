"""Opt-in task-start discovery and explicitly approved downloads. Never install or run payloads."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
import ssl
from http.client import HTTPException, HTTPSConnection
import socket
import json
import os
from pathlib import Path
import re
import secrets
import stat
import tempfile
import time
import unicodedata
from urllib import parse, request

REPO = "j3com/AegisFlowAIKiT"
MAIN = "https://api.github.com/repos/" + REPO + "/commits/main"
RAW = "https://raw.githubusercontent.com/" + REPO + "/"
TTL = 6 * 3600
MB = 1024 * 1024
ROOT_FILES = set((".gitignore LICENSE README.md README_AI_KIT.md REGISTRATION.md ROADMAP.md VERSION "
                  "专项验证配置.md 版本说明.md doctor_release.py init_ai_kit.py install_global_codex.py "
                  "install_handover_skill.py install_ui_verify_skill.py manage_ai_kit.py sync_ai_rules.py").split())
DIRS = {"templates", "tests", "common"}


def require(ok):
    if not ok:
        raise ValueError("invalid or changed update record")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(rows):
        result = dict(rows)
        require(len(result) == len(rows))
        return result
    obj = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    require(isinstance(obj, dict))
    return obj


def version(value):
    require(re.fullmatch(r"(?:0|[1-9]\d{0,8})(?:\.(?:0|[1-9]\d{0,8})){2}", value, re.ASCII))
    return tuple(map(int, value.split(".")))


def hexdigest(value, size=64):
    require(re.fullmatch("[0-9a-f]{%d}" % size, value))
    return value


class Direct(HTTPSConnection):
    """Use a bounded dial budget across addresses. Never forward cookies or redirects."""
    preferred = {}

    def connect(self):
        addresses = socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        # Reorder only the current DNS answer. Verify the original hostname on every connection.
        last = self.preferred.get(self.host)
        addresses.sort(key=lambda a: (a[4] != last, a[0] != socket.AF_INET))
        end = time.monotonic() + 16
        for family, kind, proto, _, addr in addresses:
            left = end - time.monotonic()
            if left <= 0:
                break
            with socket.socket(family, kind, proto) as sock:
                sock.settimeout(min(3, left))
                try:
                    sock.connect(addr)
                except OSError:
                    continue
                try:
                    sock.settimeout(max(0.1, min(3, end - time.monotonic())))
                    secure = tls().wrap_socket(sock, server_hostname=self.host)
                except (TimeoutError, ConnectionResetError):
                    continue
                except ssl.SSLCertVerificationError as exc:
                    raise ValueError("untrusted GitHub certificate") from exc
                secure.settimeout(10)
                self.sock = secure
                self.preferred[self.host] = addr
                return
        raise TimeoutError("GitHub unavailable")


@lru_cache(maxsize=1)
def tls():
    return ssl.create_default_context()


def connection(host):
    # Only use a local, credential-free HTTP CONNECT tunnel for the original TLS host.
    proxy = request.getproxies().get("https")
    if not proxy or request.proxy_bypass(host):
        return Direct(host, timeout=10, context=tls())
    p = parse.urlsplit(proxy)
    require(p.scheme == "http" and p.hostname in ("127.0.0.1", "::1", "localhost")
            and p.username is None and p.password is None and p.port
            and p.path in ("", "/") and not p.query and not p.fragment)
    address = "127.0.0.1" if p.hostname == "localhost" else p.hostname
    conn = HTTPSConnection(address, p.port, timeout=10, context=tls())
    conn.set_tunnel(host, 443)
    return conn


def read_url(url, limit):
    require(url == MAIN or url.startswith(RAW))
    parts = parse.urlsplit(url)
    headers = {"User-Agent": "AegisFlowAIKiT", "Accept": "application/vnd.github.sha" if url == MAIN else "*/*"}
    conn = connection(parts.hostname)
    try:
        try:
            conn.request("GET", parts.path, headers=headers)
        except ssl.SSLCertVerificationError as exc:
            raise ValueError("untrusted GitHub certificate") from exc
        with conn.getresponse() as response:
            if response.status in (500, 502, 503, 504):
                raise OSError("GitHub temporarily unavailable")
            require(response.status == 200)
            data = response.read(limit + 1)
            require(len(data) <= limit)
            return data
    finally:
        conn.close()


def file_map(files):
    require(isinstance(files, dict) and 1 <= len(files) <= 1024)
    require({x.split("/")[0] for x in files} == ROOT_FILES | DIRS)
    paths = {}
    for name, sha in files.items():
        hexdigest(sha)
        parts = name.split("/")
        require(name in ROOT_FILES or (len(parts) > 1 and parts[0] in DIRS))
        require(len(name) <= 240 and not name.lower().endswith((".zip", ".pyc")))
        for i, part in enumerate(parts):
            require(part and not part.endswith((".", " ")) and part.casefold() not in {".git", "__pycache__"})
            require(part.isprintable() and not re.search(r'[\\:*?"<>|~]', part))
            require(not re.fullmatch(r"con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]", part.split(".")[0].strip(), re.I))
            prefix = "/".join(parts[:i+1])
            key = unicodedata.normalize("NFC", prefix).casefold()
            entry = (prefix, i == len(parts)-1)
            require(paths.setdefault(key, entry) == entry)
    return files


def metadata(url, limit):
    try:
        return read_url(url, limit)
    except (HTTPException, OSError):
        return read_url(url, limit)


class MissingPublication(KeyError):
    """The registration has no release evidence. Its cause is unknown."""


def candidate_without_publication(record, current):
    if set(record) != {"version", "baseline", "release", "maintenance", "feedback"}:
        return False
    try:
        return (current > version(record["baseline"])
                and hexdigest(record["release"], 40) != hexdigest(record["maintenance"], 40)
                and bool(hexdigest(record["feedback"])))
    except (TypeError, ValueError):
        return False


def discover():
    oid = hexdigest(metadata(MAIN, 80).decode("ascii").strip(), 40)
    base = RAW + oid + "/"
    registration = decode(metadata(base + "tools/candidate.json", 65536))
    v = registration["version"]
    current = version(v)
    # A missing publication alone cannot distinguish an in-progress archive
    # from an incomplete record. Never offer a version on this path.
    if candidate_without_publication(registration, current):
        raise MissingPublication("published")
    published = registration["published"]
    require(isinstance(published, dict) and set(published) == {"head","tree","evidence","manifest","commit"})
    base_commit = hexdigest(registration["maintenance"], 40)
    commit = hexdigest(published["commit"], 40)
    for k in ("head", "tree"):
        hexdigest(published[k], 40)
    evidence = metadata(base + "docs/verification/BASELINE-" + v + ".md", MB)
    require(digest(evidence) == hexdigest(published["evidence"]))
    manifest = hexdigest(published["manifest"])
    report = evidence.decode("utf8")
    markers = re.findall(r"(?m)^<!-- (project-version|release-commit): (.*) -->$", report)
    require(sorted(markers) == [("project-version", v), ("release-commit", commit)]
            and all(value in report for value in (base_commit, published["head"], published["tree"], manifest)))
    directory = "AegisFlowAIKiT-v" + v
    source = base + "dist/" + directory + "/"
    raw = metadata(source + "BASELINE.json", MB)
    require(digest(raw) == manifest)
    data = decode(raw)
    require(data["commit"] == commit and data["version"] == v)
    files = file_map(data["sha256"])
    return dict(version=v, main=oid, commit=commit, manifest=manifest, count=len(files)), source, raw, files


def plain(path):
    if os.path.lexists(path):
        st = path.lstat()
        require(not getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        require(stat.S_ISDIR(st.st_mode) or (stat.S_ISREG(st.st_mode) and st.st_nlink == 1))
    return path


def verify(folder, raw, files, v):
    seen = set()
    expected = dict(files, **{"BASELINE.json": digest(raw)})
    size = 0

    def walk(directory):
        nonlocal size
        for path in directory.iterdir():
            name = path.relative_to(folder).as_posix()
            if plain(path).is_dir():
                require(any(n.startswith(name + "/") for n in files))
                walk(path)
            else:
                size += path.stat().st_size
                require(name in expected and size <= 64 * MB and digest(path.read_bytes()) == expected[name])
                seen.add(name)
    walk(plain(folder))
    require(seen == expected.keys() and (folder/"VERSION").read_text("utf8").strip() == v)


def download(cache, info, source, raw, files):
    v = info["version"]
    target = plain(cache/("AegisFlowAIKiT-v" + v))
    if target.exists():
        verify(target, raw, files, v)
        return "verified"

    def get(name):
        for attempt in range(4):
            try:
                payload = read_url(source + parse.quote(name), 4 * MB)
                require(digest(payload) == files[name])
                return payload
            except (HTTPException, OSError):
                if attempt == 3:
                    raise
                time.sleep(1 + attempt)

    with tempfile.TemporaryDirectory(dir=cache, prefix=".partial-") as temp:
        stage = Path(temp)/"kit"
        stage.mkdir()
        (stage/"BASELINE.json").write_bytes(raw)
        size = len(raw)
        with ThreadPoolExecutor(max_workers=4) as pool:
            names = list(files)
            for i in range(0, len(names), 4):
                batch = names[i:i+4]
                for name, content in zip(batch, pool.map(get, batch)):
                    size += len(content)
                    require(size <= 64 * MB)
                    path = stage/name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("xb") as f:
                        f.write(content)
        verify(stage, raw, files, v)
        require(not os.path.lexists(target))
        stage.rename(target)
    return "downloaded"


def save(path, state):
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        pending = Path(temp)/"state"
        content = json.dumps(state, sort_keys=True)
        pending.write_text(json.dumps(dict(schema="kit-updates-v1", content=content,
                                           sha256=digest(content.encode()))), encoding="utf8")
        pending.replace(plain(path))


def update(root, action, approve=None, ticket=None):
    private = plain(root/".ai-kit")
    manifest = decode(plain(private/"manifest.json").read_bytes())
    current = manifest["version"]
    version(current)
    require(isinstance(manifest["config"]["project"], dict))
    cache = plain(private/"updates")
    state_path = plain(cache/"state.json")
    if not state_path.exists() and action == "status":
        return dict(status="opt-in", current=current)
    if action not in ("enable", "disable") and any(os.environ.get(k) for k in
            ("CI", "GITHUB_ACTIONS", "AI_KIT_OFFLINE")):
        return dict(status="offline", current=current)
    cache.mkdir(mode=0o700, exist_ok=True)
    lock = cache/".busy"
    lock.mkdir()
    try:
        project = digest(os.path.normcase(str(root)).encode())
        state = {}
        if state_path.exists():
            record = decode(state_path.read_bytes())
            require(set(record) == {"schema", "content", "sha256"} and record["schema"] == "kit-updates-v1"
                    and digest(record["content"].encode()) == record["sha256"])
            state = decode(record["content"].encode())
        if action in ("enable", "disable"):
            save(state_path, dict(project=project, enabled=action == "enable"))
            return dict(status=action + "d", current=current)
        require(state.get("project") == project)
        if state["enabled"] is False and action == "status":
            return dict(status="disabled", current=current)
        require(state["enabled"] is True)
        now = int(time.time())
        fresh = state.get("current") == current and 0 <= now - state.get("checked", -TTL) < TTL
        if action == "fetch":
            require(fresh and approve and ticket and state["ticket"] == ticket
                    and 0 <= now - state["offered"] < 1800
                    and approve == state["release"]["version"] and version(approve) > version(current))
            state.pop("ticket")
            save(state_path, dict(project=project, enabled=True))
            info, source, raw, files = discover()
            require(info == state["release"] and int(time.time()) - state["offered"] < 1800)
            result = download(cache, info, source, raw, files)
            save(state_path, state)
            return dict(status=result, release=info, directory=".ai-kit/updates/AegisFlowAIKiT-v" + approve)
        reused = action == "status" and fresh
        state.pop("ticket", None)
        if not reused:
            save(state_path, dict(project=project, enabled=True))
            info, _, _, _ = discover()
            state.update(checked=now, current=current, release=info)
        info = state["release"]
        hexdigest(info["manifest"])
        hexdigest(info["main"], 40)
        hexdigest(info["commit"], 40)
        require(type(info["count"]) is int and 0 < info["count"] <= 1024)
        newer = version(info["version"]) > version(current)
        result = dict(status="available" if newer else "no-newer", current=current, source=REPO,
                      release={k: info[k] for k in ("version", "main", "commit", "manifest", "count")},
                      reused=reused, checked=state["checked"])
        local = plain(cache/("AegisFlowAIKiT-v" + info["version"]))
        if newer and local.exists():
            raw = plain(local/"BASELINE.json").read_bytes()
            require(digest(raw) == info["manifest"])
            verify(local, raw, file_map(decode(raw)["sha256"]), info["version"])
            result.update(status="cached", directory=".ai-kit/updates/" + local.name)
        elif newer:
            state.update(ticket=secrets.token_hex(16), offered=now)
            result.update(ticket=state["ticket"])
        save(state_path, state)
        return result
    finally:
        lock.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("action", choices=("status", "enable", "disable", "check", "fetch"))
    parser.add_argument("--approve")
    parser.add_argument("--ticket")
    args = parser.parse_args()
    if args.action == "fetch" and not (args.approve and args.ticket):
        parser.error("fetch requires --approve X.Y.Z and --ticket from this task")
    try:
        result = update(args.project_root.resolve(strict=True), args.action, args.approve, args.ticket)
    except MissingPublication:
        print(json.dumps(dict(status="unverified", hint="未见正式发布依据，继续当前任务，稍后复查。")))
        return 2
    except (HTTPException, OSError, AttributeError, KeyError, TypeError, RecursionError, ValueError, OverflowError):
        print(json.dumps(dict(status="unverified", hint="Check permission, registration, cache and GitHub. Retry check.")))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

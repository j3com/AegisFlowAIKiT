"""Optional, read-only checks of public sources. Compare bytes, never execute content."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException, HTTPSConnection
import json
from queue import Empty, Queue
import re
import ssl
from threading import Thread
from urllib.parse import urlsplit


SOURCES = {
    "agent-evals": "https://www.anthropic.com/research/demystifying-evals-for-ai-agents",
    "harness": "https://openai.com/index/harness-engineering/",
    "ssdf": "https://csrc.nist.gov/pubs/sp/800/218/final",
    "android": "https://developer.android.com/jetpack/androidx/versions/all-channel",
    "web": "https://developer.chrome.com/release-notes/",
    "backend": "https://www.postgresql.org/docs/release/",
    "ros2": "https://control.ros.org/rolling/doc/ros2_control/doc/release_notes.html",
    "embedded": "https://docs.zephyrproject.org/latest/releases/index.html"
}
MAX_BYTES = 2 * 1024 * 1024
CONNECT_TIMEOUT = 3  # Leave time for alternate addresses of the same host.
TIMEOUT = 15


def validate_report(record, now):
    """Validate a saved CLI result locally. No requests, redirects or input URLs."""
    def require(ok):
        if not ok:
            raise ValueError("frontier_report")

    require(isinstance(record, dict))
    key, status = record.get("id"), record.get("status")
    require(isinstance(key, str) and key in SOURCES and record.get("url") == SOURCES[key])
    fields = {"id", "url", "status"}
    checked = None
    if status != "offline":
        fields.add("checked_at")
        try:
            stamp = datetime.fromisoformat(record.get("checked_at"))
        except (TypeError, ValueError):
            raise ValueError("frontier_report") from None
        require(stamp.tzinfo == timezone.utc and stamp.isoformat(timespec="seconds") == record["checked_at"]
                and stamp <= now)
        checked = stamp.date()
    if status in ("baseline", "changed", "unchanged"):
        fields.add("sha256")
        require(isinstance(record.get("sha256"), str) and re.fullmatch("[0-9a-f]{64}", record["sha256"]))
    else:
        require(status in ("offline", "timeout", "unavailable", "redirect", "http_error",
                           "invalid_response", "too_large"))
    require(set(record) == fields)
    return dict(id=key, status=status, checked=checked, sha256=record.get("sha256"))


def _fetch(source):
    target = urlsplit(SOURCES[source])
    # Explicit client context avoids key logging from SSLKEYLOGFILE. Connect directly
    # without proxy, cookie, credential, or redirect handlers.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    connection = HTTPSConnection(target.hostname, timeout=CONNECT_TIMEOUT, context=context)
    try:
        connection.connect()
        connection.sock.settimeout(TIMEOUT)
        connection.request("GET", target.path, headers={"User-Agent": "AegisFlowAIKiT-frontier/1"})
        with connection.getresponse() as response:
            if response.status != 200:
                return "redirect" if 300 <= response.status < 400 else "http_error", None
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                return "invalid_response", None
            length = response.getheader("Content-Length")
            if length is not None:
                if not re.fullmatch(r"[0-9]{1,20}", length) or response.chunked:
                    return "invalid_response", None
                length = int(length)
                if length > MAX_BYTES:
                    return "too_large", None
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                return "too_large", None
            if not body or (length is not None and length != len(body)):
                return "invalid_response", None
            return "ok", sha256(body).hexdigest()
    finally:
        connection.close()


def _snapshot(source):
    # Socket timeouts alone do not bound DNS, multiple addresses, or slow streams.
    # This one-shot CLI can exit even when a network call is still blocked.
    result = Queue(maxsize=1)

    def run():
        try:
            result.put(_fetch(source))
        except TimeoutError:
            result.put(("timeout", None))
        except (OSError, HTTPException, ValueError, OverflowError):
            result.put(("unavailable", None))

    Thread(target=run, daemon=True).start()
    try:
        return result.get(timeout=TIMEOUT)
    except Empty:
        return "timeout", None


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # Do not echo arbitrary arguments, including URLs or pasted credentials.
        raise ValueError("invalid_arguments")


def main(argv=None):
    parser = _Parser(prog="frontier.py", allow_abbrev=False,
                     description="Only --online fetches one fixed public URL. Verify changes manually.")
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--list", action="store_true", help="show the offline catalog")
    choice.add_argument("--source", action="append", choices=SOURCES, metavar="ID")
    parser.add_argument("--online", action="store_true", help="request the selected source")
    parser.add_argument("--previous", action="append", default=[], metavar="SHA256",
                        help="compare with a prior digest of the same source (online only)")
    try:
        args = parser.parse_args(argv)
        if args.list:
            if args.online or args.previous:
                raise ValueError
            print(json.dumps({"sources": SOURCES}))
            return 0
        source, = args.source
        previous = None
        if args.previous:
            previous, = args.previous
            if not args.online or not re.fullmatch(r"[0-9a-fA-F]{64}", previous):
                raise ValueError
            previous = previous.lower()
    except ValueError:
        print(json.dumps({"status": "invalid_arguments"}))
        return 2

    record = {"id": source, "url": SOURCES[source], "status": "offline"}
    if args.online:
        status, digest = _snapshot(source)
        record["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if digest is None:
            record["status"] = status
            print(json.dumps(record))
            return 1
        record["sha256"] = digest
        record["status"] = "baseline" if previous is None else (
            "unchanged" if previous == digest else "changed")
    print(json.dumps(record))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

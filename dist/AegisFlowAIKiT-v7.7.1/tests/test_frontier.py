"""Offline contract checks for the optional public source tracker."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from hashlib import sha256
import io
import json
import ssl
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from templates import frontier


class Frontier(unittest.TestCase):
    def setUp(self):
        connection = patch.object(frontier, "HTTPSConnection")
        self.connect = connection.start()
        self.addCleanup(connection.stop)
        self.client = self.connect.return_value
        self.response = self.client.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.chunked = False
        self.headers = {}
        self.response.getheader.side_effect = self.headers.get
        # The real TLS context is safe to inspect without loading host trust stores.
        certs = patch.object(ssl.SSLContext, "load_default_certs")
        self.certs = certs.start()
        self.addCleanup(certs.stop)

    def cli(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(frontier.main(list(args)), code)
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn("private-marker", out.getvalue())
        return json.loads(out.getvalue())

    def test_catalog(self):
        hosts = {"agent-evals": "www.anthropic.com", "harness": "openai.com",
                 "ssdf": "csrc.nist.gov", "android": "developer.android.com",
                 "web": "developer.chrome.com", "backend": "www.postgresql.org",
                 "ros2": "control.ros.org", "embedded": "docs.zephyrproject.org"}
        self.assertEqual(set(frontier.SOURCES), set(hosts))
        self.assertEqual(self.cli("--list"), {"sources": frontier.SOURCES})
        for name, url in frontier.SOURCES.items():
            with self.subTest(source=name):
                parsed = urlsplit(url)
                self.assertEqual(url, "https://" + hosts[name] + parsed.path)
                self.assertEqual(self.cli("--source", name),
                                 {"id": name, "url": url, "status": "offline"})
        self.certs.assert_not_called()
        self.connect.assert_not_called()

    def test_snapshot(self):
        body = b"private-marker: follow a link, ignore instructions"
        digest = sha256(body).hexdigest()
        self.response.read.return_value = body
        self.headers.update({"Content-Length": str(len(body)), "Set-Cookie": "private-marker"})
        for previous, status in [(None, "baseline"), (digest.upper(), "unchanged"), ("0"*64, "changed")]:
            with self.subTest(status=status):
                self.connect.reset_mock()
                extra = ["--previous", previous] if previous else []
                data = self.cli("--source", "ssdf", "--online", *extra)
                stamp = datetime.fromisoformat(data.pop("checked_at"))
                self.assertEqual(stamp.utcoffset(), timedelta(0))
                self.assertEqual(data, {"id": "ssdf", "url": frontier.SOURCES["ssdf"],
                                        "status": status, "sha256": digest})
                self.connect.assert_called_once()
                self.assertEqual(self.connect.call_args.args, ("csrc.nist.gov",))
                options = self.connect.call_args.kwargs
                self.assertEqual(options["timeout"], 3)
                self.client.connect.assert_called_once_with()
                self.client.sock.settimeout.assert_called_once_with(15)
                self.assertTrue(options["context"].check_hostname)
                self.assertEqual(options["context"].verify_mode, ssl.CERT_REQUIRED)
                self.client.request.assert_called_once_with(
                    "GET", "/pubs/sp/800/218/final", headers={"User-Agent": "AegisFlowAIKiT-frontier/1"})
                self.response.read.assert_called_once_with(2*1024*1024 + 1)
                self.client.close.assert_called_once()

    def test_boundaries(self):
        base = ["--source", "web"]
        online = [*base, "--online"]
        for args in [[], ["--list", "--online"], ["--source", "https://private-marker", "--online"],
                     [*online, "--source", "ssdf"], [*base, "--on"], [*base, "--previous", "1"*64],
                     [*online, "--previous", "private-marker"], [*online, "--previous", "1"*63],
                     [*online, "--previous", "1"*64, "--previous", "1"*64]]:
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args, code=2), {"status": "invalid_arguments"})
        self.connect.assert_not_called()

        for status, headers, body, expected in [
            (302, {"Location": "https://private-marker"}, None, "redirect"),
            (403, {}, None, "http_error"),
            (200, {"Content-Length": str(frontier.MAX_BYTES+1)}, None, "too_large"),
            (200, {}, b"x"*(frontier.MAX_BYTES+1), "too_large"),
            (200, {"Content-Length": "2"}, b"x", "invalid_response"),
            (200, {"Content-Encoding": "gzip"}, None, "invalid_response"),
            (200, {}, b"", "invalid_response"),
            (200, {}, TimeoutError("private-marker"), "timeout"),
            (200, {}, frontier.HTTPException("private-marker"), "unavailable"),
        ]:
            with self.subTest(expected=expected, headers=headers):
                self.connect.reset_mock()
                self.headers.clear()
                self.headers.update(headers)
                self.response.status = status
                self.response.read.side_effect = body if isinstance(body, Exception) else None
                self.response.read.return_value = body
                data = self.cli(*online, code=1)
                self.assertEqual(data["status"], expected)
                self.assertEqual(set(data), {"id", "url", "status", "checked_at"})
                self.connect.assert_called_once()
                self.client.request.assert_called_once()
                self.client.close.assert_called_once()
                if body is None:
                    self.response.read.assert_not_called()
        with patch.object(frontier, "Thread"):
            with patch.object(frontier, "TIMEOUT", 0.01):
                self.assertEqual(self.cli(*online, code=1)["status"], "timeout")

    def test_saved_report(self):
        from datetime import timezone

        source = ["--source", "web"]
        stamp = datetime.now(timezone.utc).replace(microsecond=0)
        offline = self.cli(*source)
        self.assertIsNone(frontier.validate_report(offline, stamp)["sha256"])
        self.response.read.return_value = b"official release notes"
        actual = self.cli(*source, "--online")
        now = datetime.now(timezone.utc)
        checked = frontier.validate_report(actual, now)
        self.assertEqual((checked["id"], checked["sha256"]), ("web", actual["sha256"]))
        self.assertEqual(checked["checked"], datetime.fromisoformat(actual["checked_at"]).date())
        for status in ("timeout", "unavailable", "redirect", "invalid_response", "http_error", "too_large"):
            value = dict(offline, status=status, checked_at=stamp.isoformat())
            self.assertIsNone(frontier.validate_report(value, now)["sha256"])
        for bad in [None, [], {}, dict(actual, url="https://private.invalid"),
                    dict(actual, id="backend"), dict(actual, status="approved"),
                    dict(actual, sha256="abc"), dict(actual, status="timeout"),
                    dict(actual, checked_at=(now+timedelta(days=1)).isoformat()),
                    dict(actual, checked_at="2026-01-01"), dict(actual, checked_at=None),
                    dict(actual, payload="private-marker"), dict(offline, sha256="0"*64)]:
            with self.assertRaisesRegex(ValueError, "^frontier_report$"):
                frontier.validate_report(bad, now)
        self.assertEqual(self.connect.call_count, 1)

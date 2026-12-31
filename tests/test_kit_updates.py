"""Synthetic GitHub only. Real downloads are never part of regression."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_documents as fixtures

sys.path.insert(0, str(fixtures.KIT))
try:
    from templates import kit_updates as u
finally:
    sys.path.pop(0)


def dump(obj):
    return json.dumps(obj).encode()


class Updates(unittest.TestCase):
    def setUp(self):
        self.t = t = fixtures.Documents()
        self.addCleanup(t.doCleanups)
        t.setUp()
        env = patch.dict(os.environ, CI="", GITHUB_ACTIONS="", AI_KIT_OFFLINE="")
        env.start()
        self.addCleanup(env.stop)
        self.root = t.root
        self.cache = self.root/".ai-kit/updates"
        self.path = self.cache/"AegisFlowAIKiT-v7.10.0"
        t.put(".ai-kit/manifest.json", dict(version="7.9.9", config={"project": {}}))
        self.oid = "1"*40
        self.remote = {u.MAIN: self.oid.encode()}
        base = u.RAW + self.oid + "/"
        self.reg = base + "tools/candidate.json"
        self.dist = base + "dist/AegisFlowAIKiT-v7.10.0/"
        files = {k: b"raise RuntimeError()" for k in u.ROOT_FILES | {"common/a", "templates/b", "tests/测试.py"}}
        files["VERSION"] = b"7.10.0\n"
        for k, v in files.items():
            self.remote[self.dist + u.parse.quote(k)] = v
        raw = dump(dict(version="7.10.0", commit="a"*40, sha256={k: u.digest(v) for k,v in files.items()}))
        self.remote[self.dist + "BASELINE.json"] = raw
        report = ("<!-- project-version: 7.10.0 -->\n<!-- release-commit: " + "a"*40 + " -->\n"
                  + "b"*40 + " " + "c"*40 + " " + "d"*40 + " " + u.digest(raw)).encode()
        self.remote[base+"docs/verification/BASELINE-7.10.0.md"] = report
        self.remote[self.reg] = dump(dict(version="7.10.0", maintenance="d"*40, published=dict(
            commit="a"*40, head="b"*40, tree="c"*40, evidence=u.digest(report), manifest=u.digest(raw))))
        self.transport = u.read_url
        fake = patch.object(u, "read_url", side_effect=lambda url, limit: self.remote[url])
        self.net = fake.start()
        self.addCleanup(fake.stop)

    def offer(self):
        u.update(self.root, "enable")
        return u.update(self.root, "status")["ticket"]

    def fetch(self, ticket):
        return u.update(self.root, "fetch", "7.10.0", ticket)

    def test_update_registration(self):
        t = self.t
        (t.root/".ai-kit/manifest.json").unlink()
        t.call(*t.init, "--docs-profile", "standard")
        t.call(*t.manage, "--registration", "--require-updates", "--require-docs", readonly=True)
        t.call(*t.manage, "--registration", "--require-updates", readonly=True)
        self.assertIn("$strict-engineering 查 kit_updates.py", (t.root/"AGENTS.md").read_text("utf8"))
        skill = (t.root/".agents/skills/strict-engineering/SKILL.md").read_text("utf8")
        for marker in ("--registration --require-updates", "scripts/kit_updates.py status",
                       "本窗口用户明确同意", "fetch --approve", "--ticket", "禁止自动执行"):
            self.assertIn(marker, skill)
        self.assertEqual(t.call(t.root/"scripts/kit_updates.py", "status", readonly=True)["status"], "opt-in")
        path = t.root/".ai-kit/manifest.json"
        raw = path.read_bytes()
        for field, value in (("owner", "documents"), ("original", "YQ=="), ("shared", True)):
            state = json.loads(raw)
            state["files"]["scripts/kit_updates.py"][field] = value
            t.put(".ai-kit/manifest.json", state)
            t.call(*t.manage, "--registration", "--require-updates", fail=True, readonly=True)
        path.write_bytes(raw)
        t.put("scripts/kit_updates.py", "keep")
        t.call(*t.manage, "--upgrade")
        self.assertEqual((t.root/"scripts/kit_updates.py").read_bytes(), b"keep")
        t.call(*t.manage, "--registration", "--require-updates", fail=True, readonly=True)

    def test_update_optin(self):
        self.assertEqual(u.update(self.root, "status")["status"], "opt-in")
        self.assertFalse(self.cache.exists())
        collision = self.t.put(".ai-kit/updates/state.json", b"mine")
        with self.assertRaises(ValueError):
            u.update(self.root, "enable")
        self.assertEqual(collision.read_bytes(), b"mine")
        collision.unlink()
        u.update(self.root, "disable")
        self.assertEqual(u.update(self.root, "status")["status"], "disabled")
        with self.assertRaises(ValueError):
            u.update(self.root, "check")
        self.net.assert_not_called()

    def test_update_offline(self):
        u.update(self.root, "enable")
        for key in ("CI", "GITHUB_ACTIONS", "AI_KIT_OFFLINE"):
            with patch.dict(os.environ, {key:"1"}):
                for action in ("status", "check", "fetch"):
                    self.assertEqual(u.update(self.root, action)["status"], "offline")
        self.net.assert_not_called()

    def test_update_ttl(self):
        with patch.object(u.time, "time", return_value=100000) as clock:
            self.offer()
            self.net.reset_mock()
            clock.return_value += u.TTL - 1
            self.assertTrue(u.update(self.root, "status")["reused"])
            self.net.assert_not_called()
            clock.return_value += 1
            self.assertFalse(u.update(self.root, "status")["reused"])
            self.assertEqual(self.net.call_count, 4)

    def test_update_consent(self):
        with patch.object(u.time, "time", return_value=100000) as clock:
            key = self.offer()
            with self.assertRaises(ValueError):
                u.update(self.root, "fetch", "7.9.9", key)
            new = u.update(self.root, "status")["ticket"]
            with self.assertRaises(ValueError):
                self.fetch(key)
            clock.return_value += 1800
            with self.assertRaises(ValueError):
                self.fetch(new)
        self.assertFalse(self.path.exists())

    def candidate(self):
        return dict(version="7.10.0", baseline="7.9.9", release="c"*40,
                    maintenance="d"*40, feedback="a"*64)

    def cli(self, action, *options):
        output = io.StringIO()
        with patch.object(sys, "argv", ["kit_updates.py", "--project-root", str(self.root), action, *options]), \
                redirect_stdout(output):
            code = u.main()
        value = json.loads(output.getvalue())
        if code:
            self.assertEqual(code, 2)
            self.assertEqual(set(value), {"status", "hint"})
            self.assertEqual(value["status"], "unverified")
        return code, value

    def test_update_missing_publication(self):
        ticket = self.offer()
        self.remote[self.reg] = dump(self.candidate())
        args = ("--approve", "7.10.0", "--ticket", ticket)
        self.net.reset_mock()
        with patch.object(u, "download") as download:
            code, result = self.cli("fetch", *args)
            self.assertEqual((code, result["hint"]), (2, "未见正式发布依据，继续当前任务，稍后复查。"))
            self.assertEqual(self.net.call_count, 2)
            self.net.reset_mock()
            self.assertEqual(self.cli("fetch", *args)[0], 2)
            self.net.assert_not_called()
            download.assert_not_called()
        for action in ("status", "check"):
            self.net.reset_mock()
            code, result = self.cli(action)
            self.assertEqual(code, 2)
            self.assertEqual(result["hint"], "未见正式发布依据，继续当前任务，稍后复查。")
            self.assertEqual([c.args[0] for c in self.net.call_args_list], [u.MAIN, self.reg])
            self.assertFalse(self.path.exists())
        with self.assertRaises(KeyError):
            u.discover()

    def test_update_incomplete_registration(self):
        u.update(self.root, "enable")
        default = "Check permission, registration, cache and GitHub. Retry check."
        for bad in ({"version": "7.10.0"}, dict(self.candidate(), published=None),
                    dict(self.candidate(), published={}), dict(self.candidate(), extra=True),
                    dict(self.candidate(), release="d"*40), dict(self.candidate(), maintenance="bad"),
                    dict(self.candidate(), feedback="invalid"), dict(self.candidate(), release=None),
                    dict(self.candidate(), baseline="7.10.0"), dict(self.candidate(), baseline="7.11.0"),
                    dict(self.candidate(), baseline="7.9"), dict(self.candidate(), version=[])):
            with self.subTest(registration=bad):
                self.remote[self.reg] = dump(bad)
                if "published" not in bad and isinstance(bad["version"], str):
                    with self.assertRaises(KeyError):
                        u.discover()
                self.assertEqual(self.cli("check"), (2, dict(status="unverified", hint=default)))
        self.assertFalse(self.path.exists())

    def test_update_publication_retry(self):
        stable = self.remote[self.reg]
        u.update(self.root, "enable")
        with patch.object(u.time, "time", return_value=100000) as clock:
            self.assertEqual(self.cli("status")[1]["status"], "available")
            self.remote[self.reg] = dump(self.candidate())
            clock.return_value += u.TTL - 1
            self.net.reset_mock()
            self.assertTrue(self.cli("status")[1]["reused"])
            self.net.assert_not_called()
            clock.return_value += 1
            self.assertEqual(self.cli("status")[0], 2)
            self.assertEqual(self.net.call_count, 2)
            self.remote[self.reg] = stable
            self.net.reset_mock()
            code, result = self.cli("status")
            self.assertEqual((code, result["status"], result["reused"]), (0, "available", False))
            self.assertEqual(self.net.call_count, 4)
            self.assertFalse(self.path.exists())

    def test_update_unverified_fallback(self):
        u.update(self.root, "enable")
        expected = (2, dict(status="unverified",
                            hint="Check permission, registration, cache and GitHub. Retry check."))
        for key in (u.RAW + self.oid + "/docs/verification/BASELINE-7.10.0.md", self.dist + "BASELINE.json"):
            with patch.dict(self.remote, {key: self.remote[key] + b"\n"}):
                self.assertEqual(self.cli("check"), expected)
        with patch.object(u, "read_url", side_effect=TimeoutError) as net:
            self.assertEqual(self.cli("check"), expected)
            self.assertEqual(net.call_count, 2)
        self.assertFalse(self.path.exists())

    def test_update_published(self):
        altered = json.loads(self.remote[self.reg])
        altered["published"]["tree"] = "0"*40
        self.remote[self.reg] = dump(altered)
        with self.assertRaises(ValueError):
            self.offer()
        self.remote[self.reg] = dump(dict(version="7.10.0"))
        with self.assertRaises(KeyError):
            self.offer()
        self.assertFalse(self.path.exists())
        with self.assertRaises(ValueError):
            u.decode(b'{"version":"1","version":"2"}')

    def test_update_changed(self):
        key = self.offer()
        for url, data in list(self.remote.items()):
            self.remote[url.replace(self.oid, "2"*40)] = data
        self.remote[u.MAIN] = b"2"*40
        with self.assertRaises(ValueError):
            self.fetch(key)
        self.assertFalse(self.path.exists())
        self.assertFalse(u.update(self.root, "status")["reused"])

    def test_update_digest(self):
        key = self.offer()
        self.remote[self.dist+"common/a"] = b"corrupt"
        with self.assertRaises(ValueError):
            self.fetch(key)
        self.assertEqual([p.name for p in self.cache.iterdir()], ["state.json"])
        self.remote[self.dist+"BASELINE.json"] += b" "
        with self.assertRaises(ValueError):
            u.update(self.root, "check")

    def test_update_paths(self):
        files = json.loads(self.remote[self.dist+"BASELINE.json"])["sha256"]
        for name in ("common/../x", "tests/.git/y", "common/A", "templates/nul.txt",
                     "common/C:x", "common/a/b", "common/.\\x", "/tmp/file"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                u.file_map({**files, name: "0"*64})
        with patch.object(u, "connection") as client:
            response = client.return_value.getresponse.return_value.__enter__.return_value
            response.status = 302
            with self.assertRaises(ValueError):
                self.transport(u.MAIN, 80)
            self.assertEqual(client.return_value.request.call_count, 1)
            with self.assertRaises(ValueError):
                self.transport("https://example.invalid/", 80)
            client.assert_called_once()

    def test_update_tunnel(self):
        official = "api.github.com"
        with patch.object(u.request, "getproxies") as proxies, patch.object(u.request, "proxy_bypass") as bypass, \
                patch.object(u, "HTTPSConnection") as tunnel, patch.object(u, "tls"), patch.object(u, "Direct") as direct:
            bypass.return_value = False
            proxies.return_value = {"https": "http://localhost:8080"}
            self.assertIs(u.connection(official), tunnel.return_value)
            tunnel.return_value.set_tunnel.assert_called_once_with(official, 443)
            direct.assert_not_called()
            for invalid in ("http://example.invalid:80", "http://user@127.0.0.1:8080", "http://127.0.0.1:80/path"):
                proxies.return_value = {"https": invalid}
                with self.assertRaises(ValueError):
                    u.connection(official)
            tunnel.assert_called_once_with("127.0.0.1", 8080, timeout=10, context=u.tls())
            proxies.return_value = {"https": "http://127.0.0.1:8080"}
            tunnel.return_value.request.side_effect = u.ssl.SSLCertVerificationError()
            with patch.object(u, "read_url", self.transport), self.assertRaises(ValueError):
                u.metadata(u.MAIN, 80)
            tunnel.return_value.request.assert_called_once()
            bypass.return_value = True
            self.assertIs(u.connection(official), direct.return_value)

    def test_update_addresses(self):
        host = "raw.githubusercontent.com"
        with patch.object(u, "tls") as tls, patch.object(u.socket, "getaddrinfo") as dns, \
                patch.object(u.socket, "socket") as socket, patch.object(u.Direct, "preferred", {}):
            dns.return_value = [(u.socket.AF_INET, 1, 0, "", ("192.0.2." + i, 443)) for i in "12"]
            client = u.Direct(host)
            secure = tls.return_value.wrap_socket
            secure.side_effect = [TimeoutError(), socket.return_value]
            client.connect()
            self.assertEqual(secure.call_count, 2)
            self.assertEqual(secure.call_args.kwargs["server_hostname"], host)
            self.assertEqual(client.preferred[host], ("192.0.2.2", 443))
            secure.side_effect = u.ssl.SSLCertVerificationError()
            with self.assertRaises(ValueError):
                client.connect()
            self.assertEqual(secure.call_count, 3)
            socket.return_value.__enter__.return_value.connect.assert_called_with(("192.0.2.2", 443))

    def test_update_download(self):
        before = (self.root/".ai-kit/manifest.json").read_bytes()
        key = self.offer()
        self.assertEqual(self.fetch(key)["status"], "downloaded")
        self.assertEqual((self.path/"VERSION").read_bytes(), b"7.10.0\n")
        self.assertEqual((self.root/".ai-kit/manifest.json").read_bytes(), before)
        self.assertFalse((self.root/"scripts").exists())
        with self.assertRaises((KeyError, ValueError)):
            self.fetch(key)
        local = u.update(self.root, "status")
        self.assertEqual(local["status"], "cached")
        self.assertNotIn("ticket", local)
        (self.path/"VERSION").write_bytes(b"edited")
        with self.assertRaises(ValueError):
            u.update(self.root, "status")
        self.assertEqual((self.path/"VERSION").read_bytes(), b"edited")

    def test_update_binding(self):
        key = self.offer()
        copy = self.root.with_name("copy")
        self.root.rename(copy)
        with self.assertRaises(ValueError):
            u.update(copy, "fetch", "7.10.0", key)
        self.assertFalse((copy/".ai-kit/updates"/self.path.name).exists())

    def test_update_no_downgrade(self):
        for v in ("7.10.0", "8.0.0"):
            self.t.put(".ai-kit/manifest.json", dict(version=v, config={"project": {}}))
            u.update(self.root, "enable")
            self.assertEqual(u.update(self.root, "status")["status"], "no-newer")
        self.net.side_effect = [TimeoutError(), self.remote[u.MAIN]]
        self.assertEqual(u.metadata(u.MAIN, 80), self.remote[u.MAIN])
        self.net.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            u.update(self.root, "check")
        self.assertFalse(self.path.exists())

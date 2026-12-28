"""Production sign-off CLI exercised only against synthetic, disposable reports."""
import hashlib
import json
import unittest

import test_assurance


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SiteClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = test_assurance.Assurance()
        cls.addClassCleanup(fixture.doCleanups)
        fixture.setUp()
        cls.g = fixture.g
        cls.g.approve()
        cls.g.tool("release_build")
        cls.args, cls.record, cls.original, _ = fixture.signoff_fixture()
        cls.report = cls.args[3]
        cls.clock = cls.g.work / "clock.json"

    def prepare(self, day="2026-12-29", *, status="PASS", **values):
        note = dict(self.original, date=day, results={"REQ-1": dict(status=status, evidence="lab")})
        self.record.write_bytes(json.dumps(note).encode())
        receipt = dict(purpose="signoff-time-v1", site="LAB", source="clock-1", authorized_by="QA-1",
                       verified_utc="2026-12-28T16:30:00Z", utc_offset="+08:00",
                       deployment_id=note["deployment_id"], manifest_sha256=note["manifest_sha256"],
                       report_sha256=digest(self.report), record_sha256=digest(self.record))
        receipt.update(values)
        self.clock.write_bytes(json.dumps(receipt).encode())
        return self.options()

    def options(self):
        return ["--require-site-clock", "LAB", "--site-clock", self.clock,
                "--site-clock-sha256", digest(self.clock)]

    def check(self, options, expected="FAIL"):
        folder = self.g.out / "acceptance"
        before = set(folder.glob("*.json"))
        inputs = [self.report, self.record, self.clock]
        hashes = list(map(digest, inputs))
        output = self.g.tool("acceptance", *self.args, *options, ok=expected in ("PLAN", "ACCEPTED"))
        self.assertEqual(list(map(digest, inputs)), hashes)
        added = set(folder.glob("*.json")) - before
        if expected in ("ACCEPTED", "INCOMPLETE"):
            self.assertEqual(len(added), 1)
            saved = json.loads(added.pop().read_bytes())
            if expected == "INCOMPLETE":
                self.assertEqual(output["status"], "FAIL")
                output = saved
            else:
                self.assertEqual(output, saved)
        else:
            self.assertFalse(added)
        self.assertEqual(output["status"], expected)
        return output

    def test_clock_calendar(self):
        for day, utc, offset, expected in (
                ("2026-12-29", "2026-12-28T23:59:59Z", "+00:00", None),
                ("2026-12-29", "2026-12-29T00:00:00Z", "+00:00", "2026-12-29"),
                ("2026-12-29", "2026-12-28T16:30:00Z", "+08:00", "2026-12-29"),
                ("2026-12-29", "2026-12-28T16:30:00Z", "-08:00", None),
                ("2024-02-29", "2024-03-01T00:01:00Z", "-03:30", "2024-02-29"),
                ("2024-02-29", "2024-02-28T18:15:00Z", "+05:45", "2024-02-29"),
                ("2024-02-29", "2024-02-28T18:14:59Z", "+05:45", None),
                ("2026-01-01", "2025-12-31T10:00:00Z", "+14:00", "2026-01-01"),
                ("2025-12-31", "2026-01-01T11:59:59Z", "-12:00", "2025-12-31"),
                ("2000-02-29", "2026-12-28T00:00:00Z", "+00:00", "2026-12-28"),
                ("2999-12-31", "2026-12-28T00:00:00Z", "+00:00", None)):
            with self.subTest(day=day, utc=utc, offset=offset):
                options = self.prepare(day, verified_utc=utc, utc_offset=offset)
                if expected:
                    result = self.check(options, "ACCEPTED")
                    self.assertEqual(result["site_clock"], dict(site="LAB", site_date=expected,
                                     verified_utc=utc, utc_offset=offset, sha256=digest(self.clock)))
                else:
                    self.assertIn("站点日期", self.check(options)["reason"])

    def test_clock_contract(self):
        for key, invalid in {
                "utc_offset": ["+14:01", "-12:01", "-00:00", "+08:60", "+8:00", "Z", "+０８:00", 8],
                "verified_utc": ["2026-12-28", "2026-12-28T16:30:00", "2026-12-28T16:30:00+00:00",
                                 "2026-02-29T00:00:00Z", "2026-12-28T24:00:00Z",
                                 "2026-12-28T23:60:00Z", "2026-12-28T23:59:60Z", None],
                "authorized_by": [" ", False], "source": ["", None], "site": ["OTHER"],
                "purpose": ["plan"], "extra": ["unexpected"], "deployment_id": ["OTHER"],
                "manifest_sha256": ["0"*64], "record_sha256": ["0"*64], "report_sha256": ["0"*64],
        }.items():
            for value in invalid:
                with self.subTest(key=key, value=value):
                    self.check(self.prepare(**{key: value}))
        for utc, offset in (("9999-12-31T23:59:59Z", "+14:00"), ("0001-01-01T00:00:00Z", "-12:00")):
            self.check(self.prepare(verified_utc=utc, utc_offset=offset))

    def test_clock_binding(self):
        for path in (self.report, self.record, self.clock):
            options = self.prepare()
            data = path.read_bytes()
            try:
                path.write_bytes(data + b" ")
                self.check(options)
                path.write_bytes(b'{"deployment_id":"WRONG",' + data[1:])
                if path == self.clock:
                    self.check(self.options())
                else:
                    receipt = json.loads(self.clock.read_bytes())
                    receipt["report_sha256" if path == self.report else "record_sha256"] = digest(path)
                    self.clock.write_bytes(json.dumps(receipt).encode())
                    self.check(self.options())
            finally:
                path.write_bytes(data)
        options = self.prepare()
        for mask in range(1, 7):
            self.check([arg for i, arg in enumerate(options) if mask & (1 << (i // 2))])
        self.check(options[:-1] + [""])
        for index in (0, 2, 4):
            self.check(options + options[index:index+2])
        self.check(options[:3] + [self.g.work / "absent"] + options[4:])
        self.clock.write_bytes(b"{}")
        self.check(self.options())

    def test_clock_compatibility(self):
        options = self.prepare("2999-12-31")
        self.assertNotIn("site_clock", self.check([], "ACCEPTED"))
        self.check(options + ["--dry-run"])
        options = self.prepare(status="FAIL")
        self.check(options + ["--dry-run"], "PLAN")
        self.assertEqual(self.check(options, "INCOMPLETE")["outstanding"], ["REQ-1"])
        self.check(self.prepare("2025-02-29"))

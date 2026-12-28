"""Synthetic measurement contracts, including the installed CLI."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from kit_sandbox import workspace
from templates import lifecycle as lc


KIT = Path(__file__).resolve().parents[1]


def fixture(count=1, bases=("human",)):
    common = dict(comparison_id="C1", source="synthetic", cohort="kit")
    register = dict(**common, usage_owner=bases[0], conditions_ref="R1", tasks=[])
    data = dict(register=register, outcomes={}, receipts={}, clocks={}, batches=[])
    for basis in bases:
        data["batches"].append(dict(**common, conditions_ref="R1", time_basis=basis, precision="ms", rounding="ceil",
                                    origin="O1", samples=[]))
    for i in range(count):
        task = f"T{i}"
        spec = dict(model="M", scope="S", acceptance="A")
        register["tasks"].append(dict(task=task, order="BA" if i % 2 else "AB", **spec))
        data["outcomes"][task] = {}
        for batch in data["batches"]:
            row = dict(task=task, order=register["tasks"][-1]["order"])
            batch["samples"].append(row)
            basis = batch["time_basis"]
            for j, side in enumerate(("before", "after")):
                n = 2*i+j
                uid, cid = f"U{n}", f"{basis}-{n}"
                data["outcomes"][task][side] = uid
                usage = dict(input_tokens=90-30*j, output_tokens=10, cached_input_tokens=20,
                             reads=2, rework=0, passed=True, acceptance_ref=f"A{n}", read_plan_ref=f"R{n}")
                data["receipts"][uid] = dict(task=task, side=side, **usage)
                row[side] = dict(**spec, **usage, usage_ref=uid, clock_ref=cid, minutes=1, elapsed_ms=40)
                worker = "P1" if basis == "human" else "machine"
                data["clocks"][cid] = dict(usage_ref=uid, time_basis=basis,
                                           work=[[worker, 40*n, 40*n+40]], pauses=[])
    return data


class Measurement(unittest.TestCase):
    def invalid(self, data, reason):
        with self.assertRaisesRegex(ValueError, reason):
            lc.reconcile(data)

    def test_strict_cohort(self):
        batch = fixture()["batches"][0]
        expected = lc.metrics(batch)
        for group in ("kit", "project"):
            batch["cohort"] = group
            for key in ("task", "before", "after"):
                row = batch["samples"][0]
                target = row if key == "task" else row[key]
                for bad in (None, "other", "project" if group == "kit" else "kit"):
                    target["cohort"] = bad
                    self.assertEqual(lc.metrics(batch), expected)
                    with self.assertRaisesRegex(ValueError, "study_scope"):
                        lc.metrics(batch, require_cohort=True)
                del target["cohort"]
        del batch["cohort"]
        self.assertEqual(lc.metrics(batch), expected)
        for rows in ([], batch["samples"]):
            with self.assertRaisesRegex(ValueError, "study_scope"):
                lc.metrics(dict(batch, samples=rows), require_cohort=True)

    def test_study_cohort(self):
        for group in ("kit", "project"):
            for mask in range(8):
                batch = dict(fixture()["batches"][0], cohort=group)
                row = batch["samples"][0]
                for i, obj in enumerate((row, row["before"], row["after"])):
                    if mask & (1 << i):
                        obj["cohort"] = group
                self.assertEqual(lc.study(batch)["paired"], lc.metrics(batch, require_cohort=True))
                row["before"].update(passed=False, cohort=None)
                row["after"] = None
                with self.assertRaisesRegex(ValueError, "study_scope"):
                    lc.study(batch)

    def test_audit_receipts(self):
        data = fixture(2, ("machine", "human"))
        saved = deepcopy(data)
        report = lc.reconcile(data)
        self.assertEqual(data, saved)
        self.assertEqual((report["total_tokens"], report["unique_receipts"]), (340, 4))
        self.assertEqual(report["benefit"], "unknown")
        data["batches"].reverse()
        self.assertEqual(lc.reconcile(data), report)
        point = data["batches"][0]["samples"][0]["before"]
        for field, value in (("usage_ref", "U2"), ("acceptance_ref", "A2"), ("input_tokens", 91),
                             ("passed", 1), ("read_plan_ref", " "), ("clock_ref", "machine-0"),
                             ("model", "different"), ("scope", "other"), ("acceptance", "other")):
            old = point[field]
            point[field] = value
            self.invalid(data, "audit_")
            point[field] = old
        for field, value in (("comparison_id", "C2"), ("source", "measured"), ("cohort", "project")):
            bad = deepcopy(data)
            bad["batches"][1][field] = value
            self.invalid(bad, "audit_")
        bad = deepcopy(data)
        bad["batches"][1]["samples"][0]["order"] = "BA"
        self.invalid(bad, "audit_order")
        bad = deepcopy(data)
        bad["batches"][0]["conditions_ref"] = "R2"
        self.invalid(bad, "audit_scope")
        data["outcomes"]["T1"]["before"] = "U0"
        self.invalid(data, "audit_")

    def test_audit_partition(self):
        empty = lc.reconcile(fixture(0))
        self.assertIsNone(empty["total_tokens"])
        data = fixture(2)
        row = data["batches"][0]["samples"][1]
        row["before"]["passed"] = data["receipts"]["U2"]["passed"] = False
        row["after"] = None
        self.invalid(data, "audit_")
        data["outcomes"]["T1"]["after"] = None
        del data["receipts"]["U3"], data["clocks"]["human-3"]
        for status in ("excluded", "not_run"):
            task = dict(data["register"]["tasks"][0], task=status)
            data["register"]["tasks"].append(task)
            data["outcomes"][status] = dict(status=status, reason="unavailable")
        result = lc.reconcile(data)
        self.assertEqual((result["total_tokens"], result["not_run"], result["excluded"]), (270, 1, 1))
        stats = result["times"]["human"]
        self.assertEqual((stats["included"], stats["unpaired"], stats["excluded"], stats["failed"]["before"]),
                         (1, 1, 1, 1))
        self.assertEqual(result["paired_saved_tokens"], 30)
        data["outcomes"]["not_run"]["reason"] = ""
        self.invalid(data, "audit_")
        del data["outcomes"]["not_run"]
        self.invalid(data, "audit_")

    def test_audit_windows(self):
        data = fixture(2)
        clock = data["clocks"]["human-0"]
        clock["work"] += [["P1", 10, 40], ["P2", 0, 15]]
        clock["pauses"] = [["P1", 5, 15], ["P1", 10, 20]]
        self.assertEqual(lc.reconcile(data)["times"]["human"]["before_ms"], 80)
        for bad in (["P1", 30, 50], ["P3", 0, 1], ["P1", False, 4], [" ", 0, 1]):
            clock["pauses"].append(bad)
            self.invalid(data, "audit_")
            clock["pauses"].pop()
        for key in ("human-1", "human-2"):
            other = data["clocks"][key]
            old = other["work"]
            other["work"] = [["P1", 39, 79]]
            self.invalid(data, "audit_overlap")
            other["work"] = old
        clock["work"] = [["P1", 0, 20], ["P1", 30, 50]]
        clock["pauses"] = [["P1", 10, 40]]
        self.invalid(data, "audit_pause")

    def test_audit_precision(self):
        data = fixture()
        batch = data["batches"][0]
        point = batch["samples"][0]["before"]
        point["minutes"] = 0
        self.invalid(data, "audit_minutes")
        batch["rounding"] = "floor"
        batch["samples"][0]["after"]["minutes"] = 0
        self.assertEqual(lc.reconcile(data)["times"]["human"]["overlap"], "checked")
        batch.update(precision="minutes", origin=None, rounding=None)
        self.invalid(data, "audit_")
        for i, side in enumerate(("before", "after")):
            del batch["samples"][0][side]["elapsed_ms"]
            c = data["clocks"][f"human-{i}"]
            del c["work"], c["pauses"]
            c["minutes"] = 0
        result = lc.reconcile(data)["times"]["human"]
        self.assertIsNone(result["before_ms"])
        self.assertEqual(result["overlap"], "unknown")

    def test_audit_boundaries(self):
        for basis in ("machine", "human"):
            data = fixture(bases=(basis,))
            batch = data["batches"][0]
            batch["source"] = data["register"]["source"] = "measured"
            row = batch["samples"][0]
            clock = data["clocks"][basis+"-0"]
            clock["pauses"] = deepcopy(clock["work"])
            row["before"].update(elapsed_ms=0, minutes=0)
            row["after"]["input_tokens"] = data["receipts"]["U1"]["input_tokens"] = 120
            result = lc.reconcile(data)
            self.assertEqual((result["paired_saved_tokens"], result["benefit"]), (-30, "unknown"))
            row["before"]["passed"] = data["receipts"]["U0"]["passed"] = False
            self.assertIsNone(lc.reconcile(data)["paired_saved_tokens"])
            for name in ("clocks", "receipts"):
                bad = deepcopy(data)
                bad[name]["extra"] = {}
                self.invalid(bad, "audit_population")
            batch["origin"] = None
            self.invalid(data, "audit_id")
            batch["origin"] = "O1"
            data["batches"].append(batch)
            self.invalid(data, "audit_basis")

    def test_audit_cli(self):
        root = workspace(self)
        target = root/"app"
        subprocess.check_output([sys.executable, "-B", str(KIT/"init_ai_kit.py"), "--stack", "general",
                                 "--all", "--skill-policy", "local", "--project-root", str(target), "--json"],
                                cwd=root)
        def run(body, command, *args, status=0):
            p = target/"input.json"
            p.write_bytes(body)
            proc = subprocess.run([sys.executable, "-B", "scripts/lifecycle.py", command,
                                   "--input", "input.json", *args], cwd=target, capture_output=True)
            self.assertEqual(p.read_bytes(), body)
            self.assertEqual(proc.returncode, status, (proc.stdout, proc.stderr))
            self.assertEqual(proc.stderr, b"")
            return json.loads(proc.stdout)
        data = fixture()
        example = (target/"LIFECYCLE.md").read_text("utf8").split("<!-- audit-example -->")[1]
        self.assertEqual(json.loads(example.split("```json")[1].split("```")[0]), data)
        raw = json.dumps(data).encode()
        self.assertEqual(run(raw, "reconcile"), lc.reconcile(data))
        self.assertEqual(run(b'{"x":0,"x":1}', "reconcile", status=1)["reason"], "duplicate_field")
        batch = data["batches"][0]
        run(json.dumps(batch).encode(), "metrics", "--require-cohort", "--require-time-basis",
            "--require-elapsed-ms")
        for value in ("-1", "1200"):
            self.assertEqual(run(raw, "reconcile", "--budget", value, status=1)["reason"], "budget_option")
        run(raw, "reconcile", "--require-cohort", status=1)
        run(raw, "reconcile", "--require-time-basis", status=1)
        del batch["cohort"]
        run(json.dumps(batch).encode(), "metrics", "--require-cohort", status=1)

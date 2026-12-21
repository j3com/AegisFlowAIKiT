from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
from kit_sandbox import workspace
import unittest

KIT = Path(__file__).resolve().parents[1]


def save(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


class Governance(unittest.TestCase):
    def setUp(self):
        self.work = workspace(self)
        self.root = self.work/"demo"
        self.root.mkdir()
        self.env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
                        CODEX_HOME=str(self.work/"home"), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_COUNT="0", GIT_AUTHOR_NAME="Lab",
                        GIT_COMMITTER_NAME="Lab", GIT_AUTHOR_EMAIL="lab@example.invalid",
                        GIT_COMMITTER_EMAIL="lab@example.invalid")
        self.exec(sys.executable, KIT/"init_ai_kit.py", "--stack", "general", "--all")
        route = (self.root/"ROADMAP.md").read_text("utf8")
        self.file("ROADMAP.md", route+"|1.0.0|REQ-1|TASK-3|verified|Smoke request returns HTTP 200|make.py|TEST-4|test_sample.py#test_case|\n")
        self.cfg = self.root/"deploy/config"
        self.out = self.root/".ai-output"
        self.dest = self.out/"releases/demo-1.0.0"
        self.file("VERSION", "1.0.0")
        self.file("make.py", 'from pathlib import Path\nPath("dist").mkdir(exist_ok=True)\nPath("dist/new.txt").write_text("new")')
        self.file("test_sample.py", "import unittest\nclass Case(unittest.TestCase):\n def test_case(self): self.assertTrue(True)\n")
        save(self.cfg/"build.json", {"commands":[["{python}", "make.py"]], "product":"demo",
                                     "artifacts":[{"pattern":"dist"}]})
        with (self.root/".gitignore").open("a") as fp:
            fp.write("dist/\n")
        self.registration = {
            "format": 1, "product": "demo", "version": "1.0.0",
            "trace": [{"requirement": "REQ-1", "decision": "ADR-2", "task": "TASK-3",
                       "test": "TEST-4", "acceptance": "Smoke request returns HTTP 200"}],
            "tests": {"TEST-4": {"ids": [".:test_sample.Case.test_case"]}}}
        save(self.cfg/"trace.json", self.registration)
        self.exec("git", "init", "-q")
        self.commit()

    def file(self, name, data):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")

    def commit(self):
        self.exec("git", "add", ".")
        self.exec("git", "commit", "-m", "feat: sample change")

    def exec(self, *cmd, ok=True):
        result = subprocess.run(cmd, cwd=self.root, env=self.env, encoding="utf-8",
                                errors="replace", timeout=60, capture_output=True)
        self.assertEqual(result.returncode == 0, ok, (cmd, result.stdout[-900:], result.stderr[-500:]))
        return result.stdout

    def tool(self, name, *args, **kw):
        if name == "release_build" and hasattr(self, "pin") and "--approval-sha256" not in args:
            args = (*args, "--approval-sha256", self.pin)
        return json.loads(self.exec(sys.executable, "deploy/" + name + ".py", *args, **kw))

    def test_bad_test_blocks_build(self):
        self.file("test_sample.py", "import unittest\nclass Case(unittest.TestCase):\n def test_case(self): self.fail('expected')\n")
        self.commit()
        self.tool("release_build", ok=False)
        self.assertFalse(self.dest.exists())
        self.assertFalse((self.root/"dist").exists())

    def test_stale(self):
        self.file("dist/stale.txt", "legacy")
        os.utime(self.root/"dist/stale.txt", (1000000000, 1000000000))
        self.tool("release_build", "--stage", "development", ok=False)
        self.assertFalse(self.dest.exists())

    def test_no_formal_package_without_materials(self):
        self.tool("release_build", "--stage", "development")
        self.tool("delivery", "--release", self.dest, "--type", "offline", ok=False)
        self.assertFalse((self.out/"delivery").exists())


    def integration(self):
        path = self.cfg/"quality.json"
        policy = json.loads((path if path.exists() else self.cfg/"quality.example.json").read_bytes())
        needs = self.tool("quality_gate", "--stage", "staging")["required"]
        checks = {
            "integration": "import json;from pathlib import Path;assert json.loads(Path('deploy/config/build.json').read_bytes())['product']=='demo'",
            "compatibility": "from pathlib import Path;assert Path('VERSION').read_text()=='1.0.0'",
            "recovery": "from pathlib import Path;assert any(Path('.ai-kit/backups').glob('*.json'))",
        }
        added = False
        for key in needs:
            if key in checks and key not in policy["commands"]:
                policy["commands"][key] = ["{python}", "-c", checks[key]]
                added = True
        if added:
            save(path, policy)
            self.commit()
        self.staging = self.tool("quality_gate", "--stage", "staging", "--run")
        return self.staging

    def seal(self, staging):
        result = self.tool("quality_gate", "--finalize", "--staging-id", staging["id"],
                           "--staging-sha256", staging["staging_sha256"])
        self.pin = result["approval_sha256"]

    def approve(self, finalize=True):
        if finalize:
            self.integration()
        draft = self.tool("quality_gate", "--prepare")
        path = Path(draft["path"])
        record = json.loads(path.read_bytes())
        record["reviewer"] = "independent-test-reviewer"
        for key in record["checks"]:
            name = ".ai-output/reviews/" + key + ".md"
            self.file(name, f"Sample fixture for {key} {record['commit']}")
            record["checks"][key] = {"result":"PASS", "evidence":name}
        save(path, record)
        if finalize:
            self.seal(self.staging)
        return path

    def test_review_and_command_evidence(self):
        save(self.cfg/"quality.json", {"mode": "standard", "minimum_risk": "L0",
             "commands": {"integration": ["{python}", "-B", "-m", "unittest", "test_sample"]}})
        self.commit()
        self.approve()
        self.tool("release_build")
        manifest = json.loads((self.dest/"manifest.json").read_bytes())
        gate = json.loads((self.out/"gates"/(manifest["verification"]+".json")).read_bytes())
        self.assertEqual(gate, manifest["gate"])
        self.assertIn("payload_sha256", gate)
        check = gate["checks"]["integration"]
        log = self.out/"gates"/(gate["id"]+".integration.log")
        self.assertEqual(check["sha256"], hashlib.sha256(log.read_bytes()).hexdigest())
        evidence = self.out/"reviews/integration.md"
        self.assertEqual(check["review_sha256"], hashlib.sha256(evidence.read_bytes()).hexdigest())

    def test_scope_bound_to_approval(self):
        first = self.integration()
        head = first["commit"]
        event = dict(mode="push", base=self.exec("git", "rev-parse", "HEAD^").strip(),
                     head=head, checkout=head)
        self.env["AI_KIT_RISK_EVENT"] = json.dumps(event)
        approval = self.approve(finalize=False)
        error = self.tool("quality_gate", "--finalize", "--staging-id", first["id"],
                          "--staging-sha256", first["staging_sha256"], ok=False)
        self.assertIn("范围", error["reason"])
        stage = self.tool("quality_gate", "--stage", "staging", "--require-event", "--run")
        self.assertEqual(stage["scope"]["event"], event)
        ready = self.tool("quality_gate", "--stage", "staging", "--require-event", "--ready")
        self.assertEqual(ready["scope"], stage["scope"])
        doctor = json.loads(self.exec(sys.executable, KIT/"doctor_release.py", "doctor", "--json", ok=False))
        self.assertIn(stage["scope"], [row.get("scope") for row in doctor])
        self.assertEqual(json.loads(approval.read_bytes())["scope"], stage["scope"])
        self.seal(stage)
        del self.env["AI_KIT_RISK_EVENT"]
        self.assertIn("范围", self.tool("release_build", ok=False)["reason"])
        self.assertFalse(self.dest.exists())
        self.env["AI_KIT_RISK_EVENT"] = json.dumps(event)
        self.tool("release_build")
        manifest = json.loads((self.dest/"manifest.json").read_bytes())
        self.assertEqual(manifest["gate"]["scope"], stage["scope"])

    def test_legacy_scope_evidence_rejected(self):
        stage = self.integration()
        path = self.approve(finalize=False)
        review = json.loads(path.read_bytes())
        legacy = dict(review, format=52)
        del legacy["scope"]
        save(path, legacy)
        args = ["--finalize", "--staging-id", stage["id"], "--staging-sha256"]
        result = self.tool("quality_gate", *args, stage["staging_sha256"], ok=False)
        self.assertIn("旧审核", result["reason"])
        save(path, review)
        report = self.out/"gates"/(stage["id"]+".json")
        old = json.loads(report.read_bytes())
        del old["scope"]
        save(report, old)
        pin = hashlib.sha256(report.read_bytes()).hexdigest()
        self.assertIn("范围", self.tool("quality_gate", *args, pin, ok=False)["reason"])
        self.assertEqual(review, json.loads(path.read_bytes()))

    def test_scope_changed_during_build(self):
        with (self.root/"make.py").open("a") as out:
            out.write("\nimport subprocess\nsubprocess.run(['git','tag','v0.9.0','HEAD^'],check=True)\n")
        self.commit()
        self.approve()
        self.assertIn("范围", self.tool("release_build", ok=False)["reason"])
        self.assertFalse(self.dest.exists())

    def test_bad_approval(self):
        path = self.approve()
        record = json.loads(path.read_bytes())
        record["commit"] = "0"*40
        save(path, record)
        r = self.tool("release_build", ok=False)
        self.assertIn("commit", r["reason"])
        self.assertFalse(self.dest.exists())

    def test_untagged_motor_delete(self):
        self.integration()
        self.file("motor_control/state.py", "ACTIVE = False")
        self.commit()
        (self.root/"motor_control/state.py").unlink()
        self.commit()
        args = ("quality_gate", "--stage", "staging")
        self.assertEqual(self.tool(*args)["risk"], "L4")
        error = self.tool(*args, "--run", ok=False)
        self.assertIn("authorization", error["reason"])
        self.assertIn("simulation", error["reason"])

    def test_untagged_motor_move(self):
        self.assertEqual(self.integration()["status"], "PASS")
        self.file("motor_control/state.py", "ACTIVE = False")
        self.commit()
        base = self.exec("git", "rev-parse", "HEAD").strip()
        (self.root/"motor_control/state.py").rename(self.root/"state.py")
        self.commit()
        self.file("notes.md", "after move")
        self.commit()
        for args in (("--base", base), ()):
            with self.subTest(args=args):
                plan = self.tool("quality_gate", "--stage", "staging", *args)
                result = self.tool("quality_gate", "--stage", "staging", *args, "--run", ok=False)
                self.assertEqual(plan["risk"], "L4")
                for name in ("authorization", "simulation"):
                    self.assertIn(name, plan["required"])
                    self.assertIn(name, result["reason"])

    def test_risk_cannot_be_lowered(self):
        self.file("src/protocols/version.py", "VERSION = 2")
        self.commit()
        self.assertEqual(self.tool("quality_gate", "--risk", "L0")["risk"], "L3")
        self.file("ui/app.css", "body {}")
        self.file("motor_control/state.py", "OK = 0")
        plan = self.tool("quality_gate", "--stage", "development")
        self.assertIn("simulation", plan["required"])
        self.assertIn("visual", plan["required"])
        self.assertEqual(plan["risk"], "L4")
        self.assertFalse(self.out.exists())

    def test_dev_cannot_deploy_prod(self):
        rel = self.tool("release_build", "--stage", "development")
        save(self.cfg/"deploy.json", {"environments": {"production": {"product":"demo", "type":"files",
             "root":str(self.work/"site"), "stage":"development"}}})
        self.tool("deploy", "--release", rel["release"], "--env", "production", "--apply",
                  "--confirm", "production", "--manifest-sha256", rel["manifest_sha256"], ok=False)
        self.assertFalse((self.work/"site").exists())

    def test_customer_lifecycle(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ready")

        self.approve()
        rel = self.tool("release_build")
        self.assertEqual(rel["gate"], "PASS")
        self.tool("delivery", "--release", self.dest, "--type", "offline", ok=False)
        with ThreadingHTTPServer(("127.0.0.1",0), Endpoint) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                settings = {"product":"demo","root":str(self.work/"site"),"type":"files",
                            "checks":[{"type":"http","url":f"http://127.0.0.1:{server.server_port}/","contains":"ready"}]}
                save(self.cfg/"deploy.json", {"environments":{"prod":settings}})
                args = ["--release",self.dest,"--env","prod","--apply","--confirm","prod"]
                self.tool("deploy", *args, ok=False)
                deployment = self.tool("deploy", *args, "--manifest-sha256",rel["manifest_sha256"])
                self.assertEqual(deployment["field_acceptance"],"NOT_RUN")
            finally:
                server.shutdown()
        attachments = {}
        for group in ("dependencies","examples","manuals","evidence","changes"):
            name = ".ai-output/" + group + ".txt"
            self.file(name,group)
            attachments[group] = [name]
        save(self.cfg/"delivery.json",attachments)
        self.tool("delivery","--release",self.dest,"--type","offline",ok=False)
        for checks in (["files", "file"], "http", ["unrecognized"]):
            save(self.work/"incomplete.json", dict(deployment, checks=checks))
            r = self.tool("delivery","--release",self.dest,"--type","offline","--report",
                          self.work/"incomplete.json",ok=False)
            self.assertIn("服务或设备检查", r["reason"])
        bundle = self.tool("delivery","--release",self.dest,"--type","offline","--report",deployment["report"])
        self.tool("delivery","--verify",bundle["folder"])
        record = self.work/"signoff.json"
        note = {"deployment_id":deployment["deployment_id"], "manifest_sha256":rel["manifest_sha256"],
                "accepted_by":"lab","date":"2026-12-15","results":{"REQ-1":{"status":"NOT_RUN","evidence":"lab-only"}}}
        save(record,note)
        args = ["--release",self.dest,"--report",deployment["report"],"--record",record]
        self.tool("acceptance",*args,ok=False)
        note["results"]["REQ-1"]["status"]="PASS"
        save(record,note)
        self.assertEqual(self.tool("acceptance",*args)["status"],"ACCEPTED")

    def test_identity_change_and_reuse(self):
        skill = self.work/"home/skills/code-review/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: code-review\ndescription: external\n---\n")
        root = self.work/"another"
        self.exec(sys.executable,KIT/"init_ai_kit.py","--stack","android","--theme","teal","--all",
                  "--project-root",root,"--profile","robot","--governance","strict","--ui-profile","robot-remote")
        self.assertFalse((root/".agents/skills/code-review/SKILL.md").exists())
        self.assertTrue((root/"docs/operations/TEMPLATE.md").exists())
        policy = json.loads((root/"deploy/config/quality.example.json").read_bytes())
        self.assertEqual(policy["minimum_risk"], "L3")
        self.assertEqual(policy["mode"],"strict")
        self.assertIn("robot-remote",(root/"AGENTS.md").read_text(encoding="utf-8"))

    def test_print_context(self):
        self.file("cli/status.py","print('cli')\n")
        self.file("lib.py",'text = "print(1)"\n')
        self.exec("git","add",".")
        self.exec(sys.executable,".githooks/check.py","pre-commit")
        self.file("lib.py","print(1)\n")
        self.exec("git","add","lib.py")
        self.exec(sys.executable,".githooks/check.py","pre-commit",ok=False)

    def test_unprefixed_tag_and_earlier_change(self):
        self.exec("git", "tag", "1.0.0")
        self.file("migration/change.sql", "select 1")
        self.commit()
        self.file("intro.md", "docs")
        self.commit()
        report = self.tool("quality_gate", "--stage", "staging")
        self.assertEqual(report["risk"], "L3")
        self.assertEqual(report["changed_count"], 2)

    def test_recheck_new_version_before_tag(self):
        # Exercise the actual failing test at the new version, independent of production registration.
        (self.cfg/"trace.json").unlink()
        self.commit()
        self.exec("git", "tag", "1.0.0")
        self.file("test_sample.py", "import unittest\nfrom pathlib import Path\nclass Case(unittest.TestCase):\n def test_ver(self): self.assertEqual(Path('VERSION').read_text().strip(),'1.0.0')\n")
        self.commit()
        before = self.exec("git","rev-parse","HEAD")
        self.tool("quality_gate", "--stage", "staging", "--run")
        error = self.exec(sys.executable,KIT/"doctor_release.py","release","--tag",ok=False)
        self.assertIn("新版本验证失败",error)
        self.assertEqual(before,self.exec("git","rev-parse","HEAD"))
        self.assertEqual((self.root/"VERSION").read_text(),"1.0.0")
        self.assertFalse(self.exec("git","tag","--list","v1.0.1").strip())
        self.assertFalse(self.exec("git","status","--porcelain").strip())

    def test_perf_budget_and_explicit_review(self):
        save(self.cfg/"quality.json", {"mode":"strict","minimum_risk":"L0","commands":{}})
        self.commit()
        path = self.approve(finalize=False)
        info = json.loads(path.read_bytes())
        info["metrics"] = [{"name":"latency","unit":"ms","environment":"lab","baseline":4,
                            "actual":5,"direction":"max","limit":3}]
        save(path,info)
        report = self.tool("release_build",ok=False)
        self.assertIn("性能预算",report["reason"])
        self.assertFalse(self.dest.exists())

    def test_remote_verify_no_upload(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(self.root/"deploy")] + sys.path):
            import adapters
        settings = {"host":"lab.invalid","environment":"linux","product":"demo","stage":"production",
                    "script":"/opt/site/deploy.py","config":"/opt/site/settings.json"}
        reply = {"status":"PASS","environment":"linux","product":"demo","stage":"staging",
                 "action":"verify","manifest_sha256":"a"*64,"version":"1.0.0"}
        with patch.object(adapters, "verify_release", return_value={"product":"demo","version":"1.0.0"}), \
             patch.object(adapters, "sha", return_value="a"*64), \
             patch.object(adapters.shutil,"which",return_value="ssh"), \
             patch.object(adapters, "run_command",side_effect=AssertionError("unexpected upload")), \
             patch.object(adapters,"execute",return_value=subprocess.CompletedProcess([],0,json.dumps(reply))) as ssh:
            with self.assertRaisesRegex(ValueError,"远端环境"):
                adapters.remote("verify",settings,self.root,{},True,None)
            cmd=ssh.call_args.args[0]
            self.assertNotIn("--apply",cmd)
            self.assertIn("--expected-stage",cmd)
            self.assertIn("--manifest-sha256",cmd)

    def test_low_risk_and_required_files(self):
        self.exec("git","tag","v1.0.0")
        self.file("guide.md","notes")
        self.commit()
        self.assertEqual(self.tool("quality_gate","--stage","development")["risk"],"L0")
        self.approve()
        self.tool("release_build")
        r = self.tool("delivery","--release",self.dest,"--type","offline",ok=False)
        self.assertIn("dependencies",r["reason"])
        self.assertFalse((self.out/"delivery").exists())

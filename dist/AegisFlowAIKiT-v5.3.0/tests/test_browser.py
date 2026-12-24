"""Opt-in browser integration. No downloads or external servers."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AUDIT = Path(__file__).resolve().parents[1] / "templates/ui_audit.mjs"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/missing":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"""<!doctype html><meta name="viewport" content="width=device-width">
        <style>.dark body {background: black; color: white}</style>
        <input id="input"><button onclick="document.querySelector('output').innerText=document.querySelector('input').value">OK</button>
        <output></output>""")


@unittest.skipUnless(os.getenv("AI_KIT_BROWSER_TEST"), "Set AI_KIT_BROWSER_TEST=1 to run Playwright")
class BrowserTest(unittest.TestCase):
    def test_ui(self):
        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, ExitStack() as cleanup:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            cleanup.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}"
            root = Path(tmp)
            (root/"steps.json").write_text(json.dumps([
                {"action": "fill", "selector": "input", "value": "ok"},
                {"action": "click", "selector": "button"},
                {"action": "text", "selector": "output", "value": "ok"}]))

            def audit(route, out, *options):
                cmd = ["node", str(AUDIT), url + route, "--out", out, *options]
                if os.getenv("AI_KIT_CHROMIUM"):
                    cmd.extend(["--chromium", os.environ["AI_KIT_CHROMIUM"]])
                result = subprocess.run(cmd, cwd=tmp, timeout=100, capture_output=True)
                report = json.loads((root/out/"audit-report.json").read_bytes())
                self.assertEqual(result.returncode == 0, report["passed"])
                return report

            first = audit("/", "baseline", "--steps", "steps.json")
            self.assertTrue(first["passed"], first)
            self.assertEqual(len(list((root/"baseline").glob("*.png"))), 6)
            self.assertTrue(all(x["interactions"] == "passed" for x in first["results"]))
            second = audit("/", "second", "--steps", "steps.json", "--baseline", "baseline")
            self.assertTrue(second["passed"], second)
            self.assertFalse(audit("/", "changed", "--baseline", "baseline")["passed"])
            self.assertFalse(audit("/missing", "fail")["passed"])


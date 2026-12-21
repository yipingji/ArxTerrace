"""Exercise both entry points in clean copies, without importing the user's app."""
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest


class StartupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir()
        for path in Path(__file__).resolve().parents[1].glob("*.py"):
            shutil.copyfile(path, self.source / path.name)
        self.xdg = self.root / "xdg"
        # No inherited profile, sync configuration, proxy, CLI credentials or user site.
        self.env = dict(HOME=str(self.root), TMPDIR=str(self.root), XDG_DATA_HOME=str(self.xdg),
                        PATH="", ARXTERRACE_PORT="0", PYTHONUTF8="1")

    def wait_for_port(self, process):
        # The OS chooses a free loopback port. Read the flushed startup message
        # instead of probing the default port, which may serve a real library.
        output = b""
        deadline = time.monotonic() + 8
        while (remaining := deadline - time.monotonic()) > 0:
            if not select.select([process.stdout], [], [], remaining)[0]:
                break
            chunk = os.read(process.stdout.fileno(), 4096)
            if not chunk:
                break
            output += chunk
            match = re.search(rb"http://127\.0\.0\.1:([1-9]\d*)/", output)
            if match:
                return int(match[1])
        self.fail(f"Server did not start: {output.decode(errors='replace')}")

    @contextmanager
    def server(self, script):
        with subprocess.Popen([sys.executable, "-B", "-s", script], cwd=self.source, env=self.env,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT) as process:
            try:
                self.port = self.wait_for_port(process)
                yield
                process.send_signal(signal.SIGINT)
                self.assertEqual(process.wait(timeout=5), 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)

    def request(self, path, payload=None, expected=200):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            if payload is None:
                conn.request("GET", path)
            else:
                conn.request("POST", path, json.dumps(payload), {
                    "Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json",
                })
            response = conn.getresponse()
            body = json.load(response)
            self.assertEqual(response.status, expected, (path, body))
            return body
        finally:
            conn.close()

    def test_clean_install_creates_an_empty_xdg_library(self):
        profile = self.xdg / "arxterrace"
        self.assertFalse(profile.exists())
        with self.server("app.py"):
            settings = self.request("/settings")
            self.assertEqual(Path(settings["directory"]), profile)
            self.assertFalse(settings["syncEnabled"] or settings["configured"])
            api = self.request("/api")
            self.assertEqual(api["items"], [])
            self.assertEqual(api["syncState"], "offline")
            self.assertFalse(api["legacyStorage"] or api.get("demo"))
        self.assertTrue((profile / "events").is_dir())
        self.assertEqual(list((profile / "events").iterdir()), [])
        self.assertFalse((self.source / "data").exists())

    def test_demo_ignores_existing_profiles_blocks_network_and_discards_edits(self):
        existing = self.root / "existing"
        self.env.update(ARXTERRACE_DATA_DIR=str(existing), ARXTERRACE_PORT="invalid", ARXTERRACE_NO_SYNC="0")
        # A real profile would fail startup on these broken configurations.
        for path in (existing, self.source / "data", self.xdg / "arxterrace"):
            path.mkdir(parents=True)
            (path / "drive.json").write_text("invalid")

        def snapshot():
            return {p: p.read_bytes() if p.is_file() else None for p in self.root.rglob("*")}

        before = snapshot()
        with self.server("demo.py"):
            settings = self.request("/settings")
            demo = Path(settings["directory"])
            self.assertEqual(demo.parent, self.root)
            self.assertNotIn(demo, before)
            self.assertTrue((demo / "events").is_dir())
            self.assertFalse(settings["syncEnabled"] or settings["configured"])
            api = self.request("/api")
            self.assertTrue(api["demo"])
            self.assertFalse(api["chatEnabled"])
            self.assertEqual(api["syncState"], "offline")
            self.assertEqual(len(api["items"]), 10)
            for route in ("/import", "/deep-read", "/chat", "/sync"):
                with self.subTest(route=route):
                    # Empty payloads stay offline even if a route loses its guard.
                    self.assertIn("演示", self.request(route, {}, expected=403))
            self.request("/save", {"new": ["Disposable edit", ""], "changes": {}})
            self.assertEqual(len(self.request("/api")["items"]), 11)
        self.assertFalse(demo.exists())
        self.assertEqual(snapshot(), before)

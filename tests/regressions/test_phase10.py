"""Offline end-to-end checks against a built crimson-cli, including host I/O."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = Path(os.environ.get("CRIMSON_CLI", ROOT / "bin" / "crimson-cli")).resolve()


class Phase10(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="crimson_phase10_")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def run_page(self, html, command="dom"):
        page = self.root / "index.html"
        page.write_text(f"<!doctype html><html><body>{html}</body></html>", encoding="utf-8")
        return subprocess.run([str(CLI), command, page.as_uri()], capture_output=True, text=True,
                              check=True, timeout=10).stdout

    def test_parser_order_and_failed_download(self):
        (self.root / "x.js").write_text("trace += 'x';")
        (self.root / "later.js").write_text("document.getElementById('out').textContent = trace + 'd';")
        tree = self.run_page("""
            <p id="out">untouched</p>
            <script defer src="later.js"></script><script>var trace = 'a';</script>
            <script src="absent.js"></script><script src="x.js"></script>
            <script>trace += 'b';</script><script src="x.js"></script>""")
        self.assertIn('"axbxd"', tree)

    def test_dynamic_script_chain(self):
        (self.root / "first.js").write_text("""
            state += 'b';
            var nextScript = document.createElement('script');
            nextScript.setAttribute('src', 'second.js');
            document.getElementById('target').appendChild(nextScript);
        """)
        (self.root / "second.js").write_text("""
            document.getElementById('out').textContent = state + 'c';
        """)
        tree = self.run_page("""
            <p id="out">untouched</p><div id="target"></div>
            <script>
                var state = 'a';
                var firstScript = document.createElement('script');
                firstScript.src = 'first.js';
                document.getElementById('target').appendChild(firstScript);
            </script>""")
        self.assertIn('"abc"', tree)

    def test_xhr_host_and_response_metadata(self):
        tree = self.run_page("""
            <p id="out">untouched</p><script>
            var req = new XMLHttpRequest();
            req.open("GET", "data:text/plain,blue");
            req.onload = function() {
                document.getElementById("out").textContent =
                    req.status + "/" + req.responseText + "/" + req.getResponseHeader("Content-Type");
            };
            req.send();
            </script>""")
        self.assertIn('"200/blue/text/plain"', tree)

    def test_xhr_abort_does_not_execute_load(self):
        tree = self.run_page("""
            <p id="out">untouched</p><script>
            var req = new XMLHttpRequest();
            req.open("GET", "data:text/plain,blue");
            req.onload = function() { document.getElementById("out").textContent = "loaded" };
            req.onabort = function() { document.getElementById("out").textContent = "cancelled" };
            req.send(); req.abort();
            </script>""")
        self.assertIn('\n        "cancelled"', tree)

    def test_frames_distinguish_pending_children(self):
        result = json.loads(self.run_page("""
            <iframe srcdoc="&lt;title&gt;Nested&lt;/title&gt;&lt;iframe src='about:blank'&gt;&lt;/iframe&gt;"></iframe>
            <iframe src="https://example.invalid/frame"></iframe>""", "frames"))
        self.assertFalse(result["truncated"])
        frames = result["frames"]
        self.assertEqual(len(frames), 4)
        root = frames[0]
        child = next(f for f in frames if f["title"] == "Nested")
        self.assertEqual(child["parent"], root["id"])
        self.assertTrue(any(f["parent"] == child["id"] and f["depth"] == 2 for f in frames))
        remote = next(f for f in frames if f["url"] == "https://example.invalid/frame")
        self.assertEqual(remote["state"], "pending")
        self.assertIsNone(remote["origin"])


if __name__ == "__main__":
    unittest.main()

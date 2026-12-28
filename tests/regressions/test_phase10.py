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

    def test_async_task_and_inserted_script_events(self):
        (self.root / "async.js").write_text("trace += 'A';")
        (self.root / "ok.js").write_text("trace += 'B';")
        tree = self.run_page("""
            <p id="out"></p><div id="wrap"></div>
            <script async src="async.js"></script>
            <script>
              var trace = 'P', wrap = document.getElementById('wrap');
              var good = document.createElement('script');
              good.async = false;
              good.onload = function() { trace += 'L'; };
              good.src = 'ok.js'; wrap.appendChild(good);
              var bad = document.createElement('script');
              bad.async = false;
              bad.addEventListener('error', function() {
                document.getElementById('out').textContent = trace + 'E';
              });
              bad.src = 'missing.js'; wrap.appendChild(bad);
            </script>""")
        self.assertIn('"PABLE"', tree)

    def test_import_graph_and_dynamic_module(self):
        (self.root / "lib").mkdir()
        (self.root / "lib/n.js").write_text("export const n = 29;")
        (self.root / "lib/start.js").write_text("""
            import { n } from './n.js';
            document.getElementById('out').textContent = String(n + 1);
        """)
        tree = self.run_page("""
            <p id="out"></p><div id="wrap"></div><script>
            var added = document.createElement('script');
            added.type = 'module'; added.src = 'lib/start.js';
            added.onload = function() {
                var p = document.getElementById('out'); p.textContent = p.textContent + '-done';
            };
            document.getElementById('wrap').appendChild(added);
            </script>""")
        self.assertIn('"30-done"', tree)

    def test_parser_module_defers_and_resolves_local_import(self):
        (self.root / "calc.js").write_text("export function twice(n) { return n * 2; }")
        tree = self.run_page("""
            <p id="out"></p><script type="module">
            import { twice } from './calc.js';
            document.getElementById('out').textContent = 'calc-' + twice(Number(document.getElementById('out').textContent));
            </script><script>document.getElementById('out').textContent = '24';</script>""")
        self.assertIn('"calc-48"', tree)

    def test_nested_message_delivery_in_live_page(self):
        tree = self.run_page("""
            <p id="out"></p><iframe id="child" srcdoc="<script>
              window.onmessage = function(e) { parent.postMessage(e.data + '-reply', '*'); };
            </script>"></iframe>
            <script>
              window.onmessage = function(e) { document.getElementById('out').textContent = e.data; };
              document.getElementById('child').contentWindow.postMessage('ping', '*');
            </script>""")
        self.assertIn('"ping-reply"', tree)

    def test_cssom_drives_real_layout_observation(self):
        tree = self.run_page("""
            <style>#card { width: 40px; height: 20px }</style>
            <div id="card"></div><p id="out"></p>
            <script>
              var item = document.getElementById('card');
              new ResizeObserver(function(entries) {
                document.getElementById('out').textContent =
                  entries[0].contentRect.width + '/' + getComputedStyle(item).width;
              }).observe(item);
              document.styleSheets[0].insertRule('#card {width: 72px}', 1);
            </script>""")
        self.assertIn('"72/72px"', tree)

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

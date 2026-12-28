"""Offline integration checks against the release Blood CLI."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = Path(os.environ.get("CRIMSON_CLI", ROOT / "bin" / "crimson-cli")).resolve()


class Extensions(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="crimson_addon_")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.folder = self.root / "paper"
        self.profile = self.root / "profile"
        shutil.copytree(ROOT / "examples/paper-trail", self.folder)
        self.html = self.root / "page.html"
        self.html.write_text('<!doctype html><title>Example Domain</title><p id="x">old</p>')

    def invoke(self, *options, success=True):
        run = subprocess.run([CLI, "extension", self.folder, *options], capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, 0 if success else 1, run.stdout + run.stderr)
        return run.stdout

    def visit(self, *options, url="https://example.org/", success=True):
        return self.invoke("--grant", "--url", url, "--fixture", self.html, *options, success=success)

    def test_inspection_never_executes_script_or_creates_profile(self):
        (self.folder / "background.js").write_text("throw Error('worker started')")
        out = self.invoke("--profile", self.profile)
        for word in ["unsigned local folder", "Requested activeTab", "Requested storage",
                     "Requested https://example.org/*", "Awaiting approval"]:
            self.assertIn(word, out)
        self.assertFalse(self.profile.exists())
        self.assertIn("requires --grant", self.invoke("--action", success=False))
        self.assertIn("Background", self.visit(success=False))

    def test_isolated_worker_action_and_profile_survive_restart(self):
        self.assertIn("Title Starred | Visit 1 | Example Domain", self.visit("--profile", self.profile, "--action"))
        self.assertIn("Title Visit 2 | Example Domain", self.visit("--profile", self.profile))
        files = list((self.profile / "extensions").glob("*.json"))
        self.assertEqual(len(files), 1)
        self.assertEqual(json.loads(files[0].read_text()), {"visits": 2})
        self.assertIn("Title Visit 1 | Example Domain", self.visit())
        self.assertIn("Title Visit 1 | Example Domain", self.visit())

    def test_different_folder_does_not_inherit_storage(self):
        self.visit("--profile", self.profile)
        other = self.root / "other"
        shutil.copytree(self.folder, other)
        self.folder = other
        self.assertIn("Title Visit 1 | Example Domain", self.visit("--profile", self.profile))

    def test_origin_checks_on_unmatched_private_and_internal_documents(self):
        for url in ["https://example.org.other.test/", "http://example.org/", "https://127.0.0.1/",
                    "about:crimson", "file:///tmp/example.org"]:
            with self.subTest(url=url):
                self.assertIn("Title Example Domain\n", self.visit(url=url))

    def test_content_can_edit_text_but_cannot_see_web_globals(self):
        self.html.write_text('<!doctype html><p id="x">old</p><script>var secret="web";document.title=typeof browser;</script>')
        (self.folder / "content.js").write_text('document.getElementById("x").textContent = typeof secret + "/" + typeof browser;')
        result = self.visit()
        self.assertIn("Title undefined\n", result)
        self.assertIn("undefined/object", result)

    def test_unsupported_page_script_injection_is_rejected(self):
        for field in ['.innerHTML = "<i>new</i>"', '.setAttribute("onclick", "alert(1)")']:
            (self.folder / "content.js").write_text('document.getElementById("x")' + field)
            self.assertIn("Unsupported content edit", self.visit(success=False))

    def test_missing_unreadable_and_oversized_resources(self):
        script = self.folder / "content.js"
        script.unlink()
        self.invoke(success=False)
        script.write_bytes(b"\xff")
        self.invoke(success=False)
        script.write_bytes(b" " * (1024 * 1024 + 1))
        self.invoke(success=False)

    def test_symlinks_cannot_redirect_manifest_or_script(self):
        for name in ["manifest.json", "content.js"]:
            source = self.folder / name
            target = self.root / name
            source.rename(target)
            source.symlink_to(target)
            self.invoke(success=False)
            source.unlink()
            target.rename(source)

    def test_corrupt_storage_is_preserved(self):
        self.visit("--profile", self.profile)
        storage, = (self.profile / "extensions").glob("*.json")
        storage.write_text("broken")
        self.assertIn("Cannot read", self.visit("--profile", self.profile, success=False))
        self.assertEqual(storage.read_text(), "broken")

    def test_profile_symlink_is_refused(self):
        self.profile.mkdir()
        (self.profile / "extensions").symlink_to(self.root, target_is_directory=True)
        self.visit("--profile", self.profile, success=False)
        self.assertEqual(list(self.root.glob("*.json")), [])

    def test_payload_frames_binary_icons_and_each_unique_resource(self):
        manifest = self.folder / "manifest.json"
        parsed = json.loads(manifest.read_text())
        parsed["icons"] = {"16": "icon.png", "32": "icon.png"}
        manifest.write_text(json.dumps(parsed))
        (self.folder / "icon.png").write_bytes(b"\x89PNG\0\xff")
        def field(data):
            return str(len(data)).encode("ascii") + b":" + data
        expected = b"Crimson extension v1\n" + field(manifest.read_bytes())
        for name in ("background.js", "content.js", "paper.css", "icon.png"):
            expected += field(name.encode()) + field((self.folder / name).read_bytes())
        self.assertEqual(subprocess.check_output([CLI, "extension-payload", self.folder], timeout=10), expected)

    def test_signature_needs_explicit_external_key_and_valid_bytes(self):
        key = self.root / "pub"
        key.write_bytes(b"x" * 32)
        (self.folder / "manifest.sig").write_bytes(b"y" * 64)
        self.assertIn("requires --extension-key", self.invoke(success=False))
        self.assertIn("verification failed", self.invoke("--extension-key", key, success=False))
        key.rename(self.folder / "pub")
        self.assertIn("outside", self.invoke("--extension-key", self.folder / "pub", success=False))


if __name__ == "__main__":
    unittest.main()

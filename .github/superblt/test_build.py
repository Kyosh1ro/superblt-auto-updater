"""Exercise the release CLI in an isolated Git repository, without GitHub."""

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


BUILDER = Path(__file__).with_name("build.py").resolve()
REPO = "modder/example-mod"
BASE = f"https://github.com/{REPO}/releases"


class BuildTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "release-output"
        self.config = self.root / ".github/superblt/package.json"
        self.config.parent.mkdir(parents=True)
        self.package = {"folder": "Example Mod", "include": ["lua"]}
        self.update = {
            "identifier": "example_mod",
            "host": {"meta": BASE + "/latest/download/meta.json"},
        }
        self.manifest = {"version": "1.2.3", "updates": [self.update]}
        self.save_inputs()
        (self.root / "lua/sub").mkdir(parents=True)
        (self.root / "lua/sub/test.lua").write_bytes(b"-- test\r\n")
        (self.root / "lua.bin").write_bytes(bytes(range(256)))
        (self.root / "meta.json").write_bytes(b"stale")
        self.git("init", "-q")
        self.git("add", "-f", "--", "mod.txt", "lua", "lua.bin", "meta.json", ".github")
        (self.root / "lua/local.lua").write_bytes(b"-- not tracked")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def save_inputs(self):
        self.config.write_text(json.dumps(self.package), encoding="utf-8")
        (self.root / "mod.txt").write_text(json.dumps(self.manifest), encoding="utf-8")

    def build(self, tag="v1.2.3"):
        return subprocess.run(
            [sys.executable, "-B", str(BUILDER), REPO, tag],
            cwd=self.root, capture_output=True, text=True,
        )

    def test_release_matches_extracted_mod(self):
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        from superblt_hash import hash_directory

        with zipfile.ZipFile(self.out / "latest.zip") as archive:
            self.assertIsNone(archive.testzip())
            files = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
            self.assertCountEqual(files, ["Example Mod/mod.txt", "Example Mod/lua/sub/test.lua"])
            for name in files:
                self.assertEqual(archive.read(name), (self.root / name.split("/", 1)[1]).read_bytes())
            archive.extractall(self.root / "mods")
        self.assertEqual(json.loads((self.out / "meta.json").read_text(encoding="utf-8")), [{
            "ident": "example_mod",
            "hash": hash_directory(self.root / "mods/Example Mod"),
            "patchnotes_url": BASE + "/tag/v1.2.3",
            "download_url": BASE + "/download/v1.2.3/latest.zip",
        }])


    def reject(self, message, tag="v1.2.3"):
        self.save_inputs()
        result = self.build(tag)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)
        self.assertFalse(self.out.exists())

    def test_rejects_another_mod_host(self):
        self.update["host"]["meta"] = "https://github.com/OWNER/REPO/releases/latest/download/meta.json"
        self.reject("host.meta")

    def test_asset_path_is_case_sensitive(self):
        self.update["host"]["meta"] = BASE + "/latest/download/META.JSON"
        self.reject("host.meta")

    def test_repository_case_is_insensitive(self):
        self.update["host"]["meta"] = BASE.replace(REPO, REPO.upper()) + "/latest/download/meta.json"
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_tag_mismatch(self):
        self.reject("does not match", "v1.2.4")

    def test_rejects_unsupported_update_settings(self):
        for key, value in [("identifier", ""), ("hash_file", "mod.txt"), ("provider", "mws")]:
            with self.subTest(key=key):
                self.manifest["updates"] = [{**self.update, key: value}]
                self.reject(key)
        self.manifest["updates"] = [self.update, self.update]
        self.reject("one update")

    def test_rejects_missing_hook(self):
        self.manifest["hooks"] = [{"hook_id": "lib/test", "script_path": "lua/local.lua"}]
        self.reject("lua/local.lua")

    def test_rejects_reserved_or_unsafe_names(self):
        for folder in ("CON", "base", "mods/test", "test."):
            with self.subTest(folder=folder):
                self.package["folder"] = folder
                self.reject("folder")

    def test_rejects_tooling_and_missing_files(self):
        for name in (".github", "meta.json", "release-output", "../outside"):
            with self.subTest(name=name):
                self.package["include"] = [name]
                self.reject("include")
        self.package["include"] = ["missing"]
        self.reject("Missing tracked")

    def test_rebuild_starts_from_a_new_stage(self):
        first = self.build()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.package["include"] = ["lua.bin"]
        self.save_inputs()
        second = self.build()
        self.assertEqual(second.returncode, 0, second.stderr)
        with zipfile.ZipFile(self.out / "latest.zip") as archive:
            self.assertNotIn("Example Mod/lua/sub/test.lua", archive.namelist())
            self.assertEqual(archive.read("Example Mod/lua.bin"), bytes(range(256)))


if __name__ == "__main__":
    unittest.main()

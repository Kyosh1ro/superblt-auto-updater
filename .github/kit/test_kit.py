"""Exercise the author kit and an independent mod made from its contents."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / '.github/kit/build_kit.py'


class KitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)

    def package(self, tag):
        return subprocess.run(
            [sys.executable, '-B', str(SCRIPT), tag, '--output', str(self.out)],
            cwd=ROOT, capture_output=True, text=True,
        )

    def test_strict_tags(self):
        for tag in ('1.0.0', 'v01.0.0', 'v1.0.0-beta', 'v1.0.0/extra'):
            with self.subTest(tag=tag):
                result = self.package(tag)
                self.assertIn('Expected vMAJOR.MINOR.PATCH', result.stderr)
                self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_kit_version_is_independent_of_example_and_mod_build_still_works(self):
        result = self.package('v2.3.4')
        self.assertEqual(result.returncode, 0, result.stderr)
        kit = self.out / 'SuperBLT-Auto-Updater-v2.3.4.zip'
        self.assertEqual(list(self.out.iterdir()), [kit])
        prefix = 'SuperBLT-Auto-Updater/'
        with zipfile.ZipFile(kit) as archive:
            self.assertIsNone(archive.testzip())
            self.assertTrue(all(name.startswith(prefix) for name in archive.namelist()))
            self.assertEqual(archive.read(prefix + 'LICENSE').splitlines()[0], b'MIT License')
            self.assertIn(prefix + '.github/workflows/superblt-release.yml', archive.namelist())
            self.assertIn(prefix + '.github/workflows/check.yml', archive.namelist())
            self.assertIn(prefix + 'README.md', archive.namelist())
            self.assertFalse(any('/kit/' in name or '/release-output/' in name for name in archive.namelist()))
            archive.extractall(self.out)

        mod = self.out / prefix
        manifest = json.loads((mod / 'mod.txt').read_bytes())
        self.assertIn('/OWNER/REPO/', manifest['updates'][0]['host']['meta'])
        manifest['version'] = '4.5.6'
        base = 'https://github.com/another/superblt-auto-updater/releases'
        manifest['updates'][0] = {'identifier': 'independent', 'host': {'meta': base + '/latest/download/meta.json'}}
        (mod / 'mod.txt').write_text(json.dumps(manifest), encoding='utf-8')
        subprocess.run(['git', 'init', '-q'], cwd=mod, check=True)
        subprocess.run(['git', 'add', '-f', 'mod.txt'], cwd=mod, check=True)
        result = subprocess.run(
            [sys.executable, '-B', '.github/superblt/build.py', 'another/superblt-auto-updater', 'v4.5.6'],
            cwd=mod, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = mod / 'release-output'
        self.assertEqual({f.name for f in output.iterdir()}, {'latest.zip', 'meta.json'})
        meta, = json.loads((output / 'meta.json').read_bytes())
        self.assertEqual(meta['ident'], 'independent')
        self.assertEqual(meta['download_url'], base + '/download/v4.5.6/latest.zip')
        with zipfile.ZipFile(output / 'latest.zip') as archive:
            self.assertEqual(json.loads(archive.read('Example Mod/mod.txt')), manifest)

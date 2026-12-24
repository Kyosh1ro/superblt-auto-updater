"""Package the checked-out commit for mod authors, not the example mod."""

import argparse
from io import BytesIO
from pathlib import Path
import stat
import subprocess
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.github/superblt'))
from validate_release_version import TAG_RE


PREFIX = 'SuperBLT-Auto-Updater/'
FILES = (
    '.gitignore', 'LICENSE', 'README.md', 'mod.txt',
    '.github/workflows/check.yml',
    '.github/workflows/superblt-release.yml',
    '.github/superblt/build.py',
    '.github/superblt/package.json',
    '.github/superblt/superblt_hash.py',
    '.github/superblt/validate_release_version.py',
    '.github/superblt/test_build.py',
    '.github/superblt/test_release_version_validation.py',
    '.github/superblt/test_superblt_hash.py',
)


def build_kit(tag, output):
    if not TAG_RE.fullmatch(tag):
        raise ValueError('Expected vMAJOR.MINOR.PATCH with no leading zeros or suffix')
    # Use commit bytes, not local line endings, generated files or untracked changes.
    data = subprocess.check_output([
        'git', '-c', 'core.autocrlf=false', 'archive', '--format=zip',
        f'--prefix={PREFIX}', 'HEAD', '--', *FILES,
    ], cwd=ROOT)
    with zipfile.ZipFile(BytesIO(data)) as archive:
        names = []
        for entry in archive.infolist():
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f'Unexpected symlink: {entry.filename}')
            if not entry.is_dir():
                names.append(entry.filename)
        if sorted(names) != sorted(PREFIX + name for name in FILES) or archive.testzip():
            raise ValueError('Unexpected or damaged kit contents')

    output.mkdir(parents=True, exist_ok=True)
    target = output / f'SuperBLT-Auto-Updater-{tag}.zip'
    if output.is_symlink() or output.is_junction() or target.is_symlink():
        raise ValueError('Refusing to write through a link')
    target.write_bytes(data)
    print(f'Packaged {len(FILES)} files in {target}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag')
    parser.add_argument('--output', type=Path, default=ROOT / 'release-output')
    args = parser.parse_args()
    try:
        build_kit(args.tag, args.output)
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.error(str(error))

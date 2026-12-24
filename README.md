# SuperBLT Auto-Updater

[![Latest release](https://img.shields.io/github/v/release/Kyosh1ro/superblt-auto-updater?label=release)](https://github.com/Kyosh1ro/superblt-auto-updater/releases/latest)
[![Tests](https://github.com/Kyosh1ro/superblt-auto-updater/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/Kyosh1ro/superblt-auto-updater/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Publish a GitHub Release for your PAYDAY 2 mod. GitHub Actions builds **`latest.zip`** for players and **`meta.json`** for [SuperBLT](https://superblt.znix.xyz/). SuperBLT checks the installed files and offers the update in game.

[**Use this template**](https://github.com/Kyosh1ro/superblt-auto-updater/generate) · [**Download the kit**](https://github.com/Kyosh1ro/superblt-auto-updater/releases/latest) · [Add to an existing mod](#existing-mod) · [Test locally](#test-locally)

This is a release tool for mod authors, **not a mod to install**. No extra Lua updater, separate web server, personal access token or bundled executable. After setup, your repository runs independently of this one.

## Set up your repository

Use a **public** GitHub repository with Actions enabled, one mod at the repository root and a UTF-8 JSON `mod.txt`. This kit targets the standard SuperBLT `mods/` layout and whole-folder updates, not `mod_overrides`, XML-only manifests or multiple update providers.

### New mod

Choose **Use this template → Create a new repository**. Edit the included `mod.txt` and add your mod files. The starter manifest has no gameplay hooks. Replace this README with your own player instructions and choose a license for your mod; if you replace the root license, move the [MIT notice](LICENSE) to `.github/superblt/LICENSE` first. The `.github/kit/` directory is only for publishing this template and can be removed from your copy.

### Existing mod

Download **`SuperBLT-Auto-Updater-vX.Y.Z.zip`** from the [latest release](https://github.com/Kyosh1ro/superblt-auto-updater/releases/latest). Extract it **outside** your mod. Open the `SuperBLT-Auto-Updater` folder and copy only these paths into your repository, preserving the directory structure:

- [`.github/workflows/superblt-release.yml`](.github/workflows/superblt-release.yml)
- [`.github/superblt/`](.github/superblt/) including its tests and `package.json`
- [The MIT notice](LICENSE) as `.github/superblt/LICENSE` if you have a separate mod license.

Keep your own `mod.txt`, README and license. Use the included `mod.txt` as an example, not a replacement. Add `/release-output/` to `.gitignore` for local builds. The [push and PR checks](.github/workflows/check.yml) are optional. Disable any other workflow that publishes assets with the same names.

### 1. Configure `mod.txt`

Merge the following fields into your manifest. Replace `example_mod` with a unique, stable string and `OWNER/REPO` with **your** GitHub account and repository name. Keep the same identifier across releases.

```json
{
  "version": "1.0.0",
  "updates": [
    {
      "identifier": "example_mod",
      "host": {
        "meta": "https://github.com/OWNER/REPO/releases/latest/download/meta.json"
      }
    }
  ]
}
```

Use a single `meta_file` update (the default). Omit `hash_file`, custom install paths and `disallow_update`. Do not create or commit `meta.json`.

### 2. Choose what players receive

Edit [`.github/superblt/package.json`](.github/superblt/package.json). For example, for a mod with scripts, translations and a thumbnail:

```json
{
  "folder": "Example Mod",
  "include": ["lua", "loc", "mod.png"]
}
```

`folder` is the single directory inside the ZIP. Keep it stable. `mod.txt` is always included. `include` lists **exact top-level names**, not globs. Directories include all their tracked files recursively. Remove entries you don't have; add everything your mod loads, including menus, assets and any required notices. The starter's empty list packages only `mod.txt`.

Use simple Windows-compatible ASCII names (letters, digits, spaces, `_`, `-`, `.`, parentheses). No dotfiles, symlinks or submodules. Missing entries, missing hook scripts and missing manifest images fail the build. Only include folders intended for public distribution.

## Publish an update

The workflow checks the full GitHub repository name. Only `Kyosh1ro/superblt-auto-updater` publishes the development kit. In **your** repository it builds a player ZIP and SuperBLT metadata, even if your repository has the same name under another owner. No mode setting is required.

1. Set `version` to a string like `1.2.3`. Commit and push your mod, configuration and workflow together.
2. In **Releases → Draft a new release**, target that commit and create the matching tag `v1.2.3`. Use three numbers without leading zeros or suffixes. Add your notes, mark it as the latest stable release and **publish**. Pushing a tag alone does not run the release workflow.
3. Wait for **Actions → SuperBLT release** to succeed. Verify that both `latest.zip` and `meta.json` appear under **Assets** before sharing the release.

Give players `https://github.com/OWNER/REPO/releases/latest/download/latest.zip`, **not** GitHub's source archive. Extract it into `PAYDAY 2/mods/` so the result is `mods/Example Mod/mod.txt`. Players without the new `updates` entry need this first installation manually.

SuperBLT reads the latest metadata, finds the matching `ident` and compares directory hashes, not version numbers. The metadata points to the ZIP and notes for that **specific tag**. Keep saves, caches and logs outside the mod folder: extra or changed files can cause repeated update prompts. A hash checks content consistency, not publisher identity. Protect your release tags and only publish trusted code.

## Test locally

From the repository root on Windows with Git and Python 3.13, stage any new mod files with Git first. Substitute your repository and tag in the second command:

```sh
python -B -m unittest discover -s .github/superblt -v
python -B .github/superblt/build.py OWNER/REPO v1.0.0
```

This reads the working copies of Git-tracked files and writes `release-output/latest.zip` and `release-output/meta.json` without uploading anything. Inspect the ZIP, extract it to an empty directory and compare `python -B .github/superblt/superblt_hash.py "Example Mod"` from the repository root (adjust the folder path) with the metadata hash. Test the actual update from an older installed build in PAYDAY 2.

## Troubleshooting

- **No assets:** check the Actions log, the tag's contents and the workflow's `contents: write` permission. The workflow uses GitHub's automatic token. It needs editable release assets; immutable releases are not supported.
- **Interrupted upload:** use **Actions → SuperBLT release → Run workflow** and enter an existing trusted release tag. This rebuilds from that tag and replaces the two assets with `--clobber`; GitHub deletes each old asset before its replacement uploads. If the tagged files are wrong, publish a corrected version instead.
- **No update offered:** open the `host.meta` URL while signed out. Check that the release is latest, both assets are public, updates are enabled and `ident` matches `identifier` exactly.

## Credits and license

Adapted from [KyoHUD](https://github.com/Kyosh1ro/Kyohud)'s release workflow. The Python hash implementation is tested against fixed outputs from the previous tool. Historical references: Hugo Zink's [PD2AutoUpdateExample](https://github.com/morerokk/PD2AutoUpdateExample) and fragtrane's [Python SuperBLT Hash Calculator](https://github.com/fragtrane/Python-SuperBLT-Hash-Calculator). No third-party binaries are distributed.

[MIT](LICENSE) © 2026 Kyosh1ro. This license covers the kit, not KyoHUD or your mod.

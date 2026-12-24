"""Package one SuperBLT mod from a Git checkout. Never uploads anything."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from superblt_hash import hash_directory
from validate_release_version import validate_pair


def check_name(name, field):
    # Windows path components only. No drives, alternate streams, dotfiles or traversal.
    if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_()!-][A-Za-z0-9_ .()!+-]*", name)
            or name.endswith((".", " "))
            or re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", name.split(".")[0].rstrip(), re.I)):
        raise ValueError(f"Invalid {field} name: {name!r}")


def check_package(package):
    folder = package["folder"]
    check_name(folder, "folder")
    if folder.lower() in {"base", "saves", "logs", "downloads"}:
        raise ValueError(f"Reserved mod folder: {folder}")
    if not isinstance(package["include"], list):
        raise ValueError("include must be a list of top-level names")
    for name in package["include"]:
        check_name(name, "include")
        if name.lower() in {"meta.json", "release-output"}:
            raise ValueError(f"Reserved include: {name}")
    return folder


def stage_files(root, package, stage):
    wanted = {"mod.txt", *package["include"]}
    files = subprocess.check_output(["git", "ls-files", "--stage", "-z"])
    found = set()
    selected = set()
    for record in files.decode("utf-8").split("\0"):
        if not record:
            continue
        attributes, name = record.split("\t", 1)
        top = name.split("/", 1)[0]
        if top not in wanted:
            continue
        for part in name.split("/"):
            check_name(part, "archive member")
        source = root / name
        if attributes.split()[0] not in {"100644", "100755"} or source.resolve() != source:
            raise ValueError(f"Not a regular Git file: {name}")
        target = stage / name
        if target.exists():
            raise ValueError(f"Duplicate archive member: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        selected.add(name)
        found.add(top)
    if wanted - found:
        raise ValueError(f"Missing tracked files or folders: {sorted(wanted - found)}")
    return selected


def check_manifest(mod, tag, releases, selected):
    ok, message = validate_pair(tag, mod["version"])
    if not ok:
        raise ValueError(message)
    updates = mod.get("updates")
    if not isinstance(updates, list) or len(updates) != 1 or not isinstance(updates[0], dict):
        raise ValueError("mod.txt must have exactly one update entry")
    update = updates[0]
    ident = update.get("identifier")
    if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", ident):
        raise ValueError("Expected an update identifier using letters, digits, _ . or -")
    host = update.get("host")
    expected = f"{releases}/latest/download/meta.json"
    meta = host.get("meta") if isinstance(host, dict) else None
    if (not isinstance(meta, str) or not meta.endswith("/releases/latest/download/meta.json")
            or meta.lower() != expected.lower()):
        raise ValueError(f"Set updates[0].host.meta to {expected}")
    if host.get("provider", update.get("provider", "meta_file")) != "meta_file":
        raise ValueError("Only the meta_file provider is supported")
    for key in ("hash_file", "install_dir", "install_folder", "disallow_update"):
        if key in update and update[key] is not False:
            raise ValueError(f"Remove {key} for standard whole-folder updates")
    for hook in mod.get("hooks", []):
        if hook["script_path"] not in selected:
            raise ValueError(f"Hook not in package: {hook['script_path']}")
    if "image" in mod and mod["image"] not in selected:
        raise ValueError(f"Image not in package: {mod['image']}")
    return ident


def build(repository, tag):
    # The checkout itself may be reached through a Windows short path or junction.
    # Resolve that prefix once, but still reject redirects inside the repository.
    root = Path.cwd().resolve(strict=True)
    package = json.loads((root / ".github/superblt/package.json").read_text(encoding="utf-8"))
    folder = check_package(package)
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Expected a GitHub repository: OWNER/REPO")
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp) / folder
        selected = stage_files(root, package, stage)
        mod = json.loads((stage / "mod.txt").read_text(encoding="utf-8"))
        releases = f"https://github.com/{repository}/releases"
        metadata = [{
            "ident": check_manifest(mod, tag, releases, selected),
            "hash": hash_directory(stage),
            "patchnotes_url": f"{releases}/tag/{tag}",
            "download_url": f"{releases}/download/{tag}/latest.zip",
        }]
        output = root / "release-output"
        if output.resolve() != output:
            raise ValueError("release-output must not be a link")
        output.mkdir(exist_ok=True)
        for name in ("latest.zip", "meta.json"):
            if (output / name).is_symlink():
                raise ValueError(f"Refusing to overwrite link: {name}")
        with zipfile.ZipFile(output / "latest.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(stage, folder)
            for path in sorted(stage.rglob("*")):
                archive.write(path, path.relative_to(temp).as_posix())
        (output / "meta.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        print(f"Built {folder} {tag} in {output} (SuperBLT hash: {metadata[0]['hash']})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", help="GitHub OWNER/REPO")
    parser.add_argument("tag", help="Release tag, e.g. v1.0.0")
    args = parser.parse_args()
    try:
        build(args.repository, args.tag)
    except (OSError, AttributeError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))

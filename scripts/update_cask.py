"""Update the versioned stable Cask without changing its installation artifacts."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


CASK = Path(__file__).resolve().parents[1] / "Casks" / "r-shell.rb"
REPO = "GOODBOY008/r-shell"
ARCHES = {"arm": "aarch64", "intel": "x64"}
STABLE = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"


def fetch(url):
    if url.startswith("https://api.github.com/"):
        return subprocess.check_output(["gh", "api", url])
    return subprocess.check_output([
        "curl", "--disable", "--fail", "--silent", "--show-error", "--location",
        "--retry", "3", "--max-time", "180", "--proto", "=https", url,
    ])


def release_hashes(version, download=fetch):
    """Check the actual DMGs against the tag's checksums before editing the Cask."""
    tag = f"v{version}"
    release = json.loads(download(f"https://api.github.com/repos/{REPO}/releases/tags/{tag}"))
    if release["tag_name"] != tag or release["draft"] or release["prerelease"]:
        raise ValueError(f"{tag} is not a published stable release")

    base = f"https://github.com/{REPO}/releases/download/{tag}/"
    names = {a["name"] for a in release["assets"]}
    dmgs = {arch: f"r-shell_{version}_{suffix}.dmg" for arch, suffix in ARCHES.items()}
    missing = {"latest.json", "checksums.txt", *dmgs.values()} - names
    if missing:
        raise ValueError(f"Missing release assets: {sorted(missing)}")

    manifest = json.loads(download(base + "latest.json"))
    if manifest["version"] != version:
        raise ValueError("Updater version does not match the release")
    for platform, suffix in (("darwin-aarch64", "aarch64"), ("darwin-x86_64", "x64")):
        entry = manifest["platforms"][platform]
        package = f"r-shell_{version}_{suffix}.app.tar.gz"
        signature = package + ".sig"
        if package not in names or signature not in names or entry["url"] != base + package:
            raise ValueError(f"Missing or incorrect updater archive for {platform}")
        if not entry["signature"] or entry["signature"] != download(base + signature).decode().strip():
            raise ValueError(f"Missing or inconsistent updater signature for {platform}")

    sums = download(base + "checksums.txt").decode().splitlines()
    hashes = {}
    for arch, name in dmgs.items():
        digest = hashlib.sha256(download(base + name)).hexdigest()
        if f"{digest}  {name}" not in sums:
            raise ValueError(f"Checksum mismatch for {name}")
        hashes[arch] = digest
    return hashes


def replace_one(pattern, replacement, text):
    result, count = re.subn(pattern, replacement, text, flags=re.MULTILINE)
    if count != 1:
        raise ValueError(f"Expected one Cask match for {pattern}")
    return result


def render(current, requested, self_updating, download=fetch):
    version = requested.removeprefix("v")
    if not re.fullmatch(STABLE, version):
        raise ValueError("Expected a stable X.Y.Z tag")
    previous, = re.findall(r'^  version "(' + STABLE + r')"$', current, re.MULTILINE)
    if tuple(map(int, version.split("."))) < tuple(map(int, previous.split("."))):
        raise ValueError(f"Refusing to downgrade {previous} to {version}")

    hashes = release_hashes(version, download)
    result = replace_one(r'^  version "[^"]+"$', f'  version "{version}"', current)
    for arch, suffix in ARCHES.items():
        url = f'https://github.com/{REPO}/releases/download/v#{{version}}/r-shell_#{{version}}_{suffix}.dmg'
        pattern = rf'^  on_{arch} do\n    sha256 "[0-9a-f]{{64}}"\n    url "{re.escape(url)}"$'
        result = replace_one(pattern, f'  on_{arch} do\n    sha256 "{hashes[arch]}"\n    url "{url}"', result)

    # An old dispatch may arrive after the workflow changes. Only a new build
    # that explicitly opts in can enable auto_updates for the first time.
    if version == previous:
        if result != current:
            raise ValueError("Published checksums changed for the same version")
        return current
    if self_updating and "  auto_updates true\n" not in result:
        result = replace_one(r'^  app "r-shell\.app"$', '  auto_updates true\n\n  app "r-shell.app"', result)
    return result


def main():
    current = CASK.read_text()
    updated = render(current, os.environ["VERSION"], os.environ.get("AUTO_UPDATES") == "true")
    if updated != current:
        CASK.write_text(updated)
        print("Updated stable Cask")
    else:
        print("Stable Cask already matches the release")


if __name__ == "__main__":
    main()

# Homebrew Tap for r-shell

This is a [Homebrew](https://brew.sh/) tap for [r-shell](https://github.com/GOODBOY008/r-shell) and related applications.

## Installation

```bash
# Add this tap
brew tap GOODBOY008/tap

# Install r-shell
brew install --cask r-shell
```

## Updating

The tap follows stable releases. If your copy still says Homebrew manages
updates, upgrade once through Homebrew when a self-updating build is available.
You can then choose **Check for Updates** in R-Shell, or continue using Brew.
Finish one upgrade before starting another.

```bash
# Update Homebrew
brew update

# Upgrade r-shell
brew upgrade --cask r-shell
```

The in-app Current channel is independent of this tap. Returning to Stable
waits for a newer stable release. Pinning the cask only controls Homebrew.
To stay on a fixed version, disable automatic checks in R-Shell and skip
manual updates too.

## Uninstallation

```bash
# Uninstall r-shell
brew uninstall --cask r-shell

# Remove all app data
brew uninstall --zap --cask r-shell
```

## Available Casks

- **r-shell** - Modern SSH terminal client built with Tauri and React

## Maintenance

R-Shell dispatches `update-cask` after publishing the stable updater manifest
and DMG checksums. The workflow edits the version and both checksums in
`Casks/r-shell.rb`, leaving the installation and removal instructions intact.
It checks the two updater URLs and signature files against the manifest and
compares each downloaded DMG with the published checksums.

The first new release that sends `auto_updates: true` enables the declaration
in the cask. Merge this workflow before releasing that build. A manual run
for that first version must also select the in-app updates checkbox. Later
updates retain the declaration. Replaying the same version cannot change
its checksums or enable updates on an old build.

Run `python3 -B -m unittest discover -s scripts -v` to check the workflow
logic with local release fixtures. A live check uses an authenticated GitHub
CLI and curl. Run `VERSION=vX.Y.Z python3 scripts/update_cask.py` in a clean
checkout to verify the published version and inspect any proposed changes.

## Issues

If you encounter any issues with the casks, please report them at:
https://github.com/GOODBOY008/r-shell/issues

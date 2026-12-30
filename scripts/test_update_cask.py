import hashlib
import json
import re
import unittest

import update_cask as cask


class Release:
    def __init__(self, version):
        self.version = version
        self.tag = f"v{version}"
        self.base = f"https://github.com/{cask.REPO}/releases/download/{self.tag}/"
        self.api = f"https://api.github.com/repos/{cask.REPO}/releases/tags/{self.tag}"
        self.files = {}
        self.sums = {}
        for suffix in ("aarch64", "x64"):
            name = f"r-shell_{version}_{suffix}.dmg"
            self.files[name] = name.encode()
            self.sums[suffix] = hashlib.sha256(self.files[name]).hexdigest()
        self.files["checksums.txt"] = "".join(
            f"{digest}  r-shell_{version}_{suffix}.dmg\n" for suffix, digest in self.sums.items()
        ).encode()
        self.manifest = {"version": version, "platforms": {}}
        for platform, suffix in (("darwin-aarch64", "aarch64"), ("darwin-x86_64", "x64")):
            package = f"r-shell_{version}_{suffix}.app.tar.gz"
            sig = f"signature-{suffix}"
            self.files[package] = b"fixture"
            self.files[package + ".sig"] = sig.encode()
            self.manifest["platforms"][platform] = {"signature": sig, "url": self.base + package}
        self.info = {"tag_name": self.tag, "draft": False, "prerelease": False}

    def download(self, url):
        if url == self.api:
            return json.dumps(dict(self.info, assets=[{"name": n} for n in self.files] +
                                   [{"name": "latest.json"}])).encode()
        if url == self.base + "latest.json":
            return json.dumps(self.manifest).encode()
        if not url.startswith(self.base):
            raise AssertionError(url)
        return self.files[url[len(self.base):]]

    def render(self, template, opted_in=True):
        return cask.render(template, self.tag, opted_in, self.download)


class UpdateCaskTests(unittest.TestCase):
    def setUp(self):
        # Always exercise the transition, even after the live Cask has moved on.
        template = cask.CASK.read_text().replace("  auto_updates true\n\n", "")
        self.template = re.sub(r'  version "[^"]+"', '  version "3.7.1"', template)
        self.old = Release("3.7.2").render(self.template, False)

    def test_enables_on_first_supported_build_and_preserves_artifacts(self):
        self.assertNotIn("auto_updates", self.old)
        r = Release("3.8.0")
        new = r.render(self.old)
        self.assertEqual(new.count("auto_updates true"), 1)
        self.assertIn('version "3.8.0"', new)
        self.assertIn(f'on_arm do\n    sha256 "{r.sums["aarch64"]}"', new)
        self.assertIn(f'on_intel do\n    sha256 "{r.sums["x64"]}"', new)
        self.assertEqual(new.split('  app "')[1], self.old.split('  app "')[1])
        self.assertEqual(r.render(new), new)
        newer = Release("3.10.0").render(new, False)
        self.assertEqual(newer.count("auto_updates true"), 1)
        with self.assertRaises(ValueError):
            r.render(newer)

    def test_legacy_dispatch_and_same_tag_do_not_relabel_old_build(self):
        self.assertEqual(Release("3.7.2").render(self.old), self.old)
        self.assertNotIn("auto_updates", Release("3.7.3").render(self.old, False))
        altered = re.sub(r'sha256 "[a-f0-9]{64}"', 'sha256 "' + "0" * 64 + '"', self.old)
        with self.assertRaisesRegex(ValueError, "checksums changed"):
            Release("3.7.2").render(altered)

    def test_rejects_invalid_versions_before_fetching(self):
        for value in ("", "v3.8.0-current.1", "3.8.0-beta.1", "3.8", "v3.7.1", "03.8.0", "3.8.0\n"):
            with self.subTest(version=value), self.assertRaises(ValueError):
                cask.render(self.old, value, True, lambda url: self.fail(url))

    def test_rejects_incomplete_or_inconsistent_release(self):
        for mutate in (
            lambda r: r.info.update(draft=True),
            lambda r: r.info.update(prerelease=True),
            lambda r: r.info.update(tag_name="v4.0.0"),
            lambda r: r.manifest.update(version="4.0.0"),
            lambda r: r.manifest["platforms"]["darwin-aarch64"].update(signature=""),
            lambda r: r.files.pop("r-shell_3.8.0_x64.dmg"),
            lambda r: r.files.pop("r-shell_3.8.0_x64.app.tar.gz"),
            lambda r: r.files.update({"r-shell_3.8.0_aarch64.app.tar.gz.sig": b"wrong signature"}),
            lambda r: r.manifest["platforms"]["darwin-x86_64"].update(url=r.base + "other.tar.gz"),
            lambda r: r.files.update({"r-shell_3.8.0_aarch64.dmg": b"wrong content"}),
        ):
            r = Release("3.8.0")
            mutate(r)
            with self.subTest(mutation=mutate), self.assertRaises(ValueError):
                r.render(self.old)


if __name__ == "__main__":
    unittest.main()

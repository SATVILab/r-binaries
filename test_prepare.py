import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prepare
import request
from test_request import archive


class Prepare(unittest.TestCase):
    def setUp(self):
        self.lock = dict(R=dict(Version="4.4.2"), Bioconductor=dict(Version="3.20"),
                         Packages=dict(pkg=dict(Version="9.0")))

    def test_prefer_existing_exact_target_and_numeric_ceiling(self):
        asset = dict(package="pkg", source="CRAN", r_patch="4.4.2", os="linux",
                     distro="noble", arch="x86_64", bioc="3.20")
        assets = [dict(asset, version=v) for v in ("1.9", "1.10-0", "1.11")]
        assets.append(dict(asset, version="1.10.1", r_patch="4.4.3"))
        with patch("lookup.releases", return_value=dict(assets=assets)):
            for spec, expected in (("pkg", "1.11"), ("pkg<=1.10.1", "1.10-0"),
                                   ("pkg@1.1", "1.1"), ("bioc::pkg@2.0", "2.0")):
                lock, name, data = prepare.resolve(spec, self.lock)
                self.assertEqual(lock["Packages"][name]["Version"], expected)
                self.assertIsNone(data)
        self.assertEqual(self.lock["Packages"]["pkg"]["Version"], "9.0")

    def test_upstream_before_build_and_source_minimum(self):
        index = {("pkg", "1.5"): {"Built": "R 4.4.2; x86_64-pc-linux-gnu;"}}
        with patch("catalogue.index", return_value=index):
            lock, name, _ = prepare.resolve("pkg", self.lock)
            self.assertEqual(lock["Packages"][name]["Version"], "1.5")
        with patch("catalogue.index", return_value={("pkg", "3.0"): {"Depends": "R (>= 4.5)"}}):
            with self.assertRaisesRegex(ValueError, "newer R"):
                prepare.resolve("pkg", self.lock)

    def test_archive_bound(self):
        with patch("catalogue.index", return_value={("pkg", "3.0"): {}}), patch(
                "request.fetch", return_value=b'href="pkg_1.8.tar.gz" href="pkg_2.0.tar.gz"'):
            lock, name, _ = prepare.resolve("bioc::pkg<=1.9", self.lock)
            self.assertEqual(lock["Packages"][name]["Version"], "1.8")
            with self.assertRaises(ValueError):
                prepare.resolve("bioc::pkg<=1.0", self.lock)

    def test_resolve_git_before_reading_description(self):
        sha = "a" * 40
        with patch("request.fetch", side_effect=[json.dumps(dict(sha=sha)), archive()]) as fetch:
            lock, name, data = prepare.resolve("https://github.com/org/other@branch", self.lock)
            self.assertEqual(name, "scamp")
            self.assertEqual(lock["Packages"][name]["RemoteSha"], sha)
            fetch.assert_called_with("https://codeload.github.com/org/other/tar.gz/" + sha)

    def test_local_only_exact_public_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.tar.gz"
            path.write_bytes(archive(extra="Repository: CRAN"))
            lock, name, data = prepare.resolve(str(path), self.lock)
            with patch("lookup.check", return_value=dict(outcome="gap")), patch(
                    "request.fetch", return_value=b"other"), self.assertRaisesRegex(ValueError, "differs"):
                request.draft(lock, name, archive=data)
            with self.assertRaises(ValueError):
                prepare.resolve(str(path), self.lock, public=True)

    def test_reject_untrusted_inputs_before_download(self):
        with patch("request.fetch", side_effect=AssertionError):
            for spec in ("org/../bad", "https://example.com/user/repo", "a/..", "pkg>=1.0", "pkg@latest"):
                with self.assertRaises(ValueError):
                    prepare.resolve(spec, self.lock)

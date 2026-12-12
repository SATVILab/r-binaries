"""Offline selection, preparation and append-only publication checks."""
import contextlib
import csv
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lookup
import monthly
import promotion
import publish
import stage


class Selection(unittest.TestCase):
    def setUp(self):
        with open("keep-latest.csv") as stream:
            self.request = next(csv.DictReader(stream))
        self.pin = dict(self.request, version="2.26.0")

    def test_corresponding_source(self):
        record = json.loads(Path("pins-CytoML-2.18.3.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "Missing"):
                publish.corresponding_source(root, record)
            upstream = root / "source.tar.gz"
            upstream.write_bytes(b"Original")
            record["source_sha256"] = stage.sha256(upstream)
            bundle = root / "corresponding-source.tar.gz"
            bundle.write_bytes(b"Includes linked dependencies and build scripts")
            (root / "corresponding-source.sha256").write_text(stage.sha256(bundle))
            assets = publish.corresponding_source(root, record)
            self.assertEqual(len(assets), 2)
            self.assertIn(bundle, assets.values())
            with patch("subprocess.run") as get:
                get.side_effect = lambda cmd, **kw: shutil.copyfile(
                    assets[cmd[-1].split("/")[-1]], cmd[-2])
                publish.verify_supplements("https://example.org/tag/binary", assets)
                self.assertEqual(get.call_count, 2)
                get.side_effect = lambda cmd, **kw: Path(cmd[-2]).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Public source"):
                    publish.verify_supplements("https://example.org/tag/binary", assets)
            bundle.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksum"):
                publish.corresponding_source(root, record)

    def test_bioc_release_notes_keep_notices_literal(self):
        record = json.loads(Path("pins-CytoML-2.18.3.json").read_text())
        record.update(sha256="b" * 64, bytes=1024, patch_authors=["A", "B"],
                      redistribution_terms="Retain notice\n# Original terms",
                      justification="Private deliberations")
        notes = publish.release_notes(record)
        self.assertIn("Bioconductor 3.20", notes)
        self.assertIn("linux noble x86_64", notes)
        self.assertIn("Patch authors: A, B", notes)
        self.assertIn("\n    # Original terms", notes)
        self.assertNotIn(record["justification"], notes)
        for key in ("authors", "license", "source_url", "source_sha256", "revision"):
            self.assertIn(record[key], notes)

    def test_prior_release(self):
        asset = dict(self.pin, status="published", url="fixture", sha256="a" * 64)
        with patch("lookup.releases", return_value=dict(assets=[asset])), \
                patch("lookup.index", return_value=None) as fetch:
            self.assertEqual(lookup.check(self.pin)["outcome"], "published")
            fetch.assert_not_called()
            with self.assertRaisesRegex(ValueError, "unknown"):
                stage.confirmed_gap(dict(self.pin, r_patch="4.6.1"))
            with self.assertRaisesRegex(ValueError, "published"):
                stage.confirmed_gap(self.pin)

    def test_private_trial_cannot_be_promoted(self):
        req = json.loads(Path("pins-CytoML-2.18.3.json").read_text())
        req["builder"] = "trial@sha256:" + "f" * 64
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            src = root / "source"
            src.write_bytes(b"fixture")
            with self.assertRaisesRegex(ValueError, "Required strings"):
                stage.review(req, src)
            with self.assertRaisesRegex(ValueError, "checksum"):
                stage.review(req, src, private_trial=True)
            req["source_sha256"] = stage.sha256(src)
            stage.review(req, src, private_trial=True)
            self.assertTrue(req["private_trial"])
            req.update(outcome="tested", redistribution_approved=True)
            (root / "build.json").write_text(json.dumps(req))
            with self.assertRaisesRegex(ValueError, "reviewed"):
                promotion.candidate(root, "org/repo", root / "dist")
            with self.assertRaisesRegex(ValueError, "unapproved"):
                stage.review(req, src, private_trial=True)

    def test_git_source_fallback_and_empty_universe(self):
        pin = dict(self.pin, source="org/pkg@" + "a" * 40)
        row = {("CytoML", "2.26.0"): {"Version": "2.26.0", "SHA256": "b" * 64}}
        def idx(url):
            return None if "org.r-universe" in url else row
        with patch("lookup.index", side_effect=idx), patch("lookup.get") as get:
            get.return_value = (b"[]", 503)
            self.assertEqual(lookup.check(pin)["outcome"], "unknown")
            get.return_value = (b"[]", 200)
            self.assertEqual(lookup.check(pin)["outcome"], "gap")
            get.return_value = (b'["pkg"]', 200)
            self.assertEqual(lookup.check(pin)["outcome"], "unknown")

    def test_git(self):
        sha = "a" * 40
        pin = dict(self.pin, source="org/pkg@" + sha)
        entry = dict(Version=pin["version"], Built="R 4.6.2; x86_64-pc-linux-gnu; date; unix",
                     RemoteUrl="https://github.com/org/pkg", RemoteSha="b" * 40)
        with patch("lookup.index", return_value={("CytoML", "2.26.0"): entry}):
            self.assertEqual(lookup.check(pin)["outcome"], "review")
            entry["RemoteSha"] = sha
            self.assertEqual(lookup.check(pin)["outcome"], "indexed")
        with self.assertRaisesRegex(ValueError, "Git URL"):
            stage.validate_source(dict(pin, revision=sha, source_url="https://example.org/pkg"))

    def test_monthly(self):
        db = {("CytoML", "2.26.1"): {}, ("CytoML", "2.27.1"): {},
              ("CytoML", "2.26.2"): {"Depends": "methods, R (>= 4.7.0)"},
              ("Other", "3.0.0"): {}}
        with patch("monthly.index", return_value=db), patch("monthly.check") as lookup_one:
            monthly.latest(self.request)
            lookup_one.assert_called_once_with(dict(self.request, version="2.26.1"))
        with patch("monthly.subprocess.run") as send, patch("monthly.subprocess.check_output") as issues:
            for outcome in ("unknown", "indexed", "published", "review"):
                monthly.propose(self.request, dict(outcome=outcome))
            issues.assert_not_called()
            issues.return_value = "[]"
            result = dict(self.pin, outcome="gap")
            monthly.propose(self.request, result)
            send.assert_called_once()
            issues.return_value = json.dumps([{"title": send.call_args.args[0][4]}])
            monthly.propose(self.request, result)
            send.assert_called_once()

    @unittest.skipUnless(platform.machine() == "x86_64" and sys.platform == "linux" and
                         shutil.which("Rscript"), "requires target R")
    def test_approved_stage(self):
        # Exercise review, real R CMD INSTALL, archive verification and both
        # promotion steps. Stub only the inventory, provider and public network.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / "testasset"
            (package / "R").mkdir(parents=True)
            (package / "DESCRIPTION").write_text("""Package: testasset
Version: 1.0
Title: Offline Test
Description: Verify promotion.
Author: Test
Maintainer: Test <test@example.org>
License: CC0
""")
            (package / "R/f.R").write_text("f <- function() TRUE\n")
            (package / "NAMESPACE").write_text("export(f)\n")
            source = root / "testasset_1.0.tar.gz"
            with tarfile.open(source, "w:gz", format=tarfile.GNU_FORMAT) as tar:
                tar.add(package, arcname="testasset")
            r = subprocess.check_output(["Rscript", "--vanilla", "-e",
                                         "cat(as.character(getRversion()))"], text=True)
            req = dict(package="testasset", version="1.0", os="linux", arch="x86_64",
                       distro=platform.freedesktop_os_release()["VERSION_CODENAME"], bioc=None,
                       r_patch=r, source="CRAN", revision="1.0", source_sha256=stage.sha256(source),
                       source_url="https://example.org/testasset_1.0.tar.gz", license="CC0",
                       authors="Test", reviewer="Test", redistribution_terms="CC0",
                       redistribution_approved=True, patch_authors=[], justification="unit test",
                       builder="example.invalid/builder@sha256:" + "b" * 64)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps(req))
            stage_dir = root / "stage"
            with patch("stage.read_requests", return_value=[req]), \
                    patch("lookup.index", return_value={("other", "1"): {}}), \
                    patch("lookup.inspect", return_value={"status": 404}):
                stage.build(req.copy(), source, stage_dir)
            revision = "f" * 40
            git = dict(req, source="example/testasset@" + revision, revision=revision,
                       source_url="https://codeload.github.com/example/testasset/tar.gz/" + revision)
            with patch("stage.read_requests", return_value=[git]), \
                    patch("lookup.index", return_value={("other", "1"): {}}):
                stage.build(git.copy(), source, root / "git")
            git_asset = promotion.candidate(root / "git", "example/fixture", root / "git-out")
            promotion.check_release(git_asset)
            with self.assertRaisesRegex(ValueError, "Archive"):
                promotion.verify_binary(root / "git-out" / promotion.asset_name(git_asset),
                                        dict(git_asset, revision="a" * 40))
            output = root / "proposal"
            args = [str(manifest), str(stage_dir), "example/fixture"]
            with patch.object(sys, "argv", ["promotion.py", "prepare", *args, str(output)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                promotion.main()
            record = json.loads((output / "verified.json").read_text())
            self.assertEqual(record["status"], "verified")
            self.assertEqual(record["checked"]["outcome"], "gap")
            archive = output / promotion.asset_name(record)
            with patch("subprocess.run") as download:
                download.side_effect = lambda cmd, **kw: shutil.copyfile(archive, cmd[-2])
                promotion.verify_download(record)
                with self.assertRaisesRegex(ValueError, "Public bytes"):
                    promotion.verify_download(dict(record, sha256="0" * 64))
            with self.assertRaisesRegex(ValueError, "immutable"):
                promotion.verify_append(dict(assets=[]), [record])
            with self.assertRaisesRegex(ValueError, "replaced"):
                promotion.unique_asset(record, [record])
            with self.assertRaisesRegex(ValueError, "unapproved"):
                promotion.check_release(dict(record, redistribution_approved=False))
            with self.assertRaisesRegex(ValueError, "unapproved"):
                promotion.check_release(dict(record, fixture=True))
            with self.assertRaisesRegex(ValueError, "revision"):
                promotion.check_release(dict(record, revision="wrong"))
            # This is an isolated simulation. No token or real release endpoint.
            tag = "testasset-1.0"
            existing = {tag: dict(immutable=True, assets=[dict(name="other-target.tar.gz")])}
            with patch("publish.github", return_value={"visibility": "private"}), \
                    patch("subprocess.run") as command:
                with self.assertRaisesRegex(ValueError, "Public"):
                    publish.upload(output, "example/fixture", record["sha256"], [])
                command.assert_not_called()
            with patch("publish.github", return_value={"visibility": "public"}), \
                    patch("subprocess.check_output") as api, patch("subprocess.run") as cli:
                api.return_value = json.dumps([[dict(tag_name=tag, **existing[tag])]])
                cli.side_effect = lambda cmd, **kw: (
                    shutil.copyfile(archive, cmd[-2]) if cmd[0] == "curl" else None)
                with self.assertRaisesRegex(ValueError, "approved"):
                    publish.upload(output, "example/fixture", "0" * 64, [])
                cli.assert_not_called()
                receipt = publish.upload(output, "example/fixture", record["sha256"], [])
                self.assertEqual(cli.call_args_list[0].args[0][:4],
                                 ["gh", "release", "create", tag + "-r2"])
                notes = cli.call_args_list[0].kwargs["input"]
                for value in (record["source_url"], record["source_sha256"], record["sha256"],
                              archive.name, "plain R", "R " + r, "Authors: Test", "Licence: CC0"):
                    self.assertIn(value, notes)
                self.assertEqual(cli.call_count, 2)  # create and verify, no edits
                self.assertIn("/testasset-1.0-r2/", receipt["url"])
                self.assertEqual(receipt["status"], "published")
                existing[tag]["immutable"] = False
                self.assertEqual(publish.choose_tag(record, existing), tag)
                original = "Earlier target and its notices.\n"
                mutable = dict(existing[tag], id=73, draft=False, tag_name=tag, body=original)
                api.return_value = json.dumps([[mutable]])
                with patch("publish.github", side_effect=[{"visibility": "public"}, mutable]):
                    cli.reset_mock()
                    publish.upload(output, "example/fixture", record["sha256"], [])
                    upload, download, edit = cli.call_args_list
                    self.assertEqual(upload.args[0][:4], ["gh", "release", "upload", tag])
                    self.assertNotIn("--clobber", upload.args[0])
                    self.assertEqual(download.args[0][0], "curl")
                    self.assertIn("repos/example/fixture/releases/73", edit.args[0])
                    self.assertEqual(json.loads(edit.kwargs["input"]), {"body": original + "\n\n" + notes})
                changed = dict(mutable, body="Concurrent user edit")
                with patch("publish.github", side_effect=[{"visibility": "public"}, changed]):
                    cli.reset_mock()
                    with self.assertRaisesRegex(ValueError, "Release changed"):
                        publish.upload(output, "example/fixture", record["sha256"], [])
                    self.assertEqual(cli.call_count, 2)  # no edit after conflict
                existing[tag]["assets"].append(dict(name=archive.name))
                with self.assertRaisesRegex(ValueError, "Existing"):
                    publish.choose_tag(record, existing)
                # The index operation receives no manifest or staged tree.
                path = root / "receipt.json"
                path.write_text(json.dumps(receipt))
                current = Path.cwd()
                try:
                    os.chdir(root)
                    Path("releases.json").write_text('{"schema":1,"assets":[]}')
                    with patch.object(sys, "argv", ["promotion.py", "record", str(path)]):
                        promotion.main()
                        self.assertEqual(lookup.releases()["assets"], [receipt])
                        with self.assertRaisesRegex(ValueError, "replaced"):
                            promotion.main()
                finally:
                    os.chdir(current)

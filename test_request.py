"""Public source and upstream responses are simulated. No R code is run."""
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import request
import stage


def archive(package="scamp", version="0.5.0", extra=""):
    text = (f"Package: {package}\nVersion: {version}\nLicense: GPL (>= 3)\n"
            f"Authors@R: stop(\n    'never execute')\n{extra}").encode()
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        member = tarfile.TarInfo("source/DESCRIPTION")
        member.size = len(text)
        tar.addfile(member, io.BytesIO(text))
    return data.getvalue()


class Request(unittest.TestCase):
    def setUp(self):
        self.git = dict(Package="scamp", Version="0.5.0", Source="GitHub",
                        RemoteRepo="scamp", RemoteUsername="RGLab",
                        RemoteSha="ef0a40b911c42b9bb5d98969d7e8da0fd9e79224")
        self.lock = dict(R=dict(Version="4.4.2", Repositories=[
            dict(Name="CRAN", URL="https://cloud.r-project.org")]),
            Bioconductor=dict(Version="3.20"),
            Packages=dict(scamp=self.git, BiocVersion=dict(Version="3.20.0")))
        self.builder = "builder@sha256:" + "a" * 64
        self.data = archive()
        self.fetch = self.enter_patch("request.fetch", self.data)
        self.check = self.enter_patch("lookup.check", dict(outcome="gap"))

    def enter_patch(self, name, result):
        mocked = patch(name, return_value=result)
        self.addCleanup(mocked.stop)
        return mocked.start()

    def test_manifest_only_permits_private_review(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            root = Path(tmp)
            lock = root / "renv.lock"
            raw = json.dumps(self.lock)
            lock.write_text(raw)
            output = root / "draft.json"
            code = request.run(request.load_lock(lock), "scamp", None, self.builder, output)
            self.assertEqual(code, 0)
            self.assertEqual(lock.read_text(), raw)
            self.assertNotIn("inventory_suggestion", json.loads(out.getvalue()))
            manifest = json.loads(output.read_text())
            self.assertFalse(manifest["redistribution_approved"])
            self.assertEqual(manifest["reviewer"], "")
            self.assertEqual(manifest["revision"], self.git["RemoteSha"])
            self.assertEqual(manifest["authors"], "stop( 'never execute')")
            self.assertEqual(manifest["distro"], "noble")
            src = root / "source"
            src.write_bytes(self.data)
            with self.assertRaises(ValueError):
                stage.review(manifest, src)
            stage.review(manifest, src, private_trial=True)
            with self.assertRaises(FileExistsError):
                request.run(self.lock, "scamp", None, self.builder, output)

    def test_blocked_requests_explain_why(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "draft.json"
            for outcome in ("review", "unknown", "indexed", "published"):
                self.check.return_value = dict(outcome=outcome, evidence={"provider": None})
                with redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(request.run(self.lock, "scamp", None, None, output), 1)
                self.assertEqual(json.loads(out.getvalue())["checked"], self.check.return_value)
                self.assertFalse(output.exists())

    def test_refuse_ambiguous_targets_before_network(self):
        for changes in (dict(RemoteHost="internal.example"), dict(RemoteSha="main"),
                        dict(RemoteSubdir="pkg"), dict(RemoteUrl="https://example.org"),
                        dict(RemotePkgRef="other/pkg"), dict(Source="Local"),
                        dict(Source="Repository", Repository="internal")):
            self.lock["Packages"]["scamp"] = dict(self.git, **changes)
            with self.assertRaises(ValueError):
                request.draft(self.lock, "scamp")
        self.lock["Packages"]["scamp"] = self.git
        with self.assertRaises(ValueError):
            request.draft(self.lock, "scamp", "jammy")
        with self.assertRaises(ValueError):
            request.draft(self.lock, "scamp", builder="image:latest")
        self.lock["Packages"]["BiocVersion"]["Version"] = "3.16.0"
        with self.assertRaisesRegex(ValueError, "BiocVersion"):
            request.draft(self.lock, "scamp")
        self.fetch.assert_not_called()
        self.check.assert_not_called()

    def test_no_guessing_source_identity(self):
        with self.assertRaisesRegex(ValueError, "differs"):
            request.draft(self.lock, "scamp", archive=b"different")
        for data in (archive("other"), archive(extra="Built: yes"),
                     archive(extra="Package: other")):
            self.fetch.return_value = data
            with self.assertRaises(ValueError):
                request.draft(self.lock, "scamp")

    def test_public_locks_only(self):
        self.fetch.return_value = json.dumps(self.lock).encode()
        with self.assertRaisesRegex(ValueError, "checksum"):
            request.load_lock("L7")
        url = "https://raw.githubusercontent.com/org/project/" + "a" * 40 + "/renv.lock"
        self.assertEqual(request.load_lock(url), self.lock)
        for invalid in (url.replace("a" * 40, "main"), url + "?token=x", "https://example.org"):
            with self.assertRaises(ValueError):
                request.load_lock(invalid)
        self.fetch.return_value = b'{"Packages":{}, "Packages":{}}'
        with self.assertRaisesRegex(ValueError, "duplicate"):
            request.load_lock(url)

    def test_unknown_index_still_reports_posit_candidate_without_drafting(self):
        self.lock["Packages"]["pkg"] = dict(Package="pkg", Version="1.0",
                                            Source="Repository", Repository="CRAN")
        self.check.return_value = dict(outcome="unknown")
        with patch("lookup.ppm", return_value=("review", [dict(status=200)])):
            report, manifest = request.draft(self.lock, "pkg")
        self.assertIsNone(manifest)
        self.assertEqual(report["checked"]["ppm_status"], "review")
        self.assertEqual(report["outcome"], "unknown")

    def test_cran_archive_and_inventory_suggestion(self):
        self.lock["Packages"]["testPkg"] = dict(Package="testPkg", Version="1.0",
                                                Source="Repository", Repository="CRAN")
        data = archive("testPkg", "1.0")
        self.fetch.side_effect = [FileNotFoundError(), data]
        report, manifest = request.draft(self.lock, "testPkg")
        self.assertEqual(report["inventory_suggestion"]["package"], "testPkg")
        self.assertIn("/Archive/testPkg/", manifest["source_url"])
        self.assertEqual(manifest["builder"], "")
        self.assertEqual(manifest["source_sha256"], hashlib.sha256(data).hexdigest())

    def test_bioc_requires_matching_branch_revision_and_archive(self):
        commit = "a" * 40
        record = dict(Package="testPkg", Version="1.0", Source="Bioconductor",
                      git_last_commit=commit)
        self.lock["Packages"]["testPkg"] = record
        data = archive("testPkg", "1.0", "git_branch: RELEASE_3_20\ngit_last_commit: aaaaaaa")
        self.fetch.return_value = data
        url = "https://bioconductor.org/packages/3.20/bioc/src/contrib/testPkg_1.0.tar.gz"
        pin = dict(url=url, sha256=hashlib.sha256(data).hexdigest())
        self.check.return_value["archive"] = dict(source_archives=[pin])
        self.assertEqual(request.draft(self.lock, "testPkg")[1]["revision"], commit)
        record["git_last_commit"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "revision"):
            request.draft(self.lock, "testPkg")
        pin["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "changed"):
            request.draft(self.lock, "testPkg")


class PublicDownload(unittest.TestCase):
    @patch("subprocess.check_output", return_value=b"redirect302")
    def test_redirects_refused(self, curl):
        with self.assertRaisesRegex(ValueError, "redirected"):
            request.fetch("https://codeload.github.com/org/package/tar.gz/" + "a" * 40)
        self.assertNotIn("-L", curl.call_args.args[0])

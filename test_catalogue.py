import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import catalogue
import stage


class Survey(unittest.TestCase):
    def setUp(self):
        self.req = dict(package="flowCore", version="2.26.0", r="4.6",
                        source="Bioconductor", bioc="3.24")
        self.entry = {"Version": "2.26.0", "Built": "R 4.6.2; x86_64-pc-linux-gnu; 2026; unix"}
        self.index = {("flowCore", "2.26.0"): self.entry, ("BiocVersion", "3.24.0"): {}}

    def test_gate(self):
        with patch("stage.index", return_value=self.index) as fetch:
            with self.assertRaisesRegex(ValueError, "indexed"):
                stage.require_gap(self.req, "linux-x86_64")
            fetch.return_value = None
            with self.assertRaisesRegex(ValueError, "unknown"):
                stage.require_gap(self.req, "linux-x86_64")
            fetch.return_value = {("other", "1"): {}}
            self.assertEqual(len(stage.require_gap(self.req, "linux-x86_64")), 3)

    def test_compatibility(self):
        def outcome():
            return catalogue.assess(self.req, "linux-x86_64",
                                    {"https://bioc-release.r-universe.dev": self.index})["outcome"]

        self.assertEqual(outcome(), "indexed")
        self.req["source"] = "someone/flowCore@revision"
        self.assertEqual(outcome(), "review")
        self.req["source"] = "Bioconductor"
        self.index[("BiocVersion", "3.25.0")] = self.index.pop(("BiocVersion", "3.24.0"))
        self.assertNotEqual(outcome(), "indexed")
        self.index[("BiocVersion", "3.24.0")] = self.index.pop(("BiocVersion", "3.25.0"))
        self.entry["Platform"] = "aarch64-linux-gnu"
        self.assertNotEqual(outcome(), "indexed")
        self.entry.pop("Built")
        self.assertNotEqual(outcome(), "indexed")
        self.assertEqual(catalogue.assess(self.req, "linux-x86_64",
                                         {"https://bioconductor.org/container-binaries": self.index})["outcome"],
                         "review")

    def test_lock(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "renv.lock"
            pkg = {"Version": "2.26.0", "Source": "Bioconductor"}
            path.write_text(json.dumps({"R": {"Version": "4.6.2"}, "Bioconductor": {"Version": "3.24"},
                                        "Packages": {"flowCore": pkg, "CATALYST": pkg, "flowViz": pkg}}))
            self.assertEqual(catalogue.demand([path, path]), [
                ("4.6.2", "3.24", "flowCore", "2.26.0", "Bioconductor", 2)])

    def test_review(self):
        archive = Path("example.json")
        request = json.loads(archive.read_text())
        request.update(r_patch="4.4.2", bioc="3.20", reviewer="fixture",
                       redistribution_terms="test only")
        with self.assertRaisesRegex(ValueError, "redistribution"):
            stage.review(request, archive)
        request["redistribution_approved"] = True
        with self.assertRaisesRegex(ValueError, "checksum"):
            stage.review(request, archive)
        request["source_sha256"] = stage.sha256(archive)
        self.assertEqual(stage.review(request, archive)["package"], "scamp")
        request["revision"] = "wrong"
        with self.assertRaisesRegex(ValueError, "revision"):
            stage.review(request, archive)

    def test_generated(self):
        data = json.loads(Path("catalogue.json").read_text())
        refs = catalogue.read_requests("demand.csv") + catalogue.read_requests("current.csv")
        self.assertEqual(len(data["rows"]), sum(1 if ref.get("os") else len(catalogue.PLATFORMS) for ref in refs))
        self.assertEqual(catalogue.report(data), Path("COVERAGE.md").read_text())
        for ref in refs:
            if not ref.get("os"):
                self.assertIn(ref["package"], catalogue.TARGETS)
            self.assertEqual(sum(ref.items() <= row.items() for row in data["rows"]), 1 if ref.get("os") else 4)


if __name__ == "__main__":
    unittest.main()

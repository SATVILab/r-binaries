import gzip
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import catalogue
import pins
import stage


class Pins(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("pins.json").read_text())
        self.pin = next(p for p in self.data["pins"] if p["package"] == "CytoML" and p["bioc"] == "3.20")

    def test_snapshot(self):
        self.assertEqual(Path("PINS.md").read_text(), pins.report(self.data))
        self.assertEqual(len(self.data["locks"]), 7)
        self.assertEqual(sum(len(p["locks"]) for p in self.data["pins"]), 32)
        hosts = [(p["r"], p["bioc"], p["distro"], p["arch"], p["package"])
                 for p in self.data["pins"] if p["compatible"]]
        self.assertCountEqual(hosts, [(r, b, catalogue.DISTRO[b], "x86_64", pkg)
                                      for r, b in pins.HOSTS.items() for pkg in pins.TARGETS])
        for p in self.data["pins"]:
            if not p["compatible"]:
                self.assertEqual(p["locks"], ["L6"])
                self.assertNotIn("binary", p)
        self.assertFalse(json.loads(Path("pins-CytoML-2.18.3.json").read_text())["redistribution_approved"])

    def test_old_binary_in_multiversion_index_blocks_build(self):
        records = b"Package: CytoML\nVersion: 2.10.0\n\nPackage: CytoML\nVersion: 2.9.3\n"
        req = dict(package="CytoML", version="2.10.0", r="4.2", bioc="3.16", source="Bioconductor")
        with patch("catalogue.subprocess.check_output", return_value=gzip.compress(records)):
            with self.assertRaisesRegex(ValueError, "review"):
                stage.require_gap(req, "linux-x86_64")

    def test_gap_requires_source_and_no_working_binary(self):
        urls = catalogue.providers("4.4", "3.20", "linux-x86_64")
        indexes = {url: {("CytoML", "2.18.1"): {}} for url in urls}
        source = dict(status=200, metadata={"NeedsCompilation": "yes"})
        binary = dict(status=200, metadata={"Built": "R 4.4.2; x86_64-pc-linux-gnu; now; unix"})
        for response, expected in [(source, "gap with source"), (binary, "PPM binary candidate"),
                                   (dict(status=403), "review")]:
            with patch("pins.inspect", side_effect=[dict(status=404), dict(status=404), response, source]):
                self.assertEqual(pins.audit(self.pin, indexes)["outcome"], expected)
        indexes[urls[2]] = None
        with patch("pins.inspect", side_effect=[dict(status=404), dict(status=404), source]):
            self.assertEqual(pins.audit(self.pin, indexes)["outcome"], "review")

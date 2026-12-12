import csv
import json
import unittest
from collections import Counter
from pathlib import Path

import compiled
import lookup


class CompiledPins(unittest.TestCase):
    def test_historical_parser(self):
        text = """SCOPE: archive-cran-pak
R version 4.4.2 policy exact phase cold
✔ igraph 2.2.1 [built from source in 3.2m]
✔ abind 1.2-3 [installed binary]
"""
        data = compiled.observations(text, 2)
        self.assertEqual(data["igraph"], ("2.2.1", "source", 192))
        self.assertEqual(data["abind"], ("1.2-3", "binary", None))
        for invalid in (text.replace("policy exact", "policy exact_or_newer"), text + text):
            with self.assertRaises(ValueError):
                compiled.observations(invalid, 2)

    def test_distinct_sha_and_stale_measurement(self):
        git = dict(Package="pkg", Source="GitHub", RemoteRepo="pkg", RemoteUsername="user",
                   Version="1.0", LinkingTo=["Rcpp"], RemoteSha="a" * 40)
        lock = dict(sha256="new", compatible=True, r_patch="4.2.3", bioc="3.16",
                    records={"pkg": git})
        other = dict(lock, records={"pkg": dict(git, RemoteSha="b" * 40)})
        rows = compiled.inventory({"L2": lock, "L3": lock, "L4": other,
                                   "L6": dict(lock, compatible=False)},
                                  {"L3": dict(sha256="old", source={"pkg": 30}, job=1)})
        self.assertEqual([row["locks"] for row in rows], ["L2 L3", "L4"])
        self.assertEqual(rows[0]["method"], "unmeasured")
        self.assertEqual(rows[0]["source"], "user/pkg@" + "a" * 40)
        with self.assertRaises(ValueError):
            compiled.identity(dict(git, RemoteSha="a" * 7))

    def test_snapshot(self):
        with compiled.PINS.open() as stream:
            rows = list(csv.DictReader(stream))
        probes = json.loads(Path("compiled-upstream.json").read_text())["records"]
        self.assertEqual(Counter(r["method"] for r in rows),
                         {"source": 34, "binary": 312, "unmeasured": 112})
        self.assertEqual(sum(len(r["locks"].split()) for r in rows), 770)
        self.assertFalse(any("L6" in r["locks"].split() for r in rows))
        self.assertEqual(len(probes), 34)
        for row in rows:
            self.assertEqual(sum(lookup.same(row, result) for result in probes),
                             int(row["method"] == "source"))
        self.assertEqual(compiled.assessment({"source": "CRAN", "outcome": "unknown"}),
                         "Unavailable")

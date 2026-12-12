import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from stimgate import sources


class SourceReview(unittest.TestCase):
    def test_link_gate(self):
        command = ("g++ -std=gnu++11 -shared -L/usr/local/lib/R/lib -L/usr/local/lib "
                   "-o CytoML.so cpp11.o parseFlowJoWorkspace.o "
                   "/opt/stimgate/library/cytolib/lib/libcytolib.a "
                   "/opt/stimgate/library/Rhdf5lib/lib/libhdf5_cpp.a "
                   "/opt/stimgate/library/Rhdf5lib/lib/libhdf5.a "
                   "-lcrypto -lcurl -lsz -laec -lz -ldl -lm -llapack -lblas -lxml2 -L/usr/local/lib/R/lib -lR")
        self.assertEqual(command, sources.verify_linker("setup\n" + command + "\ndone"))
        for invalid in ("", command + " extra.a", command + " -lother", command + "\n" + command):
            with self.assertRaises(ValueError):
                sources.verify_linker(invalid)

    @patch("stimgate.sources.fetch", return_value=b"unverified bytes")
    def test_unverified_source(self, fetch):
        with self.assertRaisesRegex(ValueError, "SHA256"):
            sources.collect("cytolib", b"", {}, {})

    def test_installed_pin_and_notice(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.tar.gz"
            # Use a tiny local archive shaped like the upstream package.
            files = {"cpp11/DESCRIPTION": b"Package: cpp11\nVersion: 1\nLicense: MIT\nAuthor: test\n",
                     "cpp11/LICENSE": b"notice"}
            with tarfile.open(path, "w:gz") as tar:
                for name, data in files.items():
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    tar.addfile(member, io.BytesIO(data))
            data = path.read_bytes()
        pin = ("1", "", sources.digest(data))
        installed = {"cpp11": dict(version="1", commit="", license="MIT")}
        output = {}
        with patch.dict(sources.PINS, cpp11=pin), patch.object(sources, "fetch", return_value=data):
            sources.collect("cpp11", b"", installed, output)
            self.assertEqual(output["notices/cpp11/LICENSE"], b"notice")
            self.assertEqual(output["source/cpp11_1.tar.gz"], data)
            for key in ("version", "license", "commit"):
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    sources.collect("cpp11", b"", {"cpp11": dict(installed["cpp11"], **{key: "x"})}, {})

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "corresponding-source.tar.gz"
            files = {"test": b"first", "notice": b"second"}
            sha = sources.bundle(files, path)
            self.assertEqual(sha, sources.bundle(dict(reversed(files.items())), path))
            self.assertEqual(sha, sources.digest(path.read_bytes()))
            self.assertEqual((path.parent / "corresponding-source.sha256").read_text(),
                             f"{sha}  {path.name}\n")
            with tarfile.open(path) as tar:
                self.assertEqual(sources.member(tar, "CytoML-2.18.3/notice"), b"second")

class ProtocolSources(unittest.TestCase):
    def test_sources_and_notices_without_dependency_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "inputs.tar"
            with tarfile.open(path, "w") as tar:
                for name in ("LICENSE", "inst/include/GatingSet.proto", "inst/include/cytolib/GatingSet.pb.h",
                             "inst/include/generate_pb_code.sh", "src/GatingSet_pb_lib/GatingSet.pb.cc",
                             "src/GatingSet_pb_lib/libGatingSet.pb.so"):
                    entry = tarfile.TarInfo("RProtoBufLib/" + name)
                    data = b"Cytolib C++ library and associated R package" if name == "LICENSE" else b"test"
                    entry.size = len(data)
                    tar.addfile(entry, io.BytesIO(data))
            with tarfile.open(path) as tar:
                files = {}
                sources.protocol_sources(tar, {"License": "BSD_3_clause"}, files)
                self.assertNotIn("source/" + sources.OMIT, files)
                self.assertIn("notices/RProtoBufLib/LICENSE", files)
                self.assertIn("source/RProtoBufLib/inst/include/GatingSet.proto", files)
                with self.assertRaisesRegex(ValueError, "terms"):
                    sources.protocol_sources(tar, {"License": "changed"}, {})

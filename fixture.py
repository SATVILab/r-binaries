"""Offline, disposable end-to-end producer example. Never publish this data."""
import argparse
import gzip
import json
import shutil
import platform
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from promotion import asset_name, candidate, unique_asset
from publish import choose_tag
from stage import compile_verified, sha256


def normalized(member):
    member.mtime = member.uid = member.gid = 0
    member.uname = member.gname = ""
    return member


def example(destination, bioc, extend):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        package = work / "tinyindex"
        (package / "R").mkdir(parents=True)
        (package / "DESCRIPTION").write_text("""Package: tinyindex
Version: 1.0-0
Title: Test Only
Description: Exercise a local binary index.
Author: Test
Maintainer: Test <test@example.org>
License: CC0
""")
        (package / "NAMESPACE").write_text("useDynLib(tinyindex)\nexport(double_it)\n")
        (package / "src").mkdir()
        (package / "src/double.c").write_text("""#include <Rinternals.h>
SEXP double_it(SEXP x) { return ScalarReal(2 * asReal(x)); }
""")
        (package / "R/f.R").write_text('double_it <- function(x) .Call("double_it", x, PACKAGE = "tinyindex")\n')
        source = work / "tinyindex_1.0-0.tar.gz"
        # Same source bytes across the two independent compiler environments.
        with gzip.GzipFile(filename=str(source), mode="wb", mtime=0) as output:
            with tarfile.open(fileobj=output, mode="w", format=tarfile.GNU_FORMAT) as tar:
                tar.add(package, arcname="tinyindex", filter=normalized)
        version = subprocess.check_output(["Rscript", "--vanilla", "-e",
                                           "cat(as.character(getRversion()))"], text=True)
        record = dict(package="tinyindex", version="1.0-0", source="CRAN", revision="1.0-0",
                      source_url="https://example.org/src/contrib/" + source.name,
                      source_sha256=sha256(source), os=platform.system().lower(),
                      distro=platform.freedesktop_os_release()["VERSION_CODENAME"],
                      arch=platform.machine(), r_patch=version, bioc=bioc, authors="Test",
                      license="CC0", patch_authors=[], reviewer="fixture", builder="fixture",
                      checked=[], redistribution_approved=True, redistribution_terms="CC0",
                      justification="Disposable offline test only", fixture=True)
        compile_verified(record, source, work / "stage")
        asset = candidate(work / "stage", "example/fixture", destination)
        asset["status"] = "published"  # Simulate only inside this temporary test catalogue.
        data = dict(schema=1, assets=[])
        if extend:
            original = (extend / "releases.json").read_bytes()
            first, = json.loads(original)["assets"]
            assert first["fixture"] and first["source_sha256"] == asset["source_sha256"]
            unique_asset(asset, [first])
            name = asset_name(first)
            base = first["url"].split("/")[-2]
            tag = choose_tag(asset, {base: dict(immutable=True, assets=[dict(name=name)])})
            assert tag == base + "-r2"
            asset["url"] = asset["url"].replace("/" + base + "/", "/" + tag + "/")
            shutil.copyfile(extend / name, destination / name)
            assert sha256(destination / name) == first["sha256"]
            data["assets"].append(first)
            print("Retained first URL and SHA256", first["url"], first["sha256"])
        data["assets"].append(asset)
        (destination / "releases.json").write_text(json.dumps(data, indent=2) + "\n")
        print(json.dumps(asset))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--bioc")
    parser.add_argument("--extend", type=Path)
    args = parser.parse_args()
    example(args.directory, args.bioc, args.extend)

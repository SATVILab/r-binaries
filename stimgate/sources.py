"""Collect source and notices for the Linux CytoML candidate."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import shlex
import subprocess
import tarfile

BIOC = "https://bioconductor.org/packages/3.20/bioc/src/contrib/"
CRAN = "https://cran.r-project.org/src/contrib/"
REVISION = "fee1f6f77fb66a28f90bacb007f62713f1166ff9"
# Include LinkingTo headers even for dependencies with no static library.
PINS = {
    "CytoML": ("2.18.3", "fee1f6f", "8d9eb04679cded746cb138e548673231f7f801310561a569f227db7f2acbcebe"),
    "cytolib": ("2.18.2", "77ce963", "e8277d24e55d52b2d3d8c2a3c7018a7c0f42f244f84f7f5a2a827c9733a72e3a"),
    "Rhdf5lib": ("1.28.0", "f37cb76", "394d2ec56065066075d6f1299550dd39a9510064b8a030a038ec2b42c8c13051"),
    "RProtoBufLib": ("2.18.0", "f4b0679", "4f308fa04cc1b6c63536816e77557ce7c06a1e54ecd9fff35edd61d3b53024e5"),
    "flowWorkspace": ("4.18.0", "58cdf1d", "2716029899253fee6f7275e19e2c1761e389a49c2655a5557934e7aaff1c4e56"),
    "cpp11": ("0.5.2", "", "0e8ac07f9d599b82e7a811f9d084e5125ae787b1ba04e5ba57f79e2642af091b"),
    "BH": ("1.87.0-1", "", "59829ae635f42a23289a1c51617f5f972704e1b243b604dad20ef5a812e60393"),
}
NOTICES = {
    "CytoML": ["LICENSE", "inst/CITATION"],
    "cytolib": ["LICENSE", "src/boost/LICENSE_1_0.txt"],
    "BH": ["inst/LICENSE_1_0.txt"],
    "flowWorkspace": ["LICENSE"],
    "cpp11": ["LICENSE"],
}
LIBS = ["cytolib/lib/libcytolib.a", "Rhdf5lib/lib/libhdf5_cpp.a", "Rhdf5lib/lib/libhdf5.a"]
REVIEW = """RProtoBufLib 2.18.0 by Mike Jiang declares BSD_3_clause. Its LICENSE
also contains a Fred Hutch agreement. Exhibit A identifies the Cytolib C++
library and associated R package. Keep both notices with this distribution.
The actual cytolib 2.18.2 archive declares AGPL-3.0-only and explicitly marks
License_restricts_use: no, following the upstream change at
https://github.com/RGLab/cytolib/commit/80822f4ab3e2e86c7d65ab326cfb93e5708f6159
See the unmodified notices for the terms of each component. The source
tree includes the protobuf schema, generator, headers and implementation.
The precompiled shared object in the dependency archive is excluded."""
OMIT = "RProtoBufLib/src/GatingSet_pb_lib/libGatingSet.pb.so"


def protocol_sources(tar, fields, files):
    licence = member(tar, "RProtoBufLib/LICENSE")
    if (fields["License"] != "BSD_3_clause" or
            b"Cytolib C++ library and associated R package" not in licence):
        raise ValueError("Review changed protocol dependency terms")
    files["notices/RProtoBufLib/LICENSE"] = licence
    for entry in tar:
        path = Path(entry.name)
        if path.is_absolute() or ".." in path.parts or path.parts[0] != "RProtoBufLib":
            raise ValueError("Unexpected source path")
        if entry.isdir() or entry.name == OMIT:
            continue
        data = member(tar, entry.name)
        if data.startswith(b"\x7fELF"):
            raise ValueError("Unexpected compiled object")
        files["source/" + entry.name] = data
    for path in ("inst/include/GatingSet.proto", "inst/include/cytolib/GatingSet.pb.h",
                 "inst/include/generate_pb_code.sh", "src/GatingSet_pb_lib/GatingSet.pb.cc"):
        if not files.get("source/RProtoBufLib/" + path):
            raise ValueError("Missing protocol source " + path)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_linker(log):
    lines = [line for line in log.splitlines() if " -o CytoML.so " in line]
    if len(lines) != 1:
        raise ValueError("Expected exactly one CytoML link")
    args = shlex.split(lines[0])
    expected = ["cpp11.o", "parseFlowJoWorkspace.o"] + ["/opt/stimgate/library/" + x for x in LIBS]
    if (args[args.index("CytoML.so")+1:] != expected + [
            "-lcrypto", "-lcurl", "-lsz", "-laec", "-lz", "-ldl", "-lm",
            "-llapack", "-lblas", "-lxml2", "-L/usr/local/lib/R/lib", "-lR"]
            or args[:args.index("CytoML.so")] != [
                "g++", "-std=gnu++11", "-shared", "-L/usr/local/lib/R/lib", "-L/usr/local/lib", "-o"]):
        raise ValueError("Unreviewed CytoML link inputs")
    return lines[0]


def builder(image):
    script = r"""
    stopifnot(as.character(getRversion()) == "4.4.2",
              as.character(packageVersion("BiocVersion")) == "3.20.0")
    packages <- commandArgs(TRUE)
    read <- function(pkg) {
      d <- read.dcf(file.path("/opt/stimgate/library", pkg, "DESCRIPTION"))[1,]
      stopifnot(d[["Package"]] == pkg)
      list(version=d[["Version"]], license=d[["License"]],
           commit=if ("git_last_commit" %in% names(d)) d[["git_last_commit"]] else "")
    }
    licences <- c("MIT", "Artistic-2.0", "BSD_3_clause")
    text <- function(x) paste(readLines(file.path(R.home("share"), "licenses", x)), collapse="\n")
    cat(jsonlite::toJSON(list(packages=setNames(lapply(packages, read), packages),
                             notices=setNames(lapply(licences, text), licences)), auto_unbox=TRUE))
    """
    return json.loads(subprocess.check_output([
        "docker", "run", "--rm", "--network", "none", "--entrypoint", "Rscript",
        image, "--vanilla", "-e", script, *sorted(PINS.keys() - {"CytoML"})]))


def member(archive, name):
    item = archive.getmember(name)
    if not item.isfile():
        raise ValueError(name)
    return archive.extractfile(item).read()


def fetch(url):
    return subprocess.check_output(["curl", "-qfsSL", "--retry", "3", "--proto", "=https",
                                    "--max-time", "180", "--max-filesize", "20000000", url])


def collect(name, root_source, installed, files):
    version, commit, sha = PINS[name]
    filename = f"{name}_{version}.tar.gz"
    prefix = f"Archive/{name}/" if not commit or name == "flowWorkspace" else ""
    url = (BIOC if commit else CRAN) + prefix + filename
    data = root_source if name == "CytoML" else fetch(url)
    if digest(data) != sha:
        raise ValueError("Wrong upstream SHA256 for " + name)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        desc = member(tar, name + "/DESCRIPTION")
        fields = dict(re.findall(r"^([\w.-]+): (.*)$", re.sub(r"\n[ \t]+", " ", desc.decode()), re.M))
        if (fields["Package"] != name or fields["Version"] != version
                or fields.get("git_last_commit", "") != commit):
            raise ValueError("Wrong source metadata for " + name)
        if name != "CytoML" and installed[name] != dict(
                version=version, license=fields["License"], commit=commit):
            raise ValueError("Installed dependency mismatch for " + name)
        if name != "RProtoBufLib":
            files["source/" + filename] = data
        files["notices/" + name + "/DESCRIPTION"] = desc
        if name == "cytolib" and (fields["License"].strip() != "AGPL-3.0-only"
                                  or fields["License_restricts_use"].strip() != "no"):
            raise ValueError("Review changed cytolib terms")
        for path in NOTICES.get(name, []):
            files["notices/" + name + "/" + path] = member(tar, name + "/" + path)
        if name == "Rhdf5lib":
            hdf = member(tar, "Rhdf5lib/src/hdf5small_cxx_hl_1.10.7.tar.gz")
            with tarfile.open(fileobj=io.BytesIO(hdf)) as inner:
                for path in ("COPYING", "COPYING_LBNL_HDF5", "libaec-1.0.4/Copyright.txt"):
                    files["notices/hdf5/" + path] = member(inner, "hdf5/" + path)
        if name == "RProtoBufLib":
            protocol_sources(tar, fields, files)
            pb = member(tar, "RProtoBufLib/src/protobuf-3.8.0.tar.gz")
            with tarfile.open(fileobj=io.BytesIO(pb)) as inner:
                files["notices/protobuf/LICENSE"] = member(inner, "protobuf-3.8.0/LICENSE")
    return dict(version=version, commit=commit, url=url, sha256=sha,
                included=True, author=fields["Author"], license=fields["License"])


def bundle(files, path):
    with gzip.GzipFile(str(path), "wb", mtime=0, compresslevel=1) as gz, \
            tarfile.open(fileobj=gz, mode="w|") as archive:
        for name, data in sorted(files.items()):
            item = tarfile.TarInfo("CytoML-2.18.3/" + name)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))
    sha = digest(path.read_bytes())
    path.with_suffix("").with_suffix(".sha256").write_text(f"{sha}  {path.name}\n")
    return sha


def main(image):
    verified = Path("verified")
    record = json.loads((verified / "verified.json").read_text())
    if (not re.fullmatch("sha256:[a-f0-9]{64}", image)
            or record["builder"] != "stimgate-deps@" + image
            or record["status"] != "verified" or record["revision"] != REVISION
            or record["source_sha256"] != PINS["CytoML"][2]
            or record["sha256"] != digest(Path("output/stage/src/contrib/CytoML_2.18.3.tar.gz").read_bytes())):
        raise ValueError("Wrong candidate or builder")
    link = verify_linker(Path("output/build.log").read_text())
    with open("output/dependencies.csv", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if (len({r["package"] for r in rows}) != 74 or len(rows) != 74
            or any(r["actual"] != r["requested"] for r in rows)
            or not {(n, v[0]) for n, v in PINS.items() if n != "CytoML"} <=
                   {(r["package"], r["actual"]) for r in rows}):
        raise ValueError("Wrong dependency manifest")
    info = builder(image)
    files = {"notices/" + k: v.encode() for k, v in info["notices"].items()}
    root = (verified / "source.tar.gz").read_bytes()
    packages = {n: collect(n, root, info["packages"], files) for n in PINS}
    for name in ("Dockerfile", "build-deps.sh", "build.sh"):
        path = Path("stimgate") / name
        data = path.read_bytes()
        if digest(data) != record["builder_files"][name]:
            raise ValueError("Recipe mismatch: " + name)
        files[str(path)] = data
    for name in ("build.R", "repository.R"):
        files[name] = Path(name).read_bytes()
    report = {k: record[k] for k in ("builder", "builder_base", "builder_commit", "compiler", "sha256")}
    ready = (all(p["included"] for p in packages.values()) and
             all(files.get("notices/" + name) for name in ("BSD_3_clause", "RProtoBufLib/LICENSE",
                 "cytolib/LICENSE", "CytoML/LICENSE", "protobuf/LICENSE")))
    report.update(public_release_ready=ready, review=REVIEW, packages=packages, link=link)
    files["review.json"] = json.dumps(report, indent=2).encode()
    files["README.txt"] = (REVIEW + """

The original sources retain their authors and notices. See notices/CytoML
for the AGPLv3 licence and citation. See review.json for revisions, static
inputs, builder and toolchain. cytolib includes Boost. Rhdf5lib includes HDF5.
The embedded protobuf archive is under source/RProtoBufLib/src/.
cpp11's copyright information accompanies the MIT terms from R.

To rebuild on Linux x86_64 from this directory with Docker and network
access to the pinned builder inputs, run bash rebuild.sh. This recreates
the build with public upstream dependencies, including RProtoBufLib.
It does not promise byte-identical compiler output or timestamps.
""").encode()
    files["rebuild.sh"] = f"""#!/usr/bin/env bash
set -euo pipefail
bash stimgate/build.sh
mkdir out
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \\
  -v "$PWD:/producer:ro" -v "$PWD/out:/out" -w /producer --entrypoint Rscript \\
  stimgate-deps:latest --vanilla build.R /producer/source/CytoML_2.18.3.tar.gz \\
  /out/stage CytoML 2.18.3 AGPL-3.0-only 4.4.2 3.20 Bioconductor {REVISION} {PINS['CytoML'][2]}
""".encode()
    files["SHA256SUMS"] = "".join(f"{digest(v)}  {k}\n" for k, v in sorted(files.items())).encode()
    report["bundle_sha256"] = bundle(files, verified / "corresponding-source.tar.gz")
    (verified / "source-review.json").write_text(json.dumps(report, indent=2) + "\n")
    print(REVIEW)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--image", required=True)
    main(cli.parse_args().image)

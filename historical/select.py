"""Select two measured historical pins. No promotion or release credentials."""
import hashlib
import json
from pathlib import Path
import sys

from lookup import check
from pins import get


def fetch(url, digest, path, agent="curl"):
    data, status = get(url, agent)
    if status != 200 or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected response or checksum for {url}")
    path.write_bytes(data)


def select(label, image):
    if label not in ("L4", "L7"):
        raise ValueError("Expected the ACS FAUST or StimGate lock")
    root = Path("trial")
    root.mkdir()
    lock = json.loads(Path("pins.json").read_text())["locks"][label]
    fetch(lock["url"], lock["sha256"], root / "renv.lock")
    records = json.loads((root / "renv.lock").read_text())["Packages"]
    target = dict(os="linux", arch="x86_64", r_patch=lock["r"], bioc=lock["bioc"],
                  distro="jammy" if label == "L4" else "noble")
    request = json.loads(Path("example.json").read_text())
    for key in ("outcome", "sha256", "bytes", "index_bytes"):
        request.pop(key)
    request.update(target, builder=image)
    pin = records["scamp"]
    if (pin["RemoteUsername"] + "/" + pin["RemoteRepo"] + "@" + pin["RemoteSha"]
            != request["source"] or pin["Version"] != request["version"]
            or pin["RemoteHost"] != "api.github.com" or pin.get("RemoteSubdir")):
        raise ValueError("Unexpected Git identity")
    report = dict(lock=lock, scamp=check(request))
    print(json.dumps(report), flush=True)
    if report["scamp"]["outcome"] == "gap":
        fetch(request["source_url"], request["source_sha256"], root / "source.tar.gz")
        (root / "request.json").write_text(json.dumps(request))
    else:
        for endpoint in ("https://rglab.r-universe.dev/api/ls", "https://rglab.r-universe.dev/api/packages/scamp"):
            raw, status = get(endpoint)
            print(endpoint, status, raw[:180], flush=True)
        print("No build permitted for scamp:", report["scamp"]["outcome"])
    if label == "L7":
        if records["igraph"]["Version"] != "2.2.1" or records["igraph"]["Repository"] != "RSPM":
            raise ValueError("Unexpected igraph pin")
        report["igraph"] = check(dict(target, package="igraph", version="2.2.1", source="CRAN"))
        print(json.dumps(report["igraph"]), flush=True)
        # Reviewed upstream bytes. Test the actual R 4.4.2 ABI, not just Built.
        digest = "401cca1eefed9040686b984215067b05426634ad3157235316dd0bdc660488ec"
        url = ("https://packagemanager.posit.co/cran/__linux__/noble/latest/"
               "src/contrib/Archive/igraph/igraph_2.2.1.tar.gz")
        fetch(url, digest, root / "igraph_2.2.1.tar.gz",
              "R/4.4.2 R (4.4.2 x86_64-pc-linux-gnu x86_64 linux-gnu)")
    (root / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    select(*sys.argv[1:])

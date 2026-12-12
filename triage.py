"""Read only the three nominated slow builds from the measured StimGate lock."""
import json
from pathlib import Path

from lookup import check
from pins import get


def triage():
    lock = json.loads(Path("pins.json").read_text())["locks"]["L7"]
    raw, status = get(lock["url"])
    import hashlib
    if status != 200 or hashlib.sha256(raw).hexdigest() != lock["sha256"]:
        raise ValueError("Expected immutable StimGate lock")
    data = json.loads(raw)
    for name in ("igraph", "faust", "CytoML"):
        p = data["Packages"][name]
        source = {"Repository": "CRAN", "Bioconductor": "Bioconductor"}.get(p["Source"])
        if p["Source"] == "GitHub":
            source = f'{p["RemoteUsername"]}/{p["RemoteRepo"]}@{p["RemoteSha"]}'
        result = check(dict(package=name, version=p["Version"], r_patch=data["R"]["Version"],
                            source=source, bioc=data["Bioconductor"]["Version"],
                            os="linux", distro="noble", arch="x86_64"))
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    triage()

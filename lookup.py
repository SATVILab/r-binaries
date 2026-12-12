"""Check one exact Linux request. A missing index never authorises a build."""
import argparse
import subprocess
import json
import re
from pathlib import Path

from catalogue import DISTRO, assess, index, providers
from pins import audit, inspect, get

TARGET = ("package", "version", "source", "r_patch", "bioc", "os", "distro", "arch")
GIT = re.compile(r"([a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+)@([0-9a-f]{40})")


def validate(req):
    for key, pattern in dict(package=r"[A-Za-z][A-Za-z0-9.]*", version=r"\d+(?:[.-]\d+)+",
                             r_patch=r"\d+\.\d+\.\d+", distro=r"[a-z][a-z0-9]+").items():
        if not re.fullmatch(pattern, req[key]):
            raise ValueError(f"Invalid {key}")
    if req["os"] != "linux" or req["arch"] != "x86_64":
        raise ValueError("Only Linux x86_64 release assets are supported")
    if req["source"] not in ("CRAN", "Bioconductor") and (
            not GIT.fullmatch(req["source"]) or re.search(r"/[.]{1,2}@", req["source"])):
        raise ValueError("Use CRAN, Bioconductor or owner/repo@fullsha")
    if req["bioc"] is not None:
        series = {"3.16": "4.2", "3.20": "4.4", "3.24": "4.6"}
        if (DISTRO.get(req["bioc"]) != req["distro"]
                or series.get(req["bioc"]) != req["r_patch"].rsplit(".", 1)[0]):
            raise ValueError("Incompatible Bioconductor target")
    elif req["source"] == "Bioconductor":
        raise ValueError("Missing Bioconductor release")


def same(a, b):
    return all(a[key] == b[key] for key in TARGET)


def releases(path=Path("releases.json")):
    data = json.loads(path.read_text())
    if data["schema"] != 1 or not isinstance(data["assets"], list):
        raise ValueError("Unknown release catalogue format")
    return data


def upstream(req, r):
    if req["source"] == "Bioconductor":
        return providers(r, req["bioc"], "linux-x86_64")
    path = f"bin/linux/{req['distro']}-x86_64/{r}/src/contrib"
    extra = "cran" if req["source"] == "CRAN" else req["source"].split("/")[0].lower()
    if not re.fullmatch(r"[a-z0-9-]+", extra):
        raise ValueError("Invalid R-universe owner")
    return [f"https://{owner}.r-universe.dev/{path}" for owner in dict.fromkeys([extra, "satvilab"])]


def ppm(req):
    pkg, ver, r = req["package"], req["version"], req["r_patch"]
    base = f"https://packagemanager.posit.co/cran/__linux__/{req['distro']}/latest/src/contrib"
    agent = f"R/{r} R ({r} x86_64-pc-linux-gnu x86_64 linux-gnu)"
    observations = []
    for path in ("", f"Archive/{pkg}/"):
        result = inspect(req, f"{base}/{path}{pkg}_{ver}.tar.gz", agent=agent)
        observations.append(result)
        if result["status"] in (404, 410):
            continue
        if result["status"] != 200:
            return "unknown", observations
        if "issue" in result:
            return "review", observations
        built = result["metadata"].get("Built")
        if not built:
            continue  # PPM sometimes supplies the source archive at a binary URL.
        return ("indexed" if re.match(r"R " + re.escape(r) + "; x86_64-[^;]*linux", built)
                else "review"), observations
    return "gap", observations


def git_indexes(req, indexes, evidence):
    """Some Linux R-universe indexes serve the source blob as a fallback."""
    key = req["package"], req["version"]
    for url, records in list(indexes.items()):
        base = url.split("/bin/")[0]
        if records is None:
            # A missing index alone proves nothing. Only an explicit empty
            # package list can establish that this universe publishes nothing.
            try:
                data, status = get(base + "/api/ls")
                if status == 200 and json.loads(data) == []:
                    evidence[url] = {"empty_universe": True}
                    indexes[url] = {}
            except (OSError, ValueError, subprocess.CalledProcessError):
                pass
            continue
        row = records.get(key, {})
        digest = row.get("SHA256", "")
        if row.get("Built") or not re.fullmatch("[a-f0-9]{64}", digest):
            continue
        source = (index(base + "/src/contrib") or {}).get(key, {})
        if source.get("SHA256") == digest and not source.get("Built"):
            evidence[url] = {"source_only_sha256": digest}
            indexes[url] = {k: v for k, v in records.items() if k != key}


def check(req, fetch=None):
    validate(req)
    result = {k: req[k] for k in TARGET}
    for asset in releases()["assets"]:
        if same(req, asset):
            return dict(result, outcome="published", provider=asset["url"], sha256=asset["sha256"])
    r = req["r_patch"].rsplit(".", 1)[0]
    urls = upstream(req, r)
    indexes = {url: (fetch or index)(url) for url in urls}
    result["evidence"] = {url: None if db is None else
                          sorted(v for p, v in db if p == req["package"]) for url, db in indexes.items()}
    if GIT.fullmatch(req["source"]):
        git_indexes(req, indexes, result["evidence"])
    survey = assess(dict(req, r=r), "linux-x86_64", indexes)
    for url, db in indexes.items():
        if not db:
            continue
        entry = db.get((req["package"], req["version"]))
        if not entry:
            continue
        # A name/version hit is never permission to build a duplicate or
        # install a different commit. Preserve the full index observations.
        result.setdefault("candidates", {})[url] = {
            k: entry[k] for k in ("Built", "File", "RemoteSha", "RemoteUrl", "SHA256") if k in entry}
        built = entry.get("Built", "")
        if not built.startswith("R " + req["r_patch"] + ";"):
            survey = dict(outcome="review", provider=url, reason="Check exact patch and archive")
        elif (GIT.fullmatch(req["source"]) and entry.get("RemoteSha") == req["source"].split("@")[1]
              and entry.get("RemoteUrl", "").removesuffix(".git").lower()
              == "https://github.com/" + req["source"].split("@")[0].lower()
              and re.search(r"; x86_64-[^;]*linux", built)):
            survey = dict(outcome="indexed", provider=url)
        elif survey["outcome"] in ("gap", "unknown"):
            survey = dict(outcome="review", provider=url, reason="Confirm architecture and provenance")
    result.update(survey)
    if result["outcome"] != "gap":
        return result
    if req["source"] == "Bioconductor":
        pin = dict({k: req[k] for k in TARGET}, r=req["r_patch"], compatible=True)
        for item in json.loads(Path("pins.json").read_text())["pins"]:
            if item["compatible"] and same(dict(item, r_patch=item["r"]), req):
                pin = item
        result["archive"] = evidence = audit(pin, indexes)
        result["outcome"] = {"gap with source": "gap", "binary candidate": "indexed",
                             "PPM binary candidate": "indexed"}.get(evidence["outcome"], "review")
    if req["source"] == "CRAN":
        result["outcome"], result["ppm"] = ppm(req)
    return result


def search(package, stage):
    rows = json.loads(Path("catalogue.json").read_text())["rows"]
    for row in rows:
        if row["package"] == package:
            print(json.dumps(dict(row, status="requested")))
    if stage:
        manifest = json.loads((stage / "verified.json" if (stage / "verified.json").is_file()
                               else stage / "build.json").read_text())
        if manifest["package"] == package:
            print(json.dumps(dict(manifest, status=manifest.get("status", "staged"))))
    for asset in releases()["assets"]:
        if asset["package"] == package:
            print(json.dumps(asset))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", help="Exact package name, case sensitive")
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--target", nargs=5, metavar=("VERSION", "SOURCE", "R_PATCH", "BIOC_OR_plain", "DISTRO"))
    args = parser.parse_args()
    if args.target:
        version, source, r, bioc, distro = args.target
        print(json.dumps(check(dict(package=args.package, version=version, source=source,
                                    r_patch=r, bioc=None if bioc == "plain" else bioc,
                                    distro=distro, os="linux", arch="x86_64")), indent=2))
    else:
        search(args.package, args.stage)

"""Exact-version survey. No lockfile code is evaluated."""
import csv
import gzip
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

TARGETS = set("""flowCore CytoML flowWorkspace cytolib RProtoBufLib ncdfFlow
openCyto ggcyto FlowSOM ConsensusClusterPlus MIMOSA MIMOSA2 COMPASS faust scamp
Biobase S4Vectors Rhdf5lib rhdf5 XVector GenomicRanges IRanges""".split())
DISTRO = {"3.16": "jammy", "3.20": "noble", "3.24": "resolute"}
PLATFORMS = ["linux-x86_64", "windows-x86_64", "macos-arm64", "macos-x86_64"]


def demand(paths):
    counts = Counter()
    for path in paths:
        lock = json.loads(Path(path).read_text())
        packages = lock["Packages"]
        release = lock["Bioconductor"]["Version"]
        r = lock["R"]["Version"]
        marker = packages.get("BiocVersion", {}).get("Version", release)
        if not (marker == release or marker.startswith(release + ".")):
            print(f"Excluding conflicting BiocVersion {marker} in {path}", file=sys.stderr)
            continue
        for name in sorted(TARGETS & packages.keys()):
            p = packages[name]
            if p["Source"] == "Bioconductor":
                source = "Bioconductor"
            elif p["Source"] == "GitHub" and re.fullmatch("[0-9a-f]{40}", p.get("RemoteSha", "")):
                source = f'{p["RemoteUsername"]}/{p["RemoteRepo"]}@{p["RemoteSha"]}'
            else:
                raise ValueError(f"Review origin of {name} in {path}")
            counts[r, release, name, p["Version"], source] += 1
    return [(*k, counts[k]) for k in sorted(counts)]


def index(url):
    try:
        raw = subprocess.check_output(["curl", "-fsSL", "--max-time", "30",
                                       "--proto", "=https", url + "/PACKAGES.gz"])
        data = gzip.decompress(raw).decode()
        records = {}
        for entry in re.split(r"\n\s*\n", data.strip()):
            entry = re.sub(r"\n[ \t]+", " ", entry)
            fields = dict(re.findall(r"^([\w.]+): (.*)$", entry, re.M))
            if "Version" not in fields or "Package" not in fields:
                return None
            key = (fields["Package"], fields["Version"])
            records[key] = fields
        return records or None
    except (subprocess.CalledProcessError, OSError, EOFError, UnicodeError):
        return None


def providers(r, bioc, platform):
    base = f"https://bioconductor.org/packages/{bioc}"
    if platform == "linux-x86_64":
        path = f"bin/linux/{DISTRO[bioc]}-x86_64/{r}/src/contrib"
        official = base + "/container-binaries/bioconductor_docker/src/contrib"
    else:
        suffix = {"windows-x86_64": "windows",
                  "macos-arm64": "macosx/" + ("sonoma-arm64" if r == "4.6" else "big-sur-arm64"),
                  "macos-x86_64": "macosx" if r == "4.2" else "macosx/big-sur-x86_64"}
        path = f"bin/{suffix[platform]}/contrib/{r}"
        official = base + "/bioc/" + path
    return [official] + [f"https://{name}.r-universe.dev/{path}"
                         for name in ("bioc-release", "satvilab")]


def assess(req, platform, indexes):
    name, version = req["package"], req["version"]
    review = None
    unavailable = False
    for url, records in indexes.items():
        if records is None:
            unavailable = True
            continue
        entry = records.get((name, version), {})
        if entry.get("Version") != version:
            continue
        if platform.startswith("linux"):
            built = entry.get("Built", "").split(";")
            if len(built) < 2 or not built[0].startswith("R " + req["r"] + "."):
                if "container-binaries" in url and not entry.get("Built"):
                    review = dict(outcome="review", provider=url, reason="Inspect Built in archive",
                                  md5=entry.get("MD5sum"), license=entry.get("License"))
                continue
            arch = entry.get("Platform") or built[1].strip()
            if not arch.startswith("x86_64-") or "linux" not in arch:
                review = dict(outcome="review", provider=url, reason="Inspect archive architecture")
                continue
        if req["source"] != "Bioconductor" or "satvilab.r-universe" in url:
            review = dict(outcome="review", provider=url, reason="Verify source identity")
            continue
        if "bioc-release.r-universe" in url:
            if not any(pkg == "BiocVersion" and v.startswith(req["bioc"] + ".") for pkg, v in records):
                continue
        return dict(outcome="indexed", provider=url,
                    sha256=entry.get("SHA256"), md5=entry.get("MD5sum"),
                    license=entry.get("License"), bytes=entry.get("Filesize"))
    return review or dict(outcome="unknown" if unavailable else "gap")


def survey(requests):
    # Additional single-target requests need no platform cross-product.
    selected = [req for req in requests if req.get("os")]
    requests = [req for req in requests if not req.get("os")]
    urls = {(req["r"], req["bioc"], platform): providers(req["r"], req["bioc"], platform)
            for req in requests for platform in PLATFORMS}
    unique = sorted({u for group in urls.values() for u in group})
    with ThreadPoolExecutor(max_workers=5) as pool:
        indexes = dict(zip(unique, pool.map(index, unique)))
    rows = []
    for req in requests:
        for platform in PLATFORMS:
            group = urls[req["r"], req["bioc"], platform]
            result = assess(req, platform, {u: indexes[u] for u in group})
            os, arch = platform.split("-")
            rows.append(dict(**req, os=os, arch=arch,
                             distro=DISTRO[req["bioc"]] if os == "linux" else "", **result))
    if selected:
        from lookup import check
        for req in selected:
            live = check(dict(req, bioc=req["bioc"] or None))
            rows.append({**live, **req})
    return dict(utc=datetime.now(timezone.utc).isoformat(),
                indexes={u: len(records or {}) for u, records in indexes.items()}, rows=rows)


def read_requests(path):
    with open(path) as f:
        return [dict({k: v for k, v in row.items() if v or k == "bioc"},
                     r=".".join(row["r_patch"].split(".")[:2]))
                for row in csv.DictReader(f)]


def report(data):
    lines = ["# Exact binary survey", "", f'Checked {data["utc"]}. See [definitions](README.md#coverage).',
             "", "| R | Bioc | OS | Arch | Indexed | Review | Unknown | Gap |",
             "|---|---|---|---|---:|---:|---:|---:|"]
    counts = Counter()
    for row in data["rows"]:
        key = tuple(row[k] for k in ("r", "bioc", "os", "arch"))
        counts[key, row["outcome"]] += 1
    outcomes = ["indexed", "review", "unknown", "gap"]
    if any(key[1] == "published" for key in counts):
        outcomes.append("published")
        lines[4] += " Published |"
        lines[5] += "---:|"
    for key in sorted(set(k for k, _ in counts)):
        totals = [str(counts[key, x]) for x in outcomes]
        lines.append("| " + " | ".join([*key, *totals]) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["r_patch", "bioc", "package", "version", "source", "locks"])
        writer.writerows(demand(sys.argv[1:]))
    else:
        result = survey(read_requests("demand.csv") + read_requests("current.csv"))
        Path("catalogue.json").write_text(json.dumps(result, indent=2) + "\n")
        Path("COVERAGE.md").write_text(report(result))

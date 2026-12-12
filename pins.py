"""Read-only inspection of the exact Linux archive requests for the two projects."""
import hashlib
import io
import json
import re
import tarfile
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from catalogue import DISTRO, index, providers

TARGETS = ("CytoML", "flowWorkspace", "ncdfFlow", "flowCore", "cytolib", "COMPASS")
HOSTS = {"4.2.3": "3.16", "4.4.2": "3.20"}


def get(url, agent="curl"):
    data = subprocess.check_output(["curl", "-sSL", "-A", agent, "--proto", "=https", "--max-time", "90",
                                    "--retry", "2", "--write-out", "%{http_code}", url])
    return data[:-3], int(data[-3:])


def inventory():
    locks, pins = {}, {}
    for line in Path("pins.tsv").read_text().splitlines():
        label, url = line.split()
        raw, status = get(url)
        if status != 200:
            raise ValueError(f"{url}: HTTP {status}")
        lock = json.loads(raw)
        r, bioc = lock["R"]["Version"], lock["Bioconductor"]["Version"]
        packages = lock["Packages"]
        marker = packages["BiocVersion"]["Version"]
        compatible = HOSTS.get(r) == bioc and marker.startswith(bioc + ".")
        locks[label] = dict(url=url, sha256=hashlib.sha256(raw).hexdigest(), r=r,
                            bioc=bioc, marker=marker, compatible=compatible)
        for package in TARGETS:
            if package not in packages:
                continue
            record = packages[package]
            version = record["Version"]
            if record["Source"] == "Bioconductor":
                source = "Bioconductor"
                if record.get("RemoteSha", version) != version:
                    raise ValueError(f"Unexpected pin in {label}: {package}")
            elif record["Source"] == "GitHub" and re.fullmatch("[0-9a-f]{40}", record.get("RemoteSha", "")):
                source = f'{record["RemoteUsername"]}/{record["RemoteRepo"]}@{record["RemoteSha"]}'
            else:
                raise ValueError(f"Review the origin of {package} in {label}")
            key = (r, bioc, package, version, source, compatible)
            pin = pins.setdefault(key, dict(package=package, version=version, source=source, r=r,
                                             bioc=bioc, locks=[], compatible=compatible))
            pin["locks"].append(label)
            if "git_last_commit" in record:
                revision = record["git_last_commit"]
                if pin.setdefault("revision", revision) != revision:
                    raise ValueError(f"Conflicting release revisions for {key}")
            if compatible:
                pin.update(os="linux", distro=DISTRO[bioc], arch="x86_64")
    return locks, sorted(pins.values(), key=lambda p: (p["bioc"], TARGETS.index(p["package"])))


def inspect(pin, url, md5=None, agent="curl"):
    result = dict(url=url)
    try:
        data, status = get(url, agent)
        if status != 200:
            return dict(result, status=status)
    except (subprocess.CalledProcessError, OSError):
        return dict(result, status="unreachable")
    result.update(status=200, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if md5 and hashlib.md5(data).hexdigest() != md5:
        return dict(result, issue="index checksum mismatch")
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            member = tar.getmember(pin["package"] + "/DESCRIPTION")
            if not member.isfile() or member.size > 1024 * 1024:
                return dict(result, issue="invalid DESCRIPTION")
            desc = tar.extractfile(member).read().decode()
    except (tarfile.TarError, KeyError, UnicodeError, EOFError, OSError):
        return dict(result, issue="invalid package archive")
    fields = dict(re.findall(r"^([\w.]+): (.*)$", desc, re.M))
    result["metadata"] = {k: fields[k] for k in ("Package", "Version", "Built", "License",
                                               "git_branch", "git_last_commit", "NeedsCompilation")
                          if k in fields}
    if fields.get("Package") != pin["package"] or fields.get("Version") != pin["version"]:
        return dict(result, issue="package or version mismatch")
    if pin["source"] == "Bioconductor" and fields.get("git_branch") != "RELEASE_" + pin["bioc"].replace(".", "_"):
        return dict(result, issue="unverified Bioconductor release")
    if "revision" in pin and not fields.get("git_last_commit", "").startswith(pin["revision"]):
        return dict(result, issue="unverified revision")
    return result


def audit(pin, indexes):
    if not pin["compatible"] or pin["source"] != "Bioconductor":
        return dict(pin, outcome="review")
    pkg, version, bioc = pin["package"], pin["version"], pin["bioc"]
    r = pin["r"].rsplit(".", 1)[0]
    urls = providers(r, bioc, "linux-x86_64")
    evidence = {}
    for url in urls:
        db = indexes[url]
        evidence[url] = None if db is None else sorted(v for name, v in db if name == pkg)
    binary = urls[0]
    file = f"/{pkg}_{version}.tar.gz"
    entry = (indexes[binary] or {}).get((pkg, version), {})
    digest = entry.get("MD5sum") if entry.get("Version") == version else None
    # Historical container archives have platform-qualified filenames.
    filename = entry.get("File", file.lstrip("/") if entry else
                         f"{pkg}_{version}_R_x86_64-pc-linux-gnu.tar.gz")
    if not re.fullmatch(r"[a-zA-Z0-9._+-]+[.]tar[.]gz", filename):
        raise ValueError(f"Unexpected archive name {filename}")
    archive = inspect(pin, binary + "/" + filename, digest)
    archive["index_md5"] = digest
    row = dict(pin, indexes=evidence, binary=archive)
    if not entry and archive["status"] in (404, 410):
        row["plain_filename"] = inspect(pin, binary + file)
        if row["plain_filename"]["status"] not in (404, 410):
            return dict(row, outcome="review")
    if archive["status"] == 200:
        built = archive.get("metadata", {}).get("Built", "")
        if not re.match(rf"^R {re.escape(r)}\.\d+; x86_64-[\w-]*linux-gnu; .*; unix$", built):
            archive.setdefault("issue", "unverified binary platform")
        if "issue" not in archive and digest:
            return dict(row, outcome="binary candidate")
    missing = archive["status"] in (404, 410) and all(
        actual is not None and version not in actual for actual in evidence.values())
    if missing:
        # PPM may return source from a Linux binary URL. Check the delivered archive.
        ppm = (f"https://packagemanager.posit.co/bioconductor/__linux__/{pin['distro']}"
               f"/latest/packages/{bioc}/bioc/src/contrib")
        release = pin["r"]
        agent = f"R/{release} R ({release} x86_64-pc-linux-gnu x86_64 linux-gnu)"
        other = row["ppm"] = inspect(pin, ppm + file, agent=agent)
        built = other.get("metadata", {}).get("Built", "")
        if other["status"] == 200 and "issue" not in other and built:
            if re.match(rf"^R {re.escape(r)}\.\d+; x86_64-[\w-]*linux-gnu; .*; unix$", built):
                return dict(row, outcome="PPM binary candidate")
        missing = other["status"] in (404, 410) or (
            other["status"] == 200 and not built and "issue" not in other)
    source = f"https://bioconductor.org/packages/{bioc}/bioc/src/contrib"
    row["source_archives"] = [inspect(pin, source + file)]
    if row["source_archives"][0]["status"] in (404, 410):
        row["source_archives"].append(inspect(pin, source + "/Archive/" + pkg + file))
    last = row["source_archives"][-1]
    if missing and last["status"] == 200 and "issue" not in last and not last["metadata"].get("Built"):
        return dict(row, outcome="gap with source")
    return dict(row, outcome="review")


def report(data):
    lines = ["# Historical Linux pin audit", "", f"Inspected {data['utc']}.",
             "", "Each row combines lockfiles requesting the same pin on the same target. "
             "A candidate passed archive checks only. A gap requires an absent exact binary, readable indexes "
             "and an exact source archive. This audit performs no installs, compilation or publication.",
             "", "| R | Bioc | Ubuntu amd64 | Pin | Revision | Locks | Bioc binary HTTP | Outcome |",
             "|---|---|---|---|---|---|---|---|"]
    for p in data["pins"]:
        cells = [p["r"], p["bioc"], p.get("distro", "unresolved"),
                 p["package"] + " " + p["version"], p.get("revision", "—"), ", ".join(p["locks"]),
                 str(p.get("binary", {}).get("status", "—")), p["outcome"]]
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "See [pins.json](pins.json) for source and binary URLs, HTTP results, "
                  "checksums, byte counts, release branches and platform metadata. "
                  "See [validation and publication notes](README.md#historical-cytometry-pins) "
                  "before considering a build.", "", "## Inputs", ""])
    for label, lock in data["locks"].items():
        repo, revision, path = lock["url"].split("/", 6)[4:]
        url = f"https://github.com/SATVILab/{repo}/blob/{revision}/{path}"
        note = "" if lock["compatible"] else (
            f" — **review** declares {lock['bioc']}, pins BiocVersion {lock['marker']}. No host selected.")
        lines.append(f"- [{label}]({url}) {repo} / {path}{note}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    locks, pins = inventory()
    urls = sorted({url for r, b in HOSTS.items() for url in providers(r.rsplit(".", 1)[0], b, "linux-x86_64")})
    with ThreadPoolExecutor(max_workers=3) as pool:
        indexes = dict(zip(urls, pool.map(index, urls)))
        rows = list(pool.map(lambda p: audit(p, indexes), pins))
    data = dict(utc=datetime.now(timezone.utc).isoformat(), locks=locks, pins=rows)
    Path("pins.json").write_text(json.dumps(data, indent=2) + "\n")
    Path("PINS.md").write_text(report(data))
    print(report(data))

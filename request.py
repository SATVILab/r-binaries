"""Draft an unapproved Linux binary request from one public package pin."""
import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
from pathlib import Path

import lookup
from catalogue import DISTRO, read_requests
from stage import validate_source


def fetch(url):
    """Read a caller-validated public URL without credentials or redirects."""
    if not re.fullmatch(r"https://(?:raw\.githubusercontent\.com|api\.github\.com|codeload\.github\.com|"
                        r"cran\.r-project\.org|bioconductor\.org)/[A-Za-z0-9_./-]+", url):
        raise ValueError("Unsupported public URL")
    raw = subprocess.check_output(["curl", "-q", "-s", "--proto", "=https", "--max-time", "60",
                                   "--max-filesize", str(100 * 1024 * 1024),
                                   "--write-out", "%{http_code}", "--", url])
    if raw[-3:] in (b"404", b"410"):
        raise FileNotFoundError("Public source unavailable")
    if raw[-3:] != b"200":
        raise ValueError("Public download failed or redirected")
    return raw[:-3]


def unique(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Ambiguous duplicate field")
        fields[key] = value
    return fields


def load_lock(spec):
    spec = str(spec)
    pin = None
    if re.fullmatch(r"L[0-9]+", spec):
        pin = json.loads(Path("pins.json").read_text())["locks"][spec]
        spec = pin["url"]
    if pin or "://" in spec:
        if not re.fullmatch(r"https://raw\.githubusercontent\.com/[\w-]+/[\w.-]+/[0-9a-f]{40}/"
                            r"(?:[\w.-]+/)*renv\.lock", spec, re.ASCII) or any(
                                p in (".", "..") for p in spec.split("/")):
            raise ValueError("Use a public raw GitHub renv.lock pinned by full commit")
        raw = fetch(spec)
        if pin and hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError("Lockfile checksum mismatch")
    else:
        raw = Path(spec).read_bytes()
    return json.loads(raw, object_pairs_hook=unique)


def description(data):
    """Read one top-level source DESCRIPTION as text. Never extract or evaluate it."""
    text = None
    with tarfile.open(fileobj=io.BytesIO(data), mode="r|gz") as archive:
        for member in archive:
            if (member.name.startswith("/") or ".." in member.name.split("/")
                    or not (member.isdir() or member.isfile())):
                raise ValueError("Unsupported source archive entry")
            if re.fullmatch(r"[^/]+/DESCRIPTION", member.name):
                if text is not None or not member.isfile() or member.size > 1024 * 1024:
                    raise ValueError("Ambiguous or unsafe DESCRIPTION")
                text = archive.extractfile(member).read().decode()
    if not text:
        raise ValueError("Missing source DESCRIPTION")
    text = re.sub(r"\r?\n[ \t]+", " ", text)
    fields = unique(re.findall(r"^([^:\s]+):[ \t]*(.*)$", text, re.M))
    if "Built" in fields:
        raise ValueError("Expected source, found an installed binary")
    return {k: v.strip() for k, v in fields.items()}


def origin(lock, rec, bioc):
    allowed = {"RemoteType", "RemoteHost", "RemoteRepo", "RemoteUsername", "RemoteRef",
               "RemotePkgRef", "RemoteSha"}
    if ("Path" in rec or rec.get("Private") or
            any(k.lower().startswith("remote") and k not in allowed for k in rec)):
        raise ValueError("Unsupported private source, override, path or subdirectory")
    if rec["Source"] == "GitHub":
        if rec.get("RemoteType", "github") != "github" or rec.get("RemoteHost", "api.github.com") != "api.github.com":
            raise ValueError("Only public GitHub pins are supported")
        repo = f'{rec["RemoteUsername"]}/{rec["RemoteRepo"]}'
        name, _, ref = rec.get("RemotePkgRef", repo).removeprefix("github::").partition("@")
        if name != repo or any(re.fullmatch("[a-fA-F0-9]{40}", value) and
                               value.lower() != rec["RemoteSha"]
                               for value in (ref, rec.get("RemoteRef", ""))):
            raise ValueError("Ambiguous GitHub package reference")
        return f'{repo}@{rec["RemoteSha"]}'
    if rec.get("RemoteSha", rec["Version"]) != rec["Version"] or any(
            k in rec for k in ("RemoteRepo", "RemoteUsername", "RemoteHost", "RemoteRef", "RemotePkgRef")):
        raise ValueError("Ambiguous repository revision")
    if rec["Source"] == "Bioconductor":
        if (not bioc or rec.get("RemoteType", "bioc") != "bioc" or
                rec.get("Repository", "Bioconductor") not in ("Bioconductor", f"Bioconductor {bioc}") or
                rec.get("git_url", f'https://git.bioconductor.org/packages/{rec["Package"]}')
                != f'https://git.bioconductor.org/packages/{rec["Package"]}'):
            raise ValueError("Unsupported Bioconductor origin")
        return "Bioconductor"
    if (rec["Source"] == "Repository" and rec.get("Repository") == "CRAN"
            and rec.get("RemoteType", "cran") in ("standard", "cran")):
        urls = [r["URL"].rstrip("/") for r in lock["R"]["Repositories"] if r["Name"] == "CRAN"]
        if len(urls) == 1 and urls[0] in ("https://cran.r-project.org", "https://cloud.r-project.org",
                                          "https://cran.rstudio.com"):
            return "CRAN"
    raise ValueError("Unknown or ambiguous package origin")


def source(req, proof):
    name, version = req["package"], req["version"]
    file = f"{name}_{version}.tar.gz"
    if req["source"] == "CRAN":
        base = "https://cran.r-project.org/src/contrib/"
        url = base + file
        try:
            return url, fetch(url)
        except FileNotFoundError:
            url = base + f"Archive/{name}/{file}"
            return url, fetch(url)
    evidence = proof["archive"]["source_archives"][-1]
    url = evidence["url"]
    base = f'https://bioconductor.org/packages/{req["bioc"]}/bioc/src/contrib/'
    if url not in (base + file, base + f"Archive/{name}/{file}"):
        raise ValueError("Unexpected source URL")
    data = fetch(url)
    if hashlib.sha256(data).hexdigest() != evidence["sha256"]:
        raise ValueError("Bioconductor archive changed since lookup")
    return url, data


def revision(req, rec, fields, proof, digest):
    if req["source"] == "CRAN":
        return req["version"]
    if req["source"] != "Bioconductor":
        return req["source"].split("@")[1]
    branch = "RELEASE_" + req["bioc"].replace(".", "_")
    if fields.get("git_branch") != branch or rec.get("git_branch", branch) != branch:
        raise ValueError("Bioconductor release mismatch")
    commit = fields.get("git_last_commit", "")
    expected = [rec.get("git_last_commit", ""), proof["archive"].get("revision", "")]
    if not commit and not any(expected):
        return digest
    # Historical Bioconductor DESCRIPTION files may abbreviate the Git SHA.
    known = Path(f'pins-{req["package"]}-{req["version"]}.json')
    if known.is_file():
        pin = json.loads(known.read_text())
        if lookup.same(req, pin) and pin["source_sha256"] == digest:
            expected.append(pin["revision"])
    full = max([commit, *expected], key=len)
    if (not re.fullmatch("[0-9a-f]{40}", full) or len(commit) < 7 or
            any(v and (len(v) < 7 or not full.startswith(v)) for v in [commit, *expected])):
        raise ValueError("Cannot verify full Bioconductor revision")
    return full


def draft(lock, package, distro=None, builder=None, archive=None):
    rec = lock["Packages"].get(package)
    if not rec or rec["Package"] != package:
        raise ValueError("Requested package is absent or inconsistent")
    bioc = lock.get("Bioconductor", {}).get("Version")
    marker = lock["Packages"].get("BiocVersion")
    if marker is not None and (not bioc or not marker["Version"].startswith(bioc + ".")):
        raise ValueError("BiocVersion conflicts with the declared release")
    distro = distro or DISTRO.get(bioc)
    if distro not in DISTRO.values():
        raise ValueError("Specify a supported Linux distribution")
    if builder and not re.fullmatch(r"[a-zA-Z0-9._/:+-]+@sha256:[0-9a-f]{64}", builder):
        raise ValueError("Supply a builder pinned by image digest")
    req = dict(package=package, version=rec["Version"], source=origin(lock, rec, bioc),
               r_patch=lock["R"]["Version"], bioc=bioc, os="linux", arch="x86_64", distro=distro)
    lookup.validate(req)
    git = lookup.GIT.fullmatch(req["source"])
    if git:
        # Check public access before querying the owner's binary index.
        url = f"https://codeload.github.com/{git[1]}/tar.gz/{git[2]}"
        data = fetch(url)
    proof = lookup.check(req)
    # A partial R-universe response must not hide a useful Posit archive.
    # Additional evidence never turns an unknown result into permission to build.
    if req["source"] == "CRAN" and proof["outcome"] in ("review", "unknown") and "ppm" not in proof:
        proof["ppm_status"], proof["ppm"] = lookup.ppm(req)
    report = dict(outcome=proof["outcome"], checked=proof)
    if report["outcome"] != "gap":
        return report, None
    if not git:
        url, data = source(req, proof)
    if archive is not None and archive != data:
        raise ValueError("Local archive differs from public source")
    fields = description(data)
    if fields["Package"] != package or fields["Version"] != req["version"]:
        raise ValueError("Source package or version mismatch")
    authors = fields.get("Author") or fields.get("Authors@R")
    if not authors or not fields.get("License") or rec.get("License", fields["License"]) != fields["License"]:
        raise ValueError("Check author and licence metadata")
    digest = hashlib.sha256(data).hexdigest()
    manifest = dict(req, source_url=url, source_sha256=digest,
                    revision=revision(req, rec, fields, proof, digest),
                    authors=authors, license=fields["License"], patch_authors=[], builder=builder or "",
                    justification="Exact package pin missing from the checked upstream providers.",
                    reviewer="", redistribution_terms="", redistribution_approved=False)
    validate_source(manifest)
    inventory = read_requests("demand.csv") + read_requests("current.csv")
    if not any(all((row.get(k) or None) == req[k] for k in lookup.TARGET[:5])
               and all(not row.get(k) or row[k] == req[k] for k in lookup.TARGET[5:])
               for row in inventory):
        report["inventory_suggestion"] = dict(req, locks=1)
    return report, manifest


def run(lock, package, distro, builder, output, archive=None):
    report, manifest = draft(lock, package, distro, builder, archive)
    print(json.dumps(report, indent=2))
    if manifest is None:
        return 1
    with Path(output).open("x") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock")
    parser.add_argument("package")
    parser.add_argument("--distro")
    parser.add_argument("--builder")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        raise SystemExit(run(load_lock(args.lock), args.package, args.distro, args.builder, args.output))
    except ValueError as e:
        parser.error(str(e))
    except (OSError, KeyError, TypeError, AttributeError, tarfile.TarError, subprocess.CalledProcessError):
        parser.error("Cannot verify public lockfile, pin, archive or new output path")

"""Find an existing binary or prepare one unapproved request. Never run package code."""
import argparse
import json
import re
import subprocess
import tarfile
from pathlib import Path

import catalogue
import lookup
import request

NAME = r"[A-Za-z][A-Za-z0-9.]*"
VERSION = r"[0-9]+(?:[.-][0-9]+)+"


def number(version):
    if not re.fullmatch(VERSION, version):
        raise ValueError("Invalid package version")
    components = list(map(int, re.split("[.-]", version)))
    while components and not components[-1]:
        components.pop()
    return tuple(components)


def github(spec):
    match = re.fullmatch(r"(?:https://github.com/)?([a-zA-Z0-9-]+)/([\w.-]+)(?:@([\w./-]+))?", spec, re.ASCII)
    if not match or any(p in ("", ".", "..") for p in (match[2] + "/" + (match[3] or "HEAD")).split("/")):
        raise ValueError("Use owner/repo or owner/repo@ref with a root DESCRIPTION")
    owner, repo, ref = match.groups()
    sha = ref
    if not re.fullmatch("[0-9a-f]{40}", ref or ""):
        url = f"https://api.github.com/repos/{owner}/{repo}/commits/{ref or 'HEAD'}"
        sha = json.loads(request.fetch(url))["sha"]
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Could not pin GitHub revision")
    data = request.fetch(f"https://codeload.github.com/{owner}/{repo}/tar.gz/{sha}")
    fields = request.description(data)
    return dict(Package=fields["Package"], Version=fields["Version"], Source="GitHub",
                RemoteUsername=owner, RemoteRepo=repo, RemoteSha=sha), data


def choose(name, source, target, ceiling):
    limit = number(ceiling) if ceiling else None

    def eligible(v):
        return limit is None or number(v) <= limit

    approved = [a["version"] for a in lookup.releases()["assets"]
                if a["package"] == name and a["source"] == source
                and all(a[k] == v for k, v in target.items()) and eligible(a["version"])]
    if approved:
        return max(approved, key=number)
    # Prefer an exact-target upstream index candidate to a new source build.
    # The ordinary exact lookup still decides if it is reusable or needs review.
    r = target["r_patch"].rsplit(".", 1)[0]
    urls = lookup.upstream(dict(target, source=source), r)
    candidates = set()
    for url in urls:
        for (package, version), fields in (catalogue.index(url) or {}).items():
            if (package == name and eligible(version) and
                    fields.get("Built", "").startswith("R " + target["r_patch"] + "; x86_64-")
                    and "linux" in fields["Built"]):
                candidates.add(version)
    if candidates:
        return max(candidates, key=number)
    base = ("https://cran.r-project.org/src/contrib" if source == "CRAN" else
            f"https://bioconductor.org/packages/{target['bioc']}/bioc/src/contrib")
    records = catalogue.index(base)
    if records is None:
        raise ValueError("Source index unavailable, specify an exact version or retry")
    versions = []
    for (pkg, v), entry in records.items():
        if pkg != name or not eligible(v):
            continue
        minimum = re.search(r"(?:^|,)\s*R\s*\(\s*(>=|>)\s*(" + VERSION + r")\s*\)", entry.get("Depends", ""))
        if minimum:
            required, actual = number(minimum[2]), number(target["r_patch"])
            if actual < required or (actual == required and minimum[1] == ">"):
                raise ValueError("Current source requires newer R. Specify an older version or ceiling.")
        versions.append(v)
    if not versions:
        page = request.fetch(f"{base}/Archive/{name}/").decode()
        versions = [v for v in re.findall(r'href="' + re.escape(name) + '_(' + VERSION + r')\.tar\.gz"', page)
                    if eligible(v)]
    if not versions:
        raise ValueError("No version within this bound in the selected source")
    return max(versions, key=number)


def resolve(spec, lock, distro=None, public=False):
    bioc = lock.get("Bioconductor", {}).get("Version")
    target = dict(r_patch=lock["R"]["Version"], bioc=bioc, distro=distro or catalogue.DISTRO.get(bioc),
                  os="linux", arch="x86_64")
    lookup.validate(dict(target, package="probe", version="1.0", source="CRAN"))
    packages = {k: v for k, v in lock["Packages"].items() if k == "BiocVersion"}
    resolved = dict(lock, Packages=packages, R=dict(lock["R"], Repositories=[
        dict(Name="CRAN", URL="https://cran.r-project.org")]))
    archive = None
    if spec.endswith(".tar.gz"):
        if public:
            raise ValueError("Local archives require the local command")
        archive = Path(spec).read_bytes()
        fields = request.description(archive)
        name, version = fields["Package"], fields["Version"]
        source = fields.get("Repository", "").split(" ")[0]
        if source not in ("CRAN", "Bioconductor"):
            raise ValueError(f"{name} {version} needs a verifiable public source. Supply owner/repo@commit or a lock pin.")
    elif "/" in spec:
        rec, archive = github(spec)
        packages[rec["Package"]] = rec
        return resolved, rec["Package"], archive
    else:
        match = re.fullmatch(r"(?:(cran|bioc)::)?(" + NAME + ")(?:(@|<=)(" + VERSION + "))?", spec)
        if not match:
            raise ValueError("Use name, name@version, name<=version or owner/repo@ref")
        prefix, name, op, version = match.groups()
        source = "Bioconductor" if prefix == "bioc" else "CRAN"
        if source == "Bioconductor" and not bioc:
            raise ValueError("Choose a Bioconductor release")
        if op != "@":
            version = choose(name, source, target, version)
    rec = dict(Package=name, Version=version, Source=source)
    if source == "CRAN":
        rec.update(Source="Repository", Repository="CRAN")
    packages[name] = rec
    return resolved, name, archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--lock", help="Require this lockfile's exact pin")
    group.add_argument("--target", help="Use only the environment from this lock or R/Bioc/distro")
    parser.add_argument("--distro")
    parser.add_argument("--builder")
    parser.add_argument("--output", default="draft.json")
    parser.add_argument("--public-only", action="store_true")
    args = parser.parse_args()
    try:
        spec = args.target or args.lock
        profile = re.fullmatch(r"([0-9]+\.[0-9]+\.[0-9]+)/(plain|[0-9]+\.[0-9]+)/([a-z0-9]+)", spec)
        if args.target and profile:
            lock = dict(R=dict(Version=profile[1]), Packages={})
            if profile[2] != "plain":
                lock["Bioconductor"] = dict(Version=profile[2])
            if args.distro and args.distro != profile[3]:
                raise ValueError("Conflicting distro choices")
            args.distro = profile[3]
        else:
            if args.public_only and not (re.fullmatch("L[0-9]+", spec) or spec.startswith("https://")):
                raise ValueError("Use a survey label or public lock URL")
            lock = request.load_lock(spec)
        name, data = args.spec, None
        if args.target:
            lock, name, data = resolve(args.spec, lock, args.distro, args.public_only)
        return request.run(lock, name, args.distro, args.builder, args.output, data)
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, KeyError, TypeError, AttributeError, tarfile.TarError, subprocess.CalledProcessError):
        parser.error("Cannot verify package metadata or write a new draft. Check the source and output path.")


if __name__ == "__main__":
    raise SystemExit(main())

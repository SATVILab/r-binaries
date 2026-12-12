"""Stage one reviewed gap on the target host. Never upload it."""
import hashlib
import json
import platform
import re

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from lookup import GIT, check, validate
from catalogue import DISTRO, PLATFORMS, assess, index, providers, read_requests


def sha256(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def validate_source(request):
    git = GIT.fullmatch(request["source"])
    if git:
        repo, sha = git.groups()
        if request["revision"] != sha or request["source_url"] != f"https://codeload.github.com/{repo}/tar.gz/{sha}":
            raise ValueError("Review exact Git URL and revision")
    elif (request["source"] not in ("CRAN", "Bioconductor")
          or request["revision"] not in (request["version"], request["source_sha256"])
          and not re.fullmatch("[a-f0-9]{40}", request["revision"])):
        raise ValueError("Wrong repository revision")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[^\s?#]+", request["source_url"]):
        raise ValueError("Review source URL")


def review(request, archive, *, private_trial=False):
    fields = ("r_patch", "bioc", "package", "version", "source", "os", "arch",
              "source_url", "revision", "authors", "license", "builder", "justification")
    if private_trial:
        if request.get("redistribution_approved") is not False:
            raise ValueError("Private trial requires an explicitly unapproved manifest")
        request["private_trial"] = True
    else:
        fields += ("reviewer", "redistribution_terms")
    if any(not isinstance(request.get(k), str) or not request[k].strip()
           for k in fields if not (k == "bioc" and request[k] is None)):
        raise ValueError(f"Required strings: {fields}")
    if (not private_trial and request.get("redistribution_approved") is not True) or not isinstance(request.get("patch_authors"), list):
        raise ValueError("Review redistribution terms and record patch authors")
    if sha256(archive) != request["source_sha256"]:
        raise ValueError("Source checksum mismatch")
    pin = request["source"].partition("@")[2]
    if pin and pin != request["revision"]:
        raise ValueError("Wrong source revision")
    validate_source(request)
    refs = read_requests("demand.csv") + read_requests("current.csv")
    for row in refs:
        if (all((row[k] or None) == request[k] for k in fields[:5]) and
                all(not row.get(k) or row[k] == request.get(k) for k in ("os", "distro", "arch"))):
            return row
    raise ValueError("No matching reviewed inventory request")


def require_gap(req, target):
    urls = providers(req["r"], req["bioc"], target)
    indexes = {url: index(url) for url in urls}
    status = assess(req, target, indexes)["outcome"]
    if status != "gap":
        raise ValueError(f"No confirmed gap ({status})")
    return urls


def confirmed_gap(request):
    proof = check(request)
    if proof["outcome"] != "gap":
        raise ValueError("No confirmed gap: " + json.dumps(proof))
    if "archive" in proof:
        evidence = proof["archive"]
        source = evidence["source_archives"][-1]
        if request["source_sha256"] != source["sha256"] or not request["revision"].startswith(
                evidence.get("revision", "")):
            raise ValueError("Historical archive or revision mismatch")
    return proof


def build(request, archive, destination, *, private_trial=False):
    if destination.exists():
        raise FileExistsError(destination)
    req = review(request, archive, private_trial=private_trial)
    host = {"Darwin": "macos", "Windows": "windows", "Linux": "linux"}[platform.system()]
    machine = platform.machine().lower()
    arch = {"amd64": "x86_64", "aarch64": "arm64"}.get(machine, machine)
    target = f"{host}-{arch}"
    if target not in PLATFORMS or target != request["os"] + "-" + request["arch"]:
        raise ValueError("Wrong OS or architecture")
    if host == "linux":
        codename = platform.freedesktop_os_release().get("VERSION_CODENAME")
        if codename != request.get("distro", DISTRO.get(req["bioc"])):
            raise ValueError("Wrong Linux distribution")
        request["distro"] = codename
        validate(request)
        if not re.fullmatch(r"[a-zA-Z0-9._/:+-]+@sha256:[0-9a-f]{64}", request["builder"]):
            raise ValueError("Record the pinned builder image digest")
        request["checked"] = confirmed_gap(request)
    else:
        request["checked"] = require_gap(req, target)
    compile_verified(request, archive, destination)


def compile_verified(request, archive, destination):
    """Build and probe the already reviewed source in a disposable library."""
    request["utc"] = datetime.now(timezone.utc).isoformat()
    request["os_release"] = platform.release()
    request["outcome"] = "failed"
    with TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / "repo"
        try:
            subprocess.run(["Rscript", "--vanilla", "build.R", str(archive), str(staging),
                            request["package"], request["version"], request["license"],
                            request["r_patch"], request["bioc"] or "plain", request["source"],
                            request["revision"], request["source_sha256"]], check=True)
            binary, = (p for p in staging.rglob("*") if p.name.endswith((".tar.gz", ".zip", ".tgz")))
            request.update(sha256=sha256(binary), bytes=binary.stat().st_size,
                           path=binary.relative_to(staging).as_posix(), outcome="tested")
            (staging / "build.json").write_text(json.dumps(request, indent=2) + "\n")
            staging.rename(destination)
        except Exception:
            print(json.dumps(request), file=sys.stderr)
            raise


if __name__ == "__main__":
    manifest, source, root = map(Path, sys.argv[1:])
    build(json.loads(manifest.read_text()), source.resolve(), root.resolve())

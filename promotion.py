"""Prepare a target-specific release asset, then index its public bytes."""
import json
import re
import shutil
import tarfile
from pathlib import Path

from stage import sha256


def asset_name(record):
    release = "Bioc" + record["bioc"] if record["bioc"] else "plain"
    return ("{package}_{version}-{os}-{distro}-{arch}-R{r_patch}-".format(**record)
            + release + ".tar.gz")


def candidate(stage, repository, destination):
    record = json.loads((stage / "build.json").read_text())
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise ValueError("Expected owner/repository")
    if record.get("outcome") != "tested" or record.get("redistribution_approved") is not True:
        raise ValueError("Requires a reviewed and tested stage")
    binary = (stage / record["path"]).resolve()
    if not binary.is_relative_to(stage.resolve()) or sha256(binary) != record["sha256"]:
        raise ValueError("Wrong staged archive or digest")
    with tarfile.open(binary, "r:gz") as tar:
        raw = tar.extractfile(record["package"] + "/DESCRIPTION").read().decode()
    fields = dict(re.findall(r"^([\w.-]+): (.*)$", raw, re.M))
    expected = {"Package": record["package"], "Version": record["version"],
                "X-Binary-Source": record["source"], "X-Binary-Revision": record["revision"],
                "X-Binary-Source-SHA256": record["source_sha256"]}
    if not expected.items() <= fields.items() or not fields.get("Built", "").startswith(
            "R " + record["r_patch"] + ";"):
        raise ValueError("Archive does not match the staged source/target")
    name = asset_name(record)
    tag = record["package"] + "-" + record["version"]
    destination.mkdir()
    shutil.copyfile(binary, destination / name)
    record.update(url=f"https://github.com/{repository}/releases/download/{tag}/{name}",
                  status="verified")
    return record

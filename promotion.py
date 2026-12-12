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


def check_release(record):
    from lookup import validate, same
    from stage import validate_source
    validate(record)
    validate_source(record)
    tag = record["package"] + "-" + record["version"]
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/releases/download/"
                        + re.escape(tag) + r"(?:-r(?:[2-9]|[1-9][0-9]+))?/"
                        + re.escape(asset_name(record)), record["url"]):
        raise ValueError("Unexpected release URL")
    for field in ("authors", "reviewer", "license", "redistribution_terms", "justification"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            raise ValueError("Missing approval or provenance: " + field)
    if (record.get("fixture") or record["outcome"] != "tested"
            or record["redistribution_approved"] is not True
            or not isinstance(record["patch_authors"], list)
            or not re.fullmatch(r"[a-zA-Z0-9._/:+-]+@sha256:[0-9a-f]{64}", record["builder"])
            or not all(re.fullmatch("[a-f0-9]{64}", record[k]) for k in ("source_sha256", "sha256"))
            or record["checked"]["outcome"] != "gap" or not same(record, record["checked"])):
        raise ValueError("Incomplete or unapproved release")


def unique_asset(record, previous):
    from lookup import same
    for asset in previous:
        if same(asset, record) or asset["url"] == record["url"]:
            raise ValueError("Existing asset or pin must not be replaced")


def verify_download(record):
    import subprocess
    import tempfile
    # Deliberately omit API authentication. The asset must be publicly readable.
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / asset_name(record)
        subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "180",
                        "--output", str(archive), record["url"]], check=True)
        if sha256(archive) != record["sha256"] or archive.stat().st_size != record["bytes"]:
            raise ValueError("Public bytes do not match the reviewed archive")


def verify_append(data, base):
    if data["assets"][:len(base)] != base:
        raise ValueError("Existing releases are immutable")
    for i, record in enumerate(data["assets"]):
        check_release(record)
        if record["status"] != "published":
            raise ValueError("Only published entries belong in releases.json")
        unique_asset(record, data["assets"][:i])
        if i >= len(base):
            verify_download(record)


def main():
    import argparse
    from lookup import releases, validate
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("base", type=Path, help="Base branch releases.json")
    commands.add_parser("record").add_argument("receipt", type=Path)
    command = commands.add_parser("prepare")
    command.add_argument("manifest", type=Path)
    command.add_argument("stage", type=Path)
    command.add_argument("repository")
    command.add_argument("directory", type=Path, help="A new directory for the reviewed asset")
    args = parser.parse_args()
    data = releases()
    if args.command == "verify":
        verify_append(data, releases(args.base)["assets"])
        return
    if args.command == "record":
        # Consume exactly the verified publication receipt, with no mutable
        # manifest or staging directory in the indexing step.
        record = json.loads(args.receipt.read_text())
        updated = dict(schema=1, assets=[*data["assets"], record])
        verify_append(updated, data["assets"])
        pending = Path("releases.json.new")
        with pending.open("x") as stream:
            json.dump(updated, stream, indent=2)
            stream.write("\n")
        pending.replace("releases.json")
        return
    reviewed = json.loads(args.manifest.read_text())
    evidence = json.loads((args.stage / "build.json").read_text())
    validate(evidence)
    for key in ("package", "version", "source", "revision", "source_url", "source_sha256",
                "authors", "license", "patch_authors", "builder", "redistribution_approved",
                "reviewer", "redistribution_terms", "justification", "os", "arch", "distro",
                "r_patch", "bioc"):
        if reviewed[key] != evidence[key]:
            raise ValueError(f"Review and stage disagree on {key}")
    record = candidate(args.stage, args.repository, args.directory)
    check_release(record)
    unique_asset(record, data["assets"])
    (args.directory / "verified.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record))


if __name__ == "__main__":
    main()

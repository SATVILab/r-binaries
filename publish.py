"""Promote a reviewed artifact. Never run or extract a package in this job."""
import argparse
import json
import re
import subprocess
from pathlib import Path

from lookup import releases
from promotion import asset_name, check_release, unique_asset, verify_download
from stage import sha256


def choose_tag(record, existing):
    """Append to a mutable release, or allocate a fresh identity."""
    base = record["package"] + "-" + record["version"]
    tag = base
    i = 1
    while tag in existing:
        release = existing[tag]
        if release.get("draft") or any(a["name"] == asset_name(record) for a in release["assets"]):
            raise ValueError("Existing draft or asset requires review")
        if release.get("immutable") is False:
            break
        i += 1
        tag = f"{base}-r{i}"
    return tag


def github(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def upload(directory, repository, approved, prior):
    # This function is called only by the protected publisher. No shell
    # commands, paths, owners or target repos are taken from issue text.
    record = json.loads((directory / "verified.json").read_text())
    check_release(record)
    name = asset_name(record)
    archive = directory / name
    url = f"https://github.com/{repository}/releases/download/"
    if (record["status"] != "verified" or not record["url"].startswith(url)
            or record["sha256"] != approved or archive.is_symlink()
            or sha256(archive) != approved or archive.stat().st_size != record["bytes"]):
        raise ValueError("Wrong repository, receipt or approved binary")
    unique_asset(record, prior)
    if github(f"repos/{repository}")["visibility"] != "public":
        raise ValueError("Public repository required")
    pages = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp",
                                               f"repos/{repository}/releases?per_page=100"]))
    existing = {item["tag_name"]: item for page in pages for item in page}
    tag = choose_tag(record, existing)
    record["url"] = url + tag + "/" + name
    unique_asset(record, prior)
    if tag in existing:
        command = ["upload", tag, str(archive)]  # No --clobber.
    else:
        command = ["create", tag, str(archive), "--latest=false", "--notes",
                   f'{record["authors"]}\n{record["license"]}\n{record["source_url"]}\n'
                   f'{record["redistribution_terms"]}']
    subprocess.run(["gh", "release", *command, "--repo", repository], check=True)
    verify_download(record)
    return dict(record, status="published")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("repository")
    parser.add_argument("sha256")
    args = parser.parse_args()
    receipt = upload(args.directory, args.repository, args.sha256, releases()["assets"])
    with Path("receipt.json").open("x") as output:
        json.dump(receipt, output, indent=2)
        output.write("\n")

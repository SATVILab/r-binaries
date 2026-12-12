"""Promote a reviewed artifact. Never run or extract a package in this job."""
import argparse
import json
import subprocess
import tempfile
import shutil
from pathlib import Path
from urllib.parse import quote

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


def release_notes(record):
    """Render just the public provenance from a verified promotion receipt."""
    target = "Bioconductor " + record["bioc"] if record["bioc"] else "plain R"
    source = quote(record["source_url"], safe=":/%+@=,;&")
    credits = [
        "Authors: " + record["authors"],
        "Patch authors: " + (", ".join(record["patch_authors"]) or "None recorded"),
        "Licence: " + record["license"],
        "Redistribution terms: " + record["redistribution_terms"],
    ]
    # Keep free-form attribution and notices literal, including multiline text.
    block = "\n".join("    " + line for value in credits for line in value.splitlines())
    return (
        f'## {record["package"]} {record["version"]} for R {record["r_patch"]} ({target})\n\n'
        f'- Platform: {record["os"]} {record["distro"]} {record["arch"]}\n'
        f'- Binary: `{asset_name(record)}` ({record["bytes"]} bytes)\n'
        f'- Binary SHA-256: `{record["sha256"]}`\n'
        f'- Original source: `{record["source"]}` <{source}>\n'
        f'- Source revision: `{record["revision"]}`\n'
        f'- Source SHA-256: `{record["source_sha256"]}`\n\n'
        f'{block}\n'
    )


def corresponding_source(directory, record):
    """Require the reviewed bundle for AGPL builds. Never unpack in a write job."""
    if record["license"] != "AGPL-3.0-only":
        return {}
    upstream = directory / "source.tar.gz"
    bundle = directory / "corresponding-source.tar.gz"
    digest = directory / "corresponding-source.sha256"
    if any(p.is_symlink() or not p.is_file() for p in (upstream, bundle, digest)):
        raise ValueError("Missing corresponding source")
    if (sha256(upstream) != record["source_sha256"] or
            digest.read_text().split()[:1] != [sha256(bundle)]):
        raise ValueError("Corresponding source checksum mismatch")
    stem = asset_name(record).removesuffix(".tar.gz")
    return {stem + "-source.tar.gz": bundle,
            stem + "-AGPL-3.0.txt": Path(__file__).with_name("AGPL-3.0.txt")}


def verify_supplements(url, files):
    with tempfile.TemporaryDirectory() as tmp:
        for name, path in files.items():
            target = Path(tmp) / name
            subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "300",
                            "--output", str(target), url.rsplit("/", 1)[0] + "/" + name],
                           check=True)
            if sha256(target) != sha256(path):
                raise ValueError("Public source or licence differs from the reviewed file")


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
    notes = release_notes(record)
    files = corresponding_source(directory, record)
    if files:
        notes += "\nCorresponding source, build instructions and licence\n\n"
        for filename, path in files.items():
            notes += f"- [{filename}]({url}{tag}/{filename}) SHA-256 `{sha256(path)}`\n"
    # gh uses the basename on disk. Prepare target-specific filenames in
    # a clean location so additional targets cannot replace earlier files.
    extra = []
    if files:
        out = directory / "supplements"
        out.mkdir()
        for filename, path in files.items():
            target = out / filename
            shutil.copyfile(path, target)
            extra.append(str(target))
        if any(a["name"] in files for a in existing.get(tag, {}).get("assets", [])):
            raise ValueError("Existing source asset requires review")
    if tag in existing:
        # No --clobber. Confirm public bytes before adding their provenance.
        if extra:
            subprocess.run(["gh", "release", "upload", tag, *extra, "--repo", repository],
                           check=True)
            verify_supplements(record["url"], files)
        subprocess.run(["gh", "release", "upload", tag, str(archive), "--repo", repository],
                       check=True)
        verify_download(record)
        previous = existing[tag]
        path = f'repos/{repository}/releases/{previous["id"]}'
        current = github(path)
        if (current["tag_name"] != tag or current.get("immutable") is not False
                or current["draft"] or current["body"] != previous["body"]):
            raise ValueError("Release changed during upload. Review notes before indexing.")
        body = current["body"] or ""
        updated = body + ("\n\n" if body else "") + notes
        subprocess.run(["gh", "api", path, "-X", "PATCH", "--input", "-", "--silent"],
                       input=json.dumps({"body": updated}), text=True, check=True)
    else:
        subprocess.run(["gh", "release", "create", tag, *extra, str(archive), "--latest=false",
                        "--notes-file", "-", "--repo", repository],
                       input=notes, text=True, check=True)
        verify_supplements(record["url"], files)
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

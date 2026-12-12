"""Inventory compiled HEAD pins and join exact historical install observations."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from catalogue import DISTRO
from pins import HOSTS, get

RUN = "https://github.com/SATVILab/devcontainers/actions/runs/48980338233"
JOBS = {"L3": (150651466123, 303), "L7": (150651465759, 347)}
PAK = "https://r-lib.github.io/p/pak/stable/source/linux-gnu/x86_64"
EVIDENCE = Path("compiled-observed.json")
PINS = Path("compiled.csv")


def github(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def discover():
    # Keep existing labels by repo/path, even when HEAD moves.
    paths = {}
    for line in Path("pins.tsv").read_text().splitlines():
        label, url = line.split()
        repo, _, path = url.split("/SATVILab/")[1].split("/", 2)
        paths[repo, path] = label
    result = {}
    for repo in sorted({key[0] for key in paths}):
        base = f"repos/SATVILab/{repo}"
        commit = github(f"{base}/commits/HEAD")["sha"]
        tree = github(f"{base}/git/trees/{commit}?recursive=1")
        if tree["truncated"]:
            raise ValueError("Incomplete Git tree")
        for entry in tree["tree"]:
            path = entry["path"]
            if entry["type"] == "blob" and path.split("/")[-1] == "renv.lock":
                label = paths.get((repo, path), f"extra-{len(result)+1}")
                result[label] = f"https://raw.githubusercontent.com/SATVILab/{repo}/{commit}/{path}"
    if not set(paths.values()) <= result.keys():
        raise ValueError("Historical path moved. Review before transferring evidence.")
    return dict(sorted(result.items()))


def identity(record):
    source = record["Source"]
    repository = record.get("Repository", "")
    if source == "GitHub":
        sha = record["RemoteSha"]
        if not re.fullmatch("[0-9a-f]{40}", sha) or record.get("RemoteSubdir"):
            raise ValueError(f"Review Git pin for {record['Package']}")
        return f'{record["RemoteUsername"]}/{record["RemoteRepo"]}@{sha}', sha
    if source == "Bioconductor":
        return source, record.get("git_last_commit", record["Version"])
    if source == "Repository":
        if (repository in {"CRAN", "PPM", "RSPM"} or
                repository.startswith(("https://p3m.dev/cran/", "https://packagemanager.posit.co/cran/"))):
            return "CRAN", record["Version"]
        return repository, record["Version"]
    raise ValueError(f"Review origin for {record['Package']}")


def native(record):
    if record.get("NeedsCompilation") == "yes":
        return "declared"
    if "NeedsCompilation" not in record and record.get("LinkingTo"):
        return "LinkingTo only"


def observations(text, expected):
    if "policy exact phase cold" not in text or "SCOPE: archive-cran-pak" not in text:
        raise ValueError("Unexpected benchmark mode")
    lines = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", text)
    pattern = (r"✔\s+([\w.]+)\s+([\d.-]+)\s+\[(built from source|installed binary)"
               r"(?: in ([0-9.]+)(m|s|ms))?\]")
    result = {}
    for name, version, method, value, unit in re.findall(pattern, lines):
        if name in result:
            raise ValueError(f"Duplicate install for {name}")
        seconds = round(float(value) * {"m": 60, "s": 1, "ms": .001}[unit], 3) if value else None
        result[name] = (version, "source" if method.startswith("built") else "binary", seconds)
    if len(result) != expected:
        raise ValueError("Incomplete install log")
    return result


def load_locks(urls):
    locks = {}
    for label, url in urls.items():
        raw, status = get(url)
        if status != 200:
            raise ValueError(f"Lock {label} unavailable ({status})")
        data = json.loads(raw)
        r = data["R"]["Version"]
        bioc = data["Bioconductor"]["Version"]
        pkgs = data["Packages"]
        marker = pkgs.get("BiocVersion", {}).get("Version", "")
        compatible = HOSTS.get(r) == bioc and marker.startswith(bioc + ".")
        locks[label] = dict(url=url, sha256=hashlib.sha256(raw).hexdigest(), r_patch=r,
                            bioc=bioc, marker=marker, compatible=compatible, records=pkgs)
    return locks


def extract(locks, directory):
    # Keep just observations tied to a checked historical lock, never raw logs.
    historical = json.loads(Path("pins.json").read_text())["locks"]
    results = {}
    for label, (job, expected) in JOBS.items():
        lock = locks[label]
        if lock["sha256"] != historical[label]["sha256"]:
            raise ValueError("Use the original benchmark locks to extract historical observations")
        installs = observations((directory / f"{job}.log").read_text(), expected)
        binary, source = [], {}
        for name, (version, method, seconds) in sorted(installs.items()):
            record = lock["records"][name]
            if record["Version"] != version:
                raise ValueError(f"Version deviation for {name}")
            if native(record):
                if method == "binary":
                    binary.append(name)
                else:
                    source[name] = seconds
        results[label] = dict(job=job, sha256=lock["sha256"], binary=binary, source=source)
    EVIDENCE.write_text(json.dumps(results, indent=2) + "\n")


def inventory(locks, evidence):
    rows = {}
    for label, lock in locks.items():
        if not lock["compatible"]:
            continue
        obs = evidence.get(label, {})
        if obs and lock["sha256"] != obs["sha256"]:
            obs = {}
        for name, record in lock["records"].items():
            proof = native(record)
            if not proof:
                continue
            source, revision = identity(record)
            key = (lock["r_patch"], lock["bioc"], name, record["Version"], source, revision)
            row = rows.setdefault(key, dict(package=name, version=record["Version"], source=source,
                revision=revision, r_patch=lock["r_patch"], bioc=lock["bioc"], os="linux",
                distro=DISTRO[lock["bioc"]], arch="x86_64", native=proof, locks=[],
                license=record.get("License", "review"), method="unmeasured", seconds=None, job=""))
            if row["license"] != record.get("License", "review"):
                raise ValueError(f"Conflicting licence for {key}")
            row["locks"].append(label)
            if name in obs.get("source", {}):
                row.update(method="source", seconds=obs["source"][name], job=obs["job"])
            elif name in obs.get("binary", []):
                row.update(method="binary", job=obs["job"])
    data = [rows[k] for k in sorted(rows)]
    for row in data:
        row["locks"] = " ".join(row["locks"])
    return data


def write_csv(rows):
    with PINS.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", action="store_true", help="Discover all renv.lock paths via gh")
    parser.add_argument("--logs", type=Path, help="Refresh retained observations from archived job logs")
    parser.add_argument("--probe", action="store_true", help="Check upstream for measured source builds")
    args = parser.parse_args()
    paths = Path("compiled-locks.tsv")
    urls = discover() if args.head else dict(line.split() for line in paths.read_text().splitlines())
    locks = load_locks(urls)
    if args.logs:
        extract(locks, args.logs)
    rows = inventory(locks, json.loads(EVIDENCE.read_text()))
    if args.head:
        paths.write_text("".join(f"{k}\t{v}\n" for k, v in urls.items()))
    write_csv(rows)
    if args.probe:
        from compiled_probe import probe
        probe(rows)


if __name__ == "__main__":
    main()

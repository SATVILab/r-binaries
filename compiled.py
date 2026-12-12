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


def assessment(record):
    if record["source"] == PAK:
        return "r-lib channel review"
    if record.get("ppm"):
        archive = record["ppm"][-1]
        built = archive.get("metadata", {}).get("Built", "")
        if archive.get("issue") or archive["status"] != 200:
            return "Review archive" if record["outcome"] != "unknown" else "Unavailable"
        if re.match(r"R \d+\.\d+\.\d+; x86_64-[^;]*linux-gnu;", built):
            return f"[PPM {built.split(';')[0]}]({archive['url']})"
        if not built and record["outcome"] == "gap":
            return "Source only at PPM"
    if record.get("candidates"):
        return "Verify index hit"
    if record["outcome"] == "gap":
        if "@" in record["source"]:
            return "Git pin absent from indexes"
        return "Gap on checked paths"
    return {"unknown": "Unavailable", "review": "Verify provenance",
            "indexed": "Review binary", "published": "Published"}[record["outcome"]]


def report(locks, rows, evidence):
    from lookup import same
    measured = [r for r in rows if r["method"] == "source"]
    methods = Counter(r["method"] for r in rows)
    ppm = sum(assessment(result).startswith("[PPM ") for result in evidence["records"])
    n = sum(len(r["locks"].split()) for r in rows)
    lines = ["# Compiled dependencies in the project lockfiles", "",
             f"{n} occurrences yield **{len(rows)} distinct targets**. The exact cold jobs recorded "
             f"{methods['binary']} binary installations and {len(measured)} source installations in this set. "
             f"{methods['unmeasured']} targets lack a successful install observation. "
             "A source installation alone does not prove native compilation or a missing upstream binary.", "",
             "[All exact targets](compiled.csv) · [Archive evidence](compiled-upstream.json) · "
             "[Job observations](compiled-observed.json) · [Immutable locks](compiled-locks.tsv)", "",
             "## Lock coverage", "",
             "| Lock | Profile | R | Bioc declared / marker | Platform | Native signals / records |",
             "|---|---|---|---|---|---:|"]
    for label, lock in locks.items():
        records = lock["records"]
        name = lock["url"].split("/")[-2] if "/.devcontainer/" in lock["url"] else "Comp24StimGate"
        distro = DISTRO[lock["bioc"]] + " x86_64" if lock["compatible"] else "**Review, excluded**"
        count = str(sum(bool(native(r)) for r in records.values())) if lock["compatible"] else "unknown"
        lines.append(f'| {label} | [{name}]({lock["url"]}) | {lock["r_patch"]} | '
                     f'{lock["bioc"]} / {lock["marker"]} | {distro} | {count} / {len(records)} |')
    lines.extend(["", "The ACS report (L6) declares 3.15 but pins BiocVersion 3.16.0. "
                  "Its package records lack compilation flags. Resolve the release conflict before choosing an image. "
                  "No lock was edited.", "",
                  "## Measured source installs", "",
                  f'Archive check at {evidence["checked"]}. Only these measured targets were queried. '
                  "Check the linked observations for HTTP status, metadata, digests and exact endpoints. "
                  f"The {ppm} PPM links point to Posit archives with matching package versions and Linux architecture. "
                  "Their R patch may differ from the requested patch. Verify the ABI and load the exact package before relying on it. "
                  "Unavailable means at least one relevant index could not be read. "
                  "Review includes missing archive identity, release or Git evidence. No row grants approval to publish.", ""])
    for label, (job, _) in JOBS.items():
        candidates = [r for r in measured if r["job"] == job]
        lock = locks[label]
        lines.extend([f'### [{label} benchmark]({RUN}/job/{job})', "",
                      f'R {lock["r_patch"]}, Bioconductor {lock["bioc"]}, Ubuntu '
                      f'{DISTRO.get(lock["bioc"], "unresolved")} x86_64.', "",
                      "| Pin | Source | Locks | Build seconds | Licence from lock | Current evidence |",
                      "|---|---|---|---:|---|---|"])
        for row in sorted(candidates, key=lambda r: (-(r["seconds"] or 0), r["package"])):
            record, = [candidate for candidate in evidence["records"] if same(row, candidate)]
            name = f'{row["package"]} {row["version"]}'
            source = row["source"]
            if "@" in source:
                repo, sha = source.split("@")
                source = f"[{repo}@{sha[:8]}](https://github.com/{repo}/tree/{sha})"
            if source == PAK:
                source = "r-lib (exception)"
            if row["native"] == "LinkingTo only":
                name += " †"
            license = row["license"].replace("|", "\\|")
            seconds = f'{row["seconds"]:g}' if row["seconds"] is not None else "unknown"
            lines.append(f'| {name} | {source} | {row["locks"]} | {seconds} | {license} | {assessment(record)} |')
        lines.append("")
    lines.extend(["## Interpretation and reproduction", "",
                  "The [historical run](" + RUN + ") used the archive-cran-pak scope and exact cold policy. "
                  "L3 installed 303 packages but failed two project packages. L7 installed 347. "
                  "The table uses only logged successes with an identical lock SHA256. "
                  "Multiple lock IDs indicate potential reuse. Each duration comes from one job. "
                  "Times use the rounded installer output converted to seconds. Parallel times overlap.", "",
                  "The [benchmark script](https://github.com/SATVILab/devcontainers/blob/"
                  "79518275edbcf434982885df4dbc012ffb9a161e/benchmark/archive.R) "
                  "explicitly substituted archived CRAN source for the retired pak 0.8.0 binary. "
                  "The table keeps the original r-lib pin visible. Do not infer source equivalence.", "",
                  "A dagger marks likely native code inferred from LinkingTo when NeedsCompilation is absent. "
                  "All other selected records declare NeedsCompilation yes. Entries without either signal may also "
                  "contain native code. The CSV deduplicates by origin, package version, source revision, R patch and "
                  "Bioconductor release on the listed Linux x86_64 images. Standard CRAN aliases share one origin. "
                  "Git pins use the full commit, including forks. Arbitrary repository URLs remain distinct.", "",
                  "The [private CytoML 2.18.3 trial](https://github.com/SATVILab/r-binaries/actions/runs/49002419442/job/150722259430) "
                  "passed cold and warm offline replay of 24 counts. Its candidate remains unapproved. "
                  "See the separate [scamp and igraph trial](https://github.com/SATVILab/r-binaries/pull/11) "
                  "for installation tests beyond this read-only inspection. "
                  "Review licensing, provenance and scientific evidence separately for every target.", "",
                  "Run `python3 compiled.py` for the frozen lock snapshot. Use `--head` with authenticated gh to enumerate "
                  "every project renv.lock, or `--probe` to refresh the upstream metadata. "
                  "To re-extract the observations, place plain job logs in a private directory as "
                  "`150651466123.log` and `150651465759.log` and pass `--logs DIRECTORY` with the original locks. "
                  "The read-only workflow never extracts package trees, runs their code or restores a project."])
    return "\n".join(lines) + "\n"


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
    data = json.loads(Path("compiled-upstream.json").read_text())
    Path("COMPILED.md").write_text(report(locks, rows, data))


if __name__ == "__main__":
    main()

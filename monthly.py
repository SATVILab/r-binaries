"""Propose missing exact builds only for explicitly listed release targets."""
import csv
import json
import operator
import re
import subprocess
import sys

from catalogue import index
from lookup import check, validate


def number(version):
    return tuple(map(int, re.split("[.-]", version)))


def compatible(depends, r):
    ops = {"<": operator.lt, "<=": operator.le, "==": operator.eq,
           ">=": operator.ge, ">": operator.gt}
    for dep in depends.split(","):
        if not re.match(r"^\s*R\b", dep) or dep.strip() == "R":
            continue
        match = re.fullmatch(r"\s*R\s*\((<=?|>=?|==)\s*([\d.]+)\)\s*", dep)
        if not match or not ops[match[1]](number(r), number(match[2])):
            return False
    return True


def latest(row):
    validate(dict(row, version="1.0"))
    if row["source"] != "Bioconductor":
        raise ValueError("Keep-latest currently tracks stable Bioconductor releases only")
    url = f"https://bioconductor.org/packages/{row['bioc']}/bioc/src/contrib"
    db = index(url)
    if db is None:
        return dict(row, outcome="unknown", provider=url)
    versions = [v for (p, v), entry in db.items() if p == row["package"]
                and re.fullmatch(r"\d+\.\d+\.\d+", v) and number(v)[1] % 2 == 0
                and compatible(entry.get("Depends", ""), row["r_patch"])]
    if not versions:
        return dict(row, outcome="review", provider=url)
    return check(dict(row, version=max(versions, key=number)))


def propose(row, result):
    if result["outcome"] != "gap":
        return
    title = ("Review {package} {version} R {r_patch} Bioc {bioc} "
             "{os}-{distro}-{arch}").format(**result)
    found = subprocess.check_output(["gh", "issue", "list", "--state", "all",
                                     "--search", f'"{title}" in:title', "--json", "title"])
    if any(issue["title"] == title for issue in json.loads(found)):
        return
    body = (f'Monthly review only. [Build evidence]({row["benchmark"]})\n\n{row["reuse"]}\n\n'
            'Check source, dependencies, licence, benchmark and target before selecting a build. '
            'This request grants no redistribution or publication rights.\n\n'
            '~~~json\n' + json.dumps(result, indent=2) + '\n~~~')
    subprocess.run(["gh", "issue", "create", "--title", title, "--body", body], check=True)


if __name__ == "__main__":
    with open("keep-latest.csv") as stream:
        for item in csv.DictReader(stream):
            evidence = latest(item)
            print(json.dumps(evidence), flush=True)
            if sys.argv[1:] == ["--issues"]:
                propose(item, evidence)

"""Read-only live check restricted to observed native source builds."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from catalogue import index
from compiled import PAK
from lookup import TARGET, check, ppm, upstream, validate


def providers_for(pin):
    if pin["source"] == PAK:
        return [PAK + "/src/contrib"]
    validate(pin)
    return upstream(pin, pin["r_patch"].rsplit(".", 1)[0])


def observe(pin, indexes):
    request = {k: pin[k] for k in TARGET}
    if pin["source"] == PAK:
        url, = providers_for(pin)
        records = indexes[url]
        versions = None if records is None else sorted(v for p, v in records if p == "pak")
        return dict(request, outcome="review" if versions is not None else "unknown",
                    reason="Dedicated pak channel. Check platform and bundled dependencies.",
                    evidence={url: versions})
    record = check(request, fetch=indexes.__getitem__)
    if request["source"] == "CRAN" and "ppm" not in record and record["outcome"] != "published":
        # An unverified name hit elsewhere should not hide a PPM archive.
        record["ppm_status"], record["ppm"] = ppm(request)
    return record


def probe(rows):
    selected = [row for row in rows if row["method"] == "source"]
    urls = sorted(set(url for pin in selected for url in providers_for(pin)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        indexes = dict(zip(urls, pool.map(index, urls)))
        results = list(pool.map(lambda row: observe(row, indexes), selected))
    result = dict(checked=datetime.now(timezone.utc).isoformat(), records=results)
    Path("compiled-upstream.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Checked", result["checked"])
    for record in results:
        print("Observation", json.dumps(record))

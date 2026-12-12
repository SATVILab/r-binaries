#!/usr/bin/env bash
set -euo pipefail
image=$1
cd trial
if [[ ! -f request.json && ! -f igraph_2.2.1.tar.gz ]]; then
    echo 'No confirmed build gap or selected upstream archive. See report.json.'
    exit 0
fi
echo "$(jq -r .lock.sha256 report.json)  renv.lock" > lock.sha256
sha256sum -c lock.sha256
# Use the same closure, snapshot selection and checks as the exact FlowJo trial.
curl -qfsSL --retry 3 https://raw.githubusercontent.com/SATVILab/devcontainers/680e0500055577e223fd6c29328701837a0b26b0/cytometry/restore.R -o restore.R
echo '1fb80e68a0ece1a419625d881ce1032c22d78171ef9a0b4f1f32ed49118c9cb1  restore.R' | sha256sum -c -
sed -i '
  s/^pkgs <- "CytoML"$/pkgs <- c("BiocVersion", "BiocManager", if (file.exists("request.json")) "scamp", if (file.exists("igraph_2.2.1.tar.gz")) "igraph")/
  /^stopifnot(all(c("flowCore"/c\pkgs <- setdiff(pkgs, c("scamp", "igraph"))
' restore.R
grep -Fq 'pkgs <- setdiff(pkgs, c("scamp", "igraph"))' restore.R
# Reuse the checksum-pinned renv, cli and planner bootstrap.
sed -n '/^cran() {/,/^R CMD INSTALL -l \/opt\/tools planner.tar.gz$/p' ../stimgate/build-deps.sh > tools.sh
grep -Fq 'R CMD INSTALL -l /opt/tools planner.tar.gz' tools.sh
mkdir tools cache
run() {
    docker run --rm -i --platform linux/amd64 -v "$PWD:/tmp/restore" -w /tmp/restore \
      -v "$PWD/tools:/opt/tools" -v "$PWD/..:/repo:ro" \
      -e R_LIBS_USER=/opt/tools -e RENV_PATHS_CACHE=/tmp/restore/cache \
      -e RENV_PATHS_ROOT=/tmp/state -e RENV_CONFIG_CONSENT=TRUE -e RENV_CONFIG_AUTOLOADER_ENABLED=FALSE \
      -e BIOCONDUCTOR_VERSION="$(jq -r .lock.bioc report.json)" \
      -e MAKEFLAGS=-j2 -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 \
      --entrypoint bash "$@" "$image" -euo pipefail
}
run <<'BUILD' 2>&1 | tee producer.log
ln -s "$PWD" /out
fetch() { curl -qfsSL --retry 3 "$1" -o "$2"; echo "$3  $2" | sha256sum -c -; }
source tools.sh
Rscript --vanilla restore.R
sha256sum -c lock.sha256
if [[ -f request.json ]]; then
    if ! command -v python3; then
        apt-get update
        apt-get install -y --no-install-recommends python3
    fi
    owner=$(stat -c "%u:%g" .)
    export R_LIBS_USER="$PWD/library:/opt/tools"
    cd /repo
    python3 - <<'PY'
import json
from pathlib import Path
import stage, promotion
work = Path("/tmp/restore")
r = json.loads((work / "request.json").read_text())
stage.build(r, work / "source.tar.gz", work / "stage", private_trial=True)
promotion.verify_binary(work / "stage" / r["path"], r)
print(json.dumps(r))
(work / "stage").chmod(0o755)
PY
    chown "$owner" /tmp/restore/stage
fi
BUILD
if [[ -f request.json ]]; then
    echo "$(jq -r .sha256 stage/build.json)  stage/src/contrib/scamp_0.5.0.tar.gz" | sha256sum -c -
fi
for phase in cold warm; do
    run --network none -e PHASE="$phase" <<'RUN' 2>&1 | tee "$phase.log"
mkdir /tmp/block
for bin in make cc c++ gcc g++ gfortran; do
    printf '%s\n' '#!/bin/sh' 'touch /tmp/compiled' 'exit 72' > /tmp/block/"$bin"
    chmod +x /tmp/block/"$bin"
done
export MAKE=/tmp/block/make PATH="/tmp/block:$PATH"
Rscript --vanilla /repo/historical/restore.R
test ! -e /tmp/compiled
sha256sum -c lock.sha256
RUN
    if [[ $phase == cold ]]; then
        [[ ! -f igraph_2.2.1.tar.gz ]] || mv igraph_2.2.1.tar.gz ../upstream-checked.tar.gz
        [[ ! -d stage ]] || mv stage ../checked-stage
    fi
done
[[ ! -d ../checked-stage ]] || mv ../checked-stage stage

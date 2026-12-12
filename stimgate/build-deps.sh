#!/usr/bin/env bash
# Adapted from SATVILab/devcontainers@680e050 cytometry/install.sh (3.20).
set -euo pipefail
export R_LIBS_USER=/opt/tools RENV_PATHS_ROOT=/tmp/state RENV_PATHS_CACHE=/opt/stimgate/cache
export RENV_CONFIG_CONSENT=TRUE RENVVV_PROVIDER_PROFILE=none
mkdir -p /opt/tools /tmp/restore /opt/stimgate/cache
ln -s /opt/stimgate /out
cd /tmp/restore
fetch() {
  curl -qfsSL --retry 3 "$1" -o "$2"
  echo "$3  $2" | sha256sum -c -
}
lock=3b9d7f58c1294f8454ca60f7eeb7d074d55dfa73b56ee5de20fbd741babf7ff1
fetch https://raw.githubusercontent.com/SATVILab/Comp24StimGate/3c8376fbd7abbc45b0d2cf5c6debb70652140952/renv.lock renv.lock "$lock"
cran() {
  local name=$1 version=$2 digest=$3
  local file="${name}_$version.tar.gz"
  local base=https://cloud.r-project.org/src/contrib
  curl -qfsSL --retry 3 "$base/$file" -o "$file" ||
    curl -qfsSL --retry 3 "$base/Archive/$name/$file" -o "$file"
  echo "$digest  $file" | sha256sum -c -
  R CMD INSTALL -l /opt/tools "$file"
}
cran renv 1.3.1 e16281908ddf0ed6f8f6f8ad3f2cc4788af6de04c1ab223517aa1cc9acb30731
cran cli 3.6.6 b2b58d6dd82f5798b335e39c00591686a01fd3e94399ef898e146173e36f18f9
# Use upstream's planner version for restore.R, then install the newer
# release consumer in the tooling library.
fetch https://github.com/MiguelRodo/renvvv/releases/download/v0.10.0/renvvv_0.10.0.tar.gz planner.tar.gz \
  f27286b9258af5e12fbedaf098424ef71b72a16a8871af94b7379e799cf8ce8d
R CMD INSTALL -l /opt/tools planner.tar.gz
Rscript --vanilla /src/restore.R
echo "$lock  renv.lock" | sha256sum -c -
cp renv.lock /opt/stimgate/
# Preserve absolute cache links and their targets in one tree.
cp -a library /opt/stimgate/library
ln -s /opt/stimgate/library/jsonlite /opt/tools/jsonlite
fetch https://codeload.github.com/MiguelRodo/renvvv/tar.gz/3898ae719b3d669ed3d8ed512eddade40c18a2ae consumer.tar.gz \
  44caccf1163cdc34ebbea4c5184914f2777a22ccab4075bb401469d499c0a5cb
R CMD INSTALL -l /opt/tools consumer.tar.gz
test -z "$(find /opt/stimgate -name CytoML -print -quit)"
du -sb /opt/stimgate/cache /opt/stimgate/library /opt/tools

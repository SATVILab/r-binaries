#!/usr/bin/env bash
# Run from the r-binaries checkout after staging. Never publish the candidate.
set -euo pipefail
# A private trial must remain explicitly unapproved. Only the release
# workflow supplies --approved and the exact builder image ID.
image=$(docker image inspect --format '{{.Id}}' stimgate-deps)
approved=false
if [[ $# -gt 0 ]]; then
  [[ $# == 2 && $1 == --approved && $2 == "$image" ]]
  approved=true
fi
jq -e --argjson approved "$approved" --arg builder "stimgate-deps@$image" '
  .package=="CytoML" and .version=="2.18.3" and .outcome=="tested" and
  .builder==$builder and .redistribution_approved==$approved and
  (if $approved then (has("private_trial") | not) else .private_trial==true end)
' output/stage/build.json
mkdir -p output/consumer
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/cache" "$work/fixture"
for file in manual.xml CytoTrol_CytoTrol_1.fcs; do
  curl -fsSL --retry 3 "https://raw.githubusercontent.com/RGLab/flowWorkspaceData/cb0c7218b7259df031ba570621f2f3dca030a494/inst/extdata/$file" -o "$work/fixture/$file"
done
for phase in cold warm; do
  mounts=()
  if [[ $phase == cold ]]; then
    mounts=(-v "$PWD/output/stage:/stage:ro")
    echo "$(jq -er .sha256 output/stage/build.json)  output/stage/src/contrib/CytoML_2.18.3.tar.gz" | sha256sum -c -
  fi
  # Each consumer gets its own empty library. Keep cache and reports owned
  # by the runner even on early failure, so the cleanup trap can remove them.
  mkdir "$work/$phase"
  docker run --rm --network none --platform linux/amd64 \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$work/$phase:/opt/cytometry" \
    -v "$PWD/stimgate/consumer.R:/consumer.R:ro" -v "$work/cache:/cache" \
    -v "$work/fixture:/fixture:ro" -v "$PWD/output/consumer:/out" "${mounts[@]}" \
    -e PHASE="$phase" -e RENV_PATHS_CACHE=/cache -e RENV_PATHS_ROOT=/tmp/consumer \
    -e R_LIBS_USER=/opt/cytometry/library:/opt/tools \
    -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e CYTOMETRY_FIXTURE=/fixture \
    --entrypoint bash "$image" -euc '
      echo "3b9d7f58c1294f8454ca60f7eeb7d074d55dfa73b56ee5de20fbd741babf7ff1  /opt/stimgate/renv.lock" | sha256sum -c -
      mkdir -p /opt/cytometry/library /tmp/block
      cd /opt/cytometry
      cp /opt/stimgate/{renv.lock,validate.R,reference.R} .
      for tool in make cc gcc c++ g++ clang clang++ gfortran; do
        printf "%s\n" "#!/bin/sh" "touch /tmp/attempted-build" "exit 71" > "/tmp/block/$tool"
        chmod +x "/tmp/block/$tool"
      done
      export MAKE=/tmp/block/make PATH="/tmp/block:$PATH"
      Rscript --vanilla /consumer.R
      test ! -e /tmp/attempted-build
      cmp /opt/stimgate/renv.lock renv.lock
      export R_LIBS_USER=/opt/cytometry/library CYTOMETRY_REPORT="/out/$PHASE-gates.csv"
      if [ "$PHASE" = warm ]; then export CYTOMETRY_REFERENCE=/out/cold-gates.csv; fi
      Rscript --vanilla reference.R
      du -sb /cache
    ' 2>&1 | tee "output/consumer/$phase.log"
done

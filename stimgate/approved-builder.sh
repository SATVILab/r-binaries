#!/usr/bin/env bash
# Review the recipe and pinned foundation before resolving the actual local
# image ID. Only the disposable, fully resolved manifest goes to stage.py.
set -euo pipefail
manifest=stimgate/approved-CytoML-2.18.3.json
jq -e --slurpfile original pins-CytoML-2.18.3.json '
  .redistribution_approved == true and .reviewer == "MiguelRodo" and
  (del(.builder_files, .builder, .reviewer, .redistribution_terms, .redistribution_approved)
   == ($original[0] | del(.builder, .reviewer, .redistribution_terms, .redistribution_approved))) and
  (.builder_files | keys == ["Dockerfile", "build-deps.sh", "build.sh"])
' "$manifest"
test "$(jq -er .builder "$manifest")" = "$(awk 'NR==1{print $2}' stimgate/Dockerfile)"
jq -r '.builder_files | to_entries[] | "\(.value)  stimgate/\(.key)"' "$manifest" | sha256sum -c -
if [[ ${1:-} == --check ]]; then exit 0; fi

python3 - <<'PY'
import json, stage
print(json.dumps(stage.confirmed_gap(json.load(open("stimgate/approved-CytoML-2.18.3.json")))))
PY
bash stimgate/build.sh
image=$(docker image inspect --format '{{.Id}}' stimgate-deps)
[[ $image =~ ^sha256:[0-9a-f]{64}$ ]]
docker run --rm --network none --entrypoint cat "$image" /opt/stimgate/packages.csv > output/dependencies.csv
compiler=$(docker run --rm --network none --entrypoint g++ "$image" --version)
jq --arg build "stimgate-deps@$image" --arg compiler "$compiler" --arg commit "$(git rev-parse HEAD)" '
  .builder_base = .builder | .builder = $build | .compiler = $compiler | .builder_commit = $commit
' "$manifest" > input/reviewed.json

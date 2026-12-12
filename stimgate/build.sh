#!/usr/bin/env bash
# Only the disposable input directory is sent to the daemon.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
revision=680e0500055577e223fd6c29328701837a0b26b0
upstream="https://raw.githubusercontent.com/SATVILab/devcontainers/$revision/cytometry"
for path in restore.R validate.R replay/reference.R; do
  curl -qfsSL --retry 3 "$upstream/$path" -o "$context/$(basename "$path")"
done
cp "$here/Dockerfile" "$here/build-deps.sh" "$context/"
cd "$context"
echo '1fb80e68a0ece1a419625d881ce1032c22d78171ef9a0b4f1f32ed49118c9cb1  restore.R' | sha256sum -c -
echo 'fa1ebeb84c455240505b3658553a1ec3f6fca007ab411475dfa229c1f404d2d3  reference.R' | sha256sum -c -
# Loaded namespaces report their canonical directory. Verify that the
# actual location resolves to the library entry, including cache links.
echo '41cda5eaec60a866cf2d35761615067f93629d2d2a858e8f0dc500c117265646  validate.R' | sha256sum -c -
sed -i 's|identical(location, file.path("/opt/cytometry/library", pkg))|identical(normalizePath(location, mustWork = TRUE), normalizePath(file.path("/opt/cytometry/library", pkg), mustWork = TRUE))|' validate.R
# Keep the upstream dependency and snapshot checks. Drop ONLY the root
# before planning. Include the release marker and the exact BiocManager
# pin required in the target library by renv::restore() offline.
# shellcheck disable=SC2016  # R field expressions are literal.
sed -i '/^lib <- "\/tmp\/restore\/library"$/i\
stopifnot(length(pkgs) == 73L, records$CytoML$Version == "2.18.3", records$CytoML$git_last_commit == "fee1f6f")\
pkgs <- union(setdiff(pkgs, "CytoML"), c("BiocVersion", "BiocManager"))' restore.R
grep -Fxq 'pkgs <- union(setdiff(pkgs, "CytoML"), c("BiocVersion", "BiocManager"))' restore.R
docker build --platform linux/amd64 --progress=plain --tag stimgate-deps:latest --iidfile "$context/image.id" .
test "$(docker image inspect --format '{{.Id}}' stimgate-deps)" = "$(cat image.id)"

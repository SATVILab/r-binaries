# Request, stage and publish one Linux binary

## CytoML publication status

SATVILab/r-binaries is public. The [catalogue](releases.json) contains the verified CytoML receipt.
Public distribution is authorised for CytoML 2.18.3 on R 4.4.2,
Bioconductor 3.20 and Ubuntu noble x86_64. Use the [reviewed build](stimgate/approved-CytoML-2.18.3.json).
The original request is retained unchanged. Run the workflow with upload disabled
for a diagnostic build. For the approved target, enable upload to retain the
verified binary, corresponding source and notices together.

RProtoBufLib 2.18.0 declares BSD_3_clause. Its accompanying agreement names
Cytolib in Exhibit A. The exact cytolib 2.18.2 source declares AGPL-3.0-only
after the [upstream licence change](https://github.com/RGLab/cytolib/commit/80822f4ab3e2e86c7d65ab326cfb93e5708f6159).
Preserve both original notices and the protocol sources. Exclude the prebuilt
dependency shared library. Reassess any change to these source archives.

The maintainer explicitly approved a [single-target publication](https://github.com/SATVILab/r-binaries/actions/runs/49013013307)
for the [tested build](https://github.com/SATVILab/r-binaries/actions/runs/49012052121).
The one-time workflow was confined to a separate branch, the initial empty
archive, the specific stage run, exact commit and binary digest. Future
releases use the normal publisher.

- Configure an independent required reviewer for the protected
  `approved-binary-publication` environment. Review the new build and digest
  there before publishing.

Other organisations should keep these scripts, workflows, inventories and
catalogue in their own public asset repository and obtain their own approvals.

## Triage a measured restore

Use Python 3.10+ and curl. Run `python3 lookup.py CytoML` to search the saved survey and release index. Request rows carry the survey outcome and provider. Pass `--stage PATH` to include a staged build or verified candidate. A live check takes just one version, origin, R patch, Bioconductor release (or `plain`) and Linux x86_64 distribution.

```sh
python3 lookup.py CytoML --target 2.18.3 Bioconductor 4.4.2 3.20 noble
python3 lookup.py igraph --target 2.2.1 CRAN 4.4.2 3.20 noble
python3 lookup.py faust --target 0.5.5 RGLab/faust@f900614e98b3fb39c55c9b4f47f632cba4a9bd20 4.4.2 3.20 noble
```

[Measured StimGate run](https://github.com/SATVILab/devcontainers/actions/runs/48980338233/job/150651465759) and [live archive checks](https://github.com/SATVILab/r-binaries/actions/runs/48992409626/job/150689761824) for the one L7 project lock follow. Each new uncached image rebuild can pay the listed cost. Cached restores do not justify an extra copy.

| Pin | Source build | Decision |
|---|---:|---|
| igraph 2.2.1 | 3.2 min | Reuse the [5,845,419-byte Posit archive](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/igraph/igraph_2.2.1.tar.gz) first. Built with R 4.4.0 for Linux x86_64. [Tested on R 4.4.2](HISTORICAL.md). |
| RGLab/faust 0.5.5 at f900614 | 1.5 min | RGLab index unavailable. SATVI lists 0.6.0. Neither a confirmed gap nor an exact Git match. |
| CytoML 2.18.3 | 1.1 min | Confirmed gap with source. The [approved target](stimgate/approved-CytoML-2.18.3.json) is now published. |

Run `python3 triage.py` to refresh from the immutable lock. An indexed binary is a candidate for testing. Prefer the original provider, including your R-universe registry when its release, Git identity and ABI match. `unknown` means an index failed, `review` means unresolved evidence, and `gap` requires actual absence on the checked paths. The stage command repeats discovery and stops for anything except a confirmed gap. An inventory match alone never approves redistribution.

Use the **Request one exact binary** issue form. Attach the output, public performance evidence and expected reuse. A maintainer selects one target via the reviewed manifest. If absent from `demand.csv` and `current.csv`, append one row to `current.csv` with all three platform columns populated. Use an empty Bioconductor cell for a plain target. Regenerate with `python3 catalogue.py`. Existing broad survey rows do not schedule builds.

## Rehearse offline

On Linux x86_64 with R, a C compiler and make installed, run these from the repository root. Use a fresh directory each time.

```sh
python3 fixture.py /tmp/one-target
python3 -m unittest test_selection
```

`fixture.py` generates tinyindex with a compiled C routine, builds an archive, installs into a clean library and loads the namespace. Its local catalogue simulates a published release with a fictitious URL. The real publisher rejects fixtures. The [CI rehearsal](.github/workflows/release-test.yml) uses two digest-pinned Rocker images. It adds the second target to an immutable simulated release using a new tag, compares every field of the first receipt and checks the original file digest. It then exercises a disconnected image consumer with compilers disabled. A separate offline test runs a reviewed request through the actual stage, approval checks, simulated GitHub upload, public checksum check and index command. No publication credentials are used.

## Review and build

1. Copy the [manifest template](pins-CytoML-2.18.3.json). Verify the upstream URL, SHA256, package version, authors, licence, notices, corresponding-source obligations, modifications and patch authors. For Git use `owner/repository@<40 lowercase hex>`, the full hash as `revision`, and `https://codeload.github.com/owner/repository/tar.gz/<hash>`. For repositories use the exact version, source SHA256 or verified upstream commit. Record the reviewer and terms. Set `redistribution_approved` only after actual clearance. Obtain package-specific scientific review where needed.
2. Pin `builder` to `registry.example.org/team/builder@sha256:<64 lowercase hex>`. The image needs the exact R patch, BiocVersion for Bioconductor environments, matching Linux distribution, compiler, dependencies, Python 3.10+ and curl. Use a pinned official Bioconductor base for those targets. Source installation runs code, so use an isolated disposable builder with no secrets. Review the manifest in the asset repository's default branch.
3. Dispatch the read-only [stage workflow](.github/workflows/stage.yml) from the default branch. It runs `python3 stage.py reviewed.json source.tar.gz /out/stage`, checks the host, builds the package, stamps provenance on the installed copy, indexes it, reinstalls it and loads the namespace. `promotion.py prepare` checks the manifest against the resulting target, digest and archive metadata. It emits a `verified` artifact containing the proposed asset and `verified.json`.

```sh
gh workflow run stage.yml -R OWNER/REPO -f manifest=reviewed.json -f upload=true
gh run download STAGE_RUN_ID -R OWNER/REPO -n verified -D review
sha256sum review/*.tar.gz
```

Independently check the receipt, approval, upstream evidence, build log, digest, loaded namespace, dependencies and analysis results. Include required notices and corresponding source before making any item public. The binary DESCRIPTION retains upstream identity plus `X-Binary-Source`, `X-Binary-Revision` and `X-Binary-Source-SHA256`. No step edits the source or project lock.

## Publish only after separate authorisation

The asset repository must already be public. Restrict the `approved-binary-publication` GitHub environment to the protected default branch, require independent reviewers and disable self-review. The [publisher](.github/workflows/publish.yml) checks repository visibility, reviewer protection, run provenance and exact default-branch commit. If that commit has changed, restage. The write job receives the reviewed binary and receipt, verifies the separately entered SHA256, and never runs package code.

```sh
gh workflow run publish.yml -R OWNER/REPO -f run=STAGE_RUN_ID -f sha256=APPROVED_BINARY_SHA256
```

The first tag is `PACKAGE-VERSION`. Mutable releases can receive another target. An immutable release gets a successor such as `PACKAGE-VERSION-r2`. Existing URLs and digests stay fixed. Asset names encode OS, distribution, architecture, R patch and Bioconductor or plain R. No asset replacement is permitted. If upload succeeds but anonymous verification fails, stop and review the existing asset before attempting recovery. Never overwrite a published asset.

Each release gets a provenance section per target from the verified promotion receipt. It names the original source, archive URL, revision and source SHA-256 alongside the binary filename, size, SHA-256, R patch, Bioconductor release (or plain R), distribution and architecture. The section preserves upstream attribution, patch credits, licence and redistribution terms. Check these public fields before approval.

For a mutable release the publisher verifies the new download, then appends its section to the existing notes. It checks the release again before editing and stops if the notes or release state changed. Avoid editing a release while publication runs. If the notes update fails after upload, reconcile the existing asset and its notes before indexing. Immutable predecessors keep their original notes and assets.

After anonymous HTTPS download and byte-count and SHA256 verification, the publisher writes `receipt.json`. It derives a proposed `releases.json` solely by appending this receipt. In a fresh branch from the latest default branch, regenerate the diff using the same receipt and submit a PR. CI checks prior entries for exact equality and re-downloads additions anonymously.

```sh
gh run download PUBLISH_RUN_ID -R OWNER/REPO -n promotion -D /tmp/promotion
python3 promotion.py record /tmp/promotion/receipt.json
git diff -- releases.json
```

Only a merged index PR exposes the new pin to consumers of the default branch. Keep every prior asset and matching entry. No build workflow updates published pins automatically.

## Consumers and other organisations

See the [installation guide](README.md#check-for-a-compatible-build) for a compatible version of renvvv. Substitute your trusted owner and asset repository. Choose one install command after a compatible release appears.

```r
renvvv::renv3_github_release_binaries("CytoML", repo = "SATVILab/r-binaries")
renvvv::renv3_install_github_release_binary("CytoML@2.18.3", repo = "SATVILab/r-binaries")
renvvv::renv3_install_github_release_binary("CytoML@latest", repo = "SATVILab/r-binaries")
```

The owner publishes a root `releases.json` with `schema` 1 and an `assets` array at `https://raw.githubusercontent.com/OWNER/REPO/HEAD/releases.json`. Each entry is an approved receipt with the source pin and archive URL, source and binary SHA256, target tuple, licence, review, `status` set to `published` and one direct GitHub release asset URL. Standard R repositories still use their own PACKAGES indexes. For a one-off `renv::install(approved$url)`, independently verify the exact target, origin and bytes first. A direct URL bypasses the helper's checks.

For an organisation image, set `RENVVV_RELEASE_CATALOGUE` once to the trusted catalogue URL in the [image configuration](https://github.com/SATVILab/devcontainers/pull/30). Set `RENVVV_PROVIDER_PROFILE=custom` and `RENVVV_PROVIDER_URLS=https://YOUR-ORG.r-universe.dev` to select your registry. Leave the catalogue unset and select `none` to opt out of extras. Docker and Codespaces can share the image. Apptainer can reuse its prewarmed cache without a release token. Standard upstream providers remain available. The image helper tries original lockfile pins first. For remaining gaps it can warm compatible newer cache entries or ordinary provider binaries. Set `RENVVV_PREWARM_RELAXED=false` to disable the second pass. Inspect `report$exact` and `report$results` for deviations, source builds and failures. Git pins stay fixed. A manual `@latest` selects the highest approved compatible version, regardless of tag dates. It never changes a project lockfile.

The [monthly workflow](.github/workflows/monthly.yml) reads only [keep-latest.csv](keep-latest.csv). The first row selects stable CytoML for R 4.6.2, Bioconductor 3.24 and Ubuntu resolute x86_64. `python3 monthly.py` and manual dispatch are read-only. Only a scheduled confirmed gap can create an issue, with duplicate suppression. Source release and R requirements narrow the candidate. Verify the full dependency closure during review. No scheduled build, release, lock update or platform expansion occurs.

## Historical StimGate trial

The [trial](https://github.com/SATVILab/r-binaries/actions/runs/49002419442)
compiled CytoML 2.18.3 once in a disposable Bioconductor 3.20 environment.
Two disconnected consumers reproduced 24 FlowJo counts with compilers
blocked, first from the binary and then from cache. This tested a package
and its dependencies. The full StimGate project was outside this trial.

The [trial workflow](.github/workflows/stimgate.yml) runs only in private
repositories and is disabled here by its visibility check. The private
trial artifacts were removed. Build a fresh candidate using the reviewed
procedure above. Promotion rejects trial records.

## Corresponding source for AGPL-3.0-only builds

Review the linked code as well as the package. The verified artifact must
include the original `source.tar.gz`, a `corresponding-source.tar.gz` bundle
with the exact package, linked dependency sources, notices and build scripts,
and its `corresponding-source.sha256`. Inspect the bundle before approving the
deployment. The publisher checks both hashes without extracting the bundle,
includes a target-specific source archive and AGPL text alongside the binary,
and checks their anonymous downloads before indexing.

# SATVI R binaries

Look up exact versions in the [coverage table](COVERAGE.md) or [machine-readable catalogue](catalogue.json). Prefer the official Bioconductor repositories and existing R-universe builds. This repository stages missing binaries for review. **No additional public download endpoint or release is active.**

See the [maintainer walkthrough](RELEASES.md) for a one-target request, live lookup, offline test, protected publication and receipt-based indexing. The empty [release index](releases.json) is separate from the upstream survey.

## Quickstart

Use the R series, Bioconductor release and system dependencies appropriate to your lockfile. This example needs the provider and policy APIs in [renvvv #91](https://github.com/MiguelRodo/renvvv/issues/91) and [#92](https://github.com/MiguelRodo/renvvv/issues/92). Run the same R code natively or inside a [compatible image](https://github.com/SATVILab/devcontainers).

```r
Sys.setenv(RENVVV_PROVIDER_PROFILE = "custom",
           RENVVV_PROVIDER_URLS = "https://satvilab.r-universe.dev")
renvvv::renvvv_providers()$providers
result <- renvvv::renvvv_restore(binary_policy = "exact_or_newer", details = TRUE)
result$packages
```

This configuration adds `https://satvilab.r-universe.dev`. Development startup can accept newer compatible versions. Review all deviations, missing packages and failures. For an archival run use a clean library, the locked R and Bioconductor versions, and `renv::restore(prompt = FALSE)` or explicitly select `binary_policy = "exact"` and check every result. Keep Git pins. Never snapshot just to make a failed restore appear complete.

* Native R and WSL can use the same variables in the user's environment. WSL needs Linux binaries.
* Docker and Codespaces can set `"remoteEnv": {"RENVVV_PROVIDER_PROFILE": "custom", "RENVVV_PROVIDER_URLS": "https://satvilab.r-universe.dev"}` in the project's one devcontainer.json. Reuse the existing [renv-cache Feature](https://github.com/MiguelRodo/DevContainerFeatures/tree/main/src/renv-cache).
* HPC can pass `APPTAINERENV_RENVVV_PROVIDER_PROFILE=custom` and `APPTAINERENV_RENVVV_PROVIDER_URLS=https://satvilab.r-universe.dev` to [apptainermjr](https://github.com/MiguelRodo/apptainermjr) and place its writable runtime on persistent scratch.
* To move institutions, set `RENVVV_PROVIDER_PROFILE=custom` and `RENVVV_PROVIDER_URLS=https://mirror.example.org/repo` (comma-separated trusted repository roots). For no extra providers use `none` and unset the URL variable. Remove any separately configured personal or SATVI repositories from startup settings. A lock explicitly depending on a private source still needs the pinned package or an authenticated cache.

## Historical cytometry pins

The [seven-lock audit](PINS.md) and [machine report](pins.json) cover 32 occurrences of six packages. They resolve to 12 exact Bioconductor targets on the two Ubuntu amd64 hosts. Three more observations from the ACS report profile require owner review of its inconsistent release declaration. The Git revisions come from the locked release metadata. None of these six packages uses a separate GitHub pin.

| Target | Archive checks | Upstream binary bytes |
|---|---|---:|
| ACS, R 4.2.3, Bioc 3.16, jammy | All six, including CytoML 2.10.0 | 90,298,468 |
| StimGate, R 4.4.2, Bioc 3.20, noble | Five, excluding CytoML 2.18.3 | 63,461,720 |

The [archive run](https://github.com/SATVILab/r-binaries/actions/runs/48965694125) verified platform, release, revision and index checksums. The 11 upstream archives remain with Bioconductor. The audit retains only metadata. [Historical restore CI](https://github.com/SATVILab/devcontainers/actions/runs/48962580990) installed flowCore and cytolib as binaries on both hosts and then reused cached copies. See [FlowJo validation](https://github.com/SATVILab/devcontainers/pull/23) and the [tracking issue](https://github.com/SATVILab/r-binaries/issues/2) for the actual dependency builds, test results and failures. Archive checks alone cannot validate an analysis.

**Only CytoML 2.18.3 requires a source build among these targets.** The 3.20 binary index lists 2.18.1, both exact archive paths returned 404 and Posit served source for the requested Linux environment. The [review manifest](pins-CytoML-2.18.3.json) identifies [Mike Jiang and Jake Wagner’s source](https://github.com/bioc/CytoML/blob/fee1f6f77fb66a28f90bacb007f62713f1166ff9/DESCRIPTION). Before any redistribution, review the AGPL-3.0-only obligations and bundled dependencies, retain corresponding source and notices, record the actual builder and toolchain, check FlowJo population counts and gate hierarchy, and obtain separate publication approval. The manifest deliberately leaves approval false. The modern COMPASS build problem is separate from these two verified historical archives.

Run `python3 pins.py` with Python 3.10+ and curl to refresh metadata using [immutable inputs](pins.tsv). The audit reads DESCRIPTION from downloaded archives in memory without extracting package trees or executing package code. It records SHA256 for the raw lockfiles and archives. Preserve all versions in the indexes, since their final records can be older than the required releases. The Historical pins workflow runs the same command and uploads just the two reports. A blocked endpoint requires review and cannot authorize a build. Run `python3 -m unittest` after regenerating.

## Coverage

[Demand](demand.csv) counts matching lockfiles from [CompACSCyTOFTCells](https://github.com/SATVILab/CompACSCyTOFTCells/tree/8ed33b304fc75c73010a5b1abdcfc5575c6e6865/.devcontainer/renv) (five compatible profiles) and [Comp24StimGate](https://github.com/SATVILab/Comp24StimGate/blob/3c8376fbd7abbc45b0d2cf5c6debb70652140952/renv.lock). The report profile declared Bioconductor 3.15 while pinning BiocVersion 3.16.0 and was excluded. Repeated versions across profiles count separately. [Current targets](current.csv) include one additional explicit StimGate Linux igraph pin. The remaining targets have zero observed locks and use the 3.24 source index, COMPASS 1.52.0 as an unverified branch target, and candidates in the [SATVI registry review](https://github.com/SATVILab/SATVILab.r-universe.dev/pull/2).

* **Indexed** means a matching binary index entry. Windows and macOS use platform-specific paths. Linux requires a matching Built field and architecture. R-universe Bioconductor entries also require the release marker. Verify the archive, dependencies, ABI and namespace before use.
* **Review** means the version alone cannot prove identity or architecture. A matching package name cannot satisfy an unrelated Git pin.
* **Unknown** means at least one relevant index could not be read. Zero in the indexes map signals that condition. The [CI survey](https://github.com/SATVILab/r-binaries/actions/runs/48965484390) could reach historical Linux indexes that were inaccessible from the development host. For 34 entries the index lacks Built metadata. Inspect those archives before making decisions.
* **Gap** means all surveyed indexes were readable and no match was identified. Check other providers and source provenance before planning a build. Linux targets are Ubuntu jammy, noble and resolute respectively. Other distributions, Linux arm64, and platforms outside the table remain unverified. Index coverage alone does not establish installability.

With Python 3.10+ and curl, run `python3 catalogue.py path/to/renv.lock ... > new.csv`, inspect the aggregate and replace demand.csv after review. Include only shareable lockfiles. Run `python3 catalogue.py` to regenerate both reports. PRs and manual runs refresh the survey and upload metadata only. The catalogue records upstream checksums and licences where reported. Null or absent values mean unavailable. No upstream package archives are mirrored. Cite each original package using `citation("packageName")`.

## Request and stage a missing build

[Open a request](https://github.com/SATVILab/r-binaries/issues/new) with the public source revision, version, OS and architecture, R patch, Bioconductor release, index evidence, cost of compilation and expected reuse. Omit private lockfiles and credentials. Check the [registry](https://github.com/SATVILab/SATVILab.r-universe.dev) first. Include FlowSOM and ConsensusClusterPlus from upstream when possible.

1. Review the source archive and checksum independently. Audit all bundled code, licences, notices, source provision obligations and patch history. Preserve attribution and document statistical changes separately. Submit a manifest based on [the local test record](example.json) in a PR. Set the requested tuple to one in the inventory. Record the reviewer, redistribution terms, actual builder image pinned by SHA256 digest and explicit approval. The example has no approval.
2. Use a clean, disposable target host with R, BiocVersion and pinned dependencies installed. Source builds execute code. From this checkout run `python3 stage.py reviewed.json package.tar.gz new-folder`. It checks the source hash and reruns index discovery, refusing duplicate, unknown and ambiguous results. Approval in the manifest is a reviewer attestation, not an automated legal determination.
3. The tool checks R and Bioconductor, builds and installs the binary in a fresh library, loads the namespace, and writes PACKAGES, PACKAGES.gz, PACKAGES.rds and build.json under the new root. Failure during build emits a failed record on stderr. Each root is immutable and scoped to the target tuple. Keep the full corresponding source, notices and patches with the review. Test representative analyses before requesting separate release approval. Nothing uploads automatically.
4. To try a staged root, set the custom profile above with a `file:///absolute/path/to/new-folder` URL. Use the identical host ABI and target versions. For a Git pin require the full commit and matching repository before using the [approved catalogue](RELEASES.md).

## Verification

Run `python3 -m unittest` and `Rscript --vanilla test.R`. With renv and the policy-enabled renvvv installed on Linux, set `TEST_RENVVV=true` to test exact restoration with a missing source index, a custom mirror carrying SHA256 and BinaryOrigin, and a fresh library after taking the mirror offline. The offline R fixture [passed](https://github.com/SATVILab/r-binaries/actions/runs/48961377632) in the official Bioconductor 3.20 container and on Ubuntu, macOS and Windows runners. The optional Linux test passed with renv 1.3.1 and [renvvv a7517d8](https://github.com/MiguelRodo/renvvv/commit/a7517d80e2e30e71abb653c373c158657e05aef2), with a binary acquisition and a subsequent offline cache hit. Both used the locked version and left the lockfile unchanged. It calls the candidate provider API when installed, otherwise exercises base R repository installation.

For a real local test, the scamp 0.5.0 pin shared by both projects was compiled on Debian 13 x86_64, R 4.5.3 conda, Rcpp 1.1.2. Building, indexing, installing and loading took 72.30 s including provider setup. A fresh session using the local custom provider took 0.96 s to discover, install and load the binary in an empty library, excluding provider setup. One compilation, two binary installations, zero deviations or failures in that completed run. This measures local repository reuse, not a renv cache hit. An earlier attempt exhausted disk space. The [test record](example.json) accounts for 1,618,152 archive bytes and 890 index bytes. No Bioconductor compatibility is asserted for that standalone package test. No binary was published.

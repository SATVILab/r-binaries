# Compiled dependencies in the project lockfiles

770 occurrences yield **458 distinct targets**. The exact cold jobs recorded 312 binary installations and 34 source installations in this set. 112 targets lack a successful install observation. A source installation alone does not prove native compilation or a missing upstream binary.

[All exact targets](compiled.csv) · [Archive evidence](compiled-upstream.json) · [Job observations](compiled-observed.json) · [Immutable locks](compiled-locks.tsv)

## Lock coverage

| Lock | Profile | R | Bioc declared / marker | Platform | Native signals / records |
|---|---|---|---|---|---:|
| L1 | [AnalysisACSCyTOFCytokinesTCells-flowsom_branch](https://raw.githubusercontent.com/SATVILab/CompACSCyTOFTCells/0889bb3a809c1153dd987d6dcedf1df3d9a6581b/.devcontainer/renv/AnalysisACSCyTOFCytokinesTCells-flowsom_branch/renv.lock) | 4.2.3 | 3.16 / 3.16.0 | jammy x86_64 | 97 / 211 |
| L2 | [DataTidyACSCyTOFCytokinesTCells-flowsom_renv_profile](https://raw.githubusercontent.com/SATVILab/CompACSCyTOFTCells/0889bb3a809c1153dd987d6dcedf1df3d9a6581b/.devcontainer/renv/DataTidyACSCyTOFCytokinesTCells-flowsom_renv_profile/renv.lock) | 4.2.3 | 3.16 / 3.16.0 | jammy x86_64 | 164 / 306 |
| L3 | [DataTidyACSCyTOFCytokinesTCells-main_renv_profile](https://raw.githubusercontent.com/SATVILab/CompACSCyTOFTCells/0889bb3a809c1153dd987d6dcedf1df3d9a6581b/.devcontainer/renv/DataTidyACSCyTOFCytokinesTCells-main_renv_profile/renv.lock) | 4.2.3 | 3.16 / 3.16.0 | jammy x86_64 | 163 / 306 |
| L4 | [DataTidyACSCyTOFFAUST-flowsom_branch](https://raw.githubusercontent.com/SATVILab/CompACSCyTOFTCells/0889bb3a809c1153dd987d6dcedf1df3d9a6581b/.devcontainer/renv/DataTidyACSCyTOFFAUST-flowsom_branch/renv.lock) | 4.2.3 | 3.16 / 3.16.0 | jammy x86_64 | 110 / 212 |
| L5 | [PipelineDataACSCytokines-primary_branch](https://raw.githubusercontent.com/SATVILab/CompACSCyTOFTCells/0889bb3a809c1153dd987d6dcedf1df3d9a6581b/.devcontainer/renv/PipelineDataACSCytokines-primary_branch/renv.lock) | 4.2.3 | 3.16 / 3.16.0 | jammy x86_64 | 52 / 94 |
| L6 | [ReportACSCyTOFTCells](https://raw.githubusercontent.com/SATVILab/CompACSCyTOFTCells/0889bb3a809c1153dd987d6dcedf1df3d9a6581b/.devcontainer/renv/ReportACSCyTOFTCells/renv.lock) | 4.2.3 | 3.15 / 3.16.0 | **Review, excluded** | unknown / 215 |
| L7 | [Comp24StimGate](https://raw.githubusercontent.com/SATVILab/Comp24StimGate/3c8376fbd7abbc45b0d2cf5c6debb70652140952/renv.lock) | 4.4.2 | 3.20 / 3.20.0 | noble x86_64 | 184 / 350 |

The ACS report (L6) declares 3.15 but pins BiocVersion 3.16.0. Its package records lack compilation flags. Resolve the release conflict before choosing an image. No lock was edited.

## Measured source installs

Archive check at 2026-12-12T17:42:27.575108+00:00. Only these measured targets were queried. Check the linked observations for HTTP status, metadata, digests and exact endpoints. The 23 PPM links point to Posit archives with matching package versions and Linux architecture. Their R patch may differ from the requested patch. Verify the ABI and load the exact package before relying on it. Unavailable means at least one relevant index could not be read. Review includes missing archive identity, release or Git evidence. No row grants approval to publish.

### [L3 benchmark](https://github.com/SATVILab/devcontainers/actions/runs/48980338233/job/150651466123)

R 4.2.3, Bioconductor 3.16, Ubuntu jammy x86_64.

| Pin | Source | Locks | Build seconds | Licence from lock | Current evidence |
|---|---|---|---:|---|---|
| MCMCpack 1.7-1 | CRAN | L2 L3 | 174 | GPL-3 | Source only at PPM |
| Matrix 1.6-0 | [cran/Matrix@2b05c7bd](https://github.com/cran/Matrix/tree/2b05c7bd06c47eeb5939180938513da91d94b01b) | L2 L3 | 126 | GPL (>= 2) \| file LICENCE | Git pin absent from indexes |
| pak 0.8.0 | r-lib (exception) | L2 L3 | 108 | GPL-3 | r-lib channel review |
| cytoUtils 0.1.1 † | [RGLab/cytoUtils@5e144beb](https://github.com/RGLab/cytoUtils/tree/5e144bebd82ef73020c5d0a5585d3a9c6cc981e8) | L2 L3 | 45 | GPL2 | Unavailable |
| promises 1.3.0 | CRAN | L2 L3 | 38 | MIT + file LICENSE | [PPM R 4.2.0](https://packagemanager.posit.co/cran/__linux__/jammy/latest/src/contrib/Archive/promises/promises_1.3.0.tar.gz) |
| RcppArmadillo 14.0.2-1 | CRAN | L2 L3 | 30 | GPL (>= 2) | [PPM R 4.2.0](https://packagemanager.posit.co/cran/__linux__/jammy/latest/src/contrib/Archive/RcppArmadillo/RcppArmadillo_14.0.2-1.tar.gz) |
| quantreg 5.99 | CRAN | L2 L3 | 28 | GPL (>= 2) | Source only at PPM |
| later 1.3.2 | CRAN | L2 L3 L4 | 21 | MIT + file LICENSE | [PPM R 4.2.0](https://packagemanager.posit.co/cran/__linux__/jammy/latest/src/contrib/Archive/later/later_1.3.2.tar.gz) |

### [L7 benchmark](https://github.com/SATVILab/devcontainers/actions/runs/48980338233/job/150651465759)

R 4.4.2, Bioconductor 3.20, Ubuntu noble x86_64.

| Pin | Source | Locks | Build seconds | Licence from lock | Current evidence |
|---|---|---|---:|---|---|
| igraph 2.2.1 | CRAN | L7 | 192 | GPL (>= 2) | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/igraph/igraph_2.2.1.tar.gz) |
| RSQLite 2.4.1 | CRAN | L7 | 108 | LGPL (>= 2.1) | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/RSQLite/RSQLite_2.4.1.tar.gz) |
| vroom 1.6.6 | CRAN | L7 | 96 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/vroom/vroom_1.6.6.tar.gz) |
| faust 0.5.5 † | [RGLab/faust@f900614e](https://github.com/RGLab/faust/tree/f900614e98b3fb39c55c9b4f47f632cba4a9bd20) | L7 | 90 | GPL (>= 3) + file LICENSE | Unavailable |
| httpuv 1.6.16 | CRAN | L7 | 72 | GPL (>= 2) \| file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/httpuv/httpuv_1.6.16.tar.gz) |
| scamp 0.5.0 † | [RGLab/scamp@ef0a40b9](https://github.com/RGLab/scamp/tree/ef0a40b911c42b9bb5d98969d7e8da0fd9e79224) | L7 | 72 | GPL (>= 3) | Verify index hit |
| CytoML 2.18.3 | Bioconductor | L7 | 66 | AGPL-3.0-only | Gap on checked paths |
| cytoUtils 0.1.1 † | [RGLab/cytoUtils@5e144beb](https://github.com/RGLab/cytoUtils/tree/5e144bebd82ef73020c5d0a5585d3a9c6cc981e8) | L7 | 54 | GPL2 | Unavailable |
| MIMOSA 1.29.1 † | [RGLab/MIMOSA@45b51474](https://github.com/RGLab/MIMOSA/tree/45b5147478b1ccc9e750483a526e53d6328b20a9) | L7 | 51 | MIT + file LICENSE | Unavailable |
| ggforce 0.5.0 | CRAN | L7 | 45 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/ggforce/ggforce_0.5.0.tar.gz) |
| systemfonts 1.2.3 | CRAN | L7 | 40 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/systemfonts/systemfonts_1.2.3.tar.gz) |
| testthat 3.2.3 | CRAN | L7 | 36 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/testthat/testthat_3.2.3.tar.gz) |
| haven 2.5.5 | CRAN | L7 | 27 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/haven/haven_2.5.5.tar.gz) |
| vctrs 0.6.5 | CRAN | L7 | 27 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/vctrs/vctrs_0.6.5.tar.gz) |
| V8 8.0.1 | CRAN | L7 | 24 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/V8/V8_8.0.1.tar.gz) |
| readxl 1.4.5 | CRAN | L7 | 19 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/readxl/readxl_1.4.5.tar.gz) |
| processx 3.8.6 | CRAN | L7 | 18 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/processx/processx_3.8.6.tar.gz) |
| parallelly 1.45.0 | CRAN | L7 | 17 | LGPL (>= 2.1) | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/parallelly/parallelly_1.45.0.tar.gz) |
| BiocParallel 1.40.2 | Bioconductor | L7 | 14 | GPL-2 \| GPL-3 | Verify provenance |
| rpart 4.1.24 | CRAN | L7 | 14 | GPL-2 \| GPL-3 | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/rpart/rpart_4.1.24.tar.gz) |
| nnet 7.3-20 | CRAN | L7 | 13 | GPL-2 \| GPL-3 | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/nnet/nnet_7.3-20.tar.gz) |
| promises 1.3.3 | CRAN | L7 | 12 | MIT + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/promises/promises_1.3.3.tar.gz) |
| spatial 7.3-18 | CRAN | L7 | 12 | GPL-2 \| GPL-3 | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/spatial/spatial_7.3-18.tar.gz) |
| MASS 7.3-65 | CRAN | L7 | 9.1 | GPL-2 \| GPL-3 | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/MASS/MASS_7.3-65.tar.gz) |
| commonmark 1.9.5 | CRAN | L7 | 8.8 | BSD_2_clause + file LICENSE | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/commonmark/commonmark_1.9.5.tar.gz) |
| KernSmooth 2.23-26 | CRAN | L7 | 8 | Unlimited | [PPM R 4.4.0](https://packagemanager.posit.co/cran/__linux__/noble/latest/src/contrib/Archive/KernSmooth/KernSmooth_2.23-26.tar.gz) |

## Interpretation and reproduction

The [historical run](https://github.com/SATVILab/devcontainers/actions/runs/48980338233) used the archive-cran-pak scope and exact cold policy. L3 installed 303 packages but failed two project packages. L7 installed 347. The table uses only logged successes with an identical lock SHA256. Multiple lock IDs indicate potential reuse. Each duration comes from one job. Times use the rounded installer output converted to seconds. Parallel times overlap.

The [benchmark script](https://github.com/SATVILab/devcontainers/blob/79518275edbcf434982885df4dbc012ffb9a161e/benchmark/archive.R) explicitly substituted archived CRAN source for the retired pak 0.8.0 binary. The table keeps the original r-lib pin visible. Do not infer source equivalence.

A dagger marks likely native code inferred from LinkingTo when NeedsCompilation is absent. All other selected records declare NeedsCompilation yes. Entries without either signal may also contain native code. The CSV deduplicates by origin, package version, source revision, R patch and Bioconductor release on the listed Linux x86_64 images. Standard CRAN aliases share one origin. Git pins use the full commit, including forks. Arbitrary repository URLs remain distinct.

The [private CytoML 2.18.3 trial](https://github.com/SATVILab/r-binaries/actions/runs/49002419442/job/150722259430) passed cold and warm offline replay of 24 counts. Its candidate remains unapproved. See the separate [scamp and igraph trial](https://github.com/SATVILab/r-binaries/pull/11) for installation tests beyond this read-only inspection. Review licensing, provenance and scientific evidence separately for every target.

Run `python3 compiled.py` for the frozen lock snapshot. Use `--head` with authenticated gh to enumerate every project renv.lock, or `--probe` to refresh the upstream metadata. To re-extract the observations, place plain job logs in a private directory as `150651466123.log` and `150651465759.log` and pass `--logs DIRECTORY` with the original locks. The read-only workflow never extracts package trees, runs their code or restores a project.

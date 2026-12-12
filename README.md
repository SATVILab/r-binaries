# SATVI R binaries

**[CytoML 2.18.3](https://github.com/SATVILab/r-binaries/releases/tag/CytoML-2.18.3) is available.** Check the
[release catalogue](releases.json) or [GitHub Releases](https://github.com/SATVILab/r-binaries/releases).
Use [Bioconductor](https://bioconductor.org/), CRAN and
[SATVI R-universe](https://satvilab.r-universe.dev/) where they supply a
compatible build. This archive fills verified gaps without mirroring upstream.

## Can I install CytoML 2.18.3?

Use **R 4.4.2, Bioconductor 3.20 and Ubuntu 24.04 x86-64** with the
matching dependencies already installed. The [release](https://github.com/SATVILab/r-binaries/releases/tag/CytoML-2.18.3)
includes the binary, corresponding source and licence. The [offline replay](https://github.com/SATVILab/r-binaries/actions/runs/49012052121)
matched all 24 primary reference counts on both launches with one BLAS
and OpenMP thread. See [historical differences](https://github.com/SATVILab/r-binaries/issues/2#issuecomment-7650666139)
before comparing with earlier analyses.

## Check for a compatible build

Use [renvvv](https://github.com/MiguelRodo/renvvv) with the release helpers.
This revision includes them. Run the installation line only if needed.

```r
remotes::install_github("MiguelRodo/renvvv@09f2b1a11c9b6441f90baf576c4eee9486aa6657")
repo <- "SATVILab/r-binaries"
renvvv::renv3_github_release_binaries("CytoML", repo = repo)
```

Once a compatible release appears, install its dependencies first and
choose **one** of the following commands.

```r
# Exact version
asset <- renvvv::renv3_install_github_release_binary("CytoML@2.18.3", repo = repo)

# Alternatively, the newest approved compatible version
asset <- renvvv::renv3_install_github_release_binary("CytoML@latest", repo = repo)
```

The installer checks the target, upstream identity and SHA-256. It stops
if no verified match exists and leaves the lockfile unchanged.

## Record a release in a new project

After using the package, run `renv::snapshot()` only when ready to update
the lockfile. Check the version and confirm that `Source` is `URL` and
`RemoteUrl` equals `asset$url`, even for `@latest`. The URL ties the package
to a compatible environment. Native `renv::restore()` can fetch it directly
and skips the catalogue checks. Keep historical lockfiles unchanged.

## Request a missing binary

[Open a request](https://github.com/SATVILab/r-binaries/issues/new?template=build.yml)
with the public source, exact version or Git commit, R patch, Bioconductor
release, distribution and architecture. Leave out credentials and private
data. The [request guide](REQUEST.md) covers local lockfiles and the
maintainer workflow.

[Provider setup](AUDIT.md) · [Compiled dependency audit](COMPILED.md) ·
[Historical tests](HISTORICAL.md) · [Release guide](RELEASES.md)

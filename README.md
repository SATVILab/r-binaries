# SATVI R binaries

See the [compiled dependency audit](COMPILED.md) for all seven project lockfiles.
It ranks measured cold source installs separately from current archive checks.

## What can I download today?

**There are no published binaries in this repository yet.** Keep using
[Bioconductor](https://bioconductor.org/) and
[SATVI R-universe](https://satvilab.r-universe.dev/). They supply their own
downloads. This archive is for exact versions that those services cannot supply.

We found upstream binaries for [11 of 12 historical cytometry targets](PINS.md).
The missing one is **CytoML 2.18.3** for StimGate on R 4.4.2, Bioconductor 3.20
and Ubuntu 24.04 x86-64. Its [candidate](pins-CytoML-2.18.3.json) awaits review.
The [approved release catalogue](releases.json) lists only published assets.

## How do I request a missing binary?

[Run the request form](https://github.com/SATVILab/r-binaries/actions/workflows/request.yml)
or [open an issue](https://github.com/SATVILab/r-binaries/issues/new?template=build.yml).
For an exact project pin, choose **lock** and enter its package name and lockfile.
For a new requirement, choose **target** and enter a name, version constraint or
GitHub repository. [Local commands and examples](REQUEST.md) also cover source
archives. Leave out credentials and private data. Every new build needs review.

## How will I install an approved binary?

Once a public release location is agreed, use its GitHub repository name with
a version of renvvv that includes [release support](https://github.com/MiguelRodo/renvvv/pull/109).
This example shows the planned interface. The private repository has no public downloads.

```r
repo <- "OWNER/REPO"  # public repository hosting the approved release
renvvv::renvvv_github_release_binaries("CytoML", repo = repo)
renvvv::renvvv_install_github_release_binary("CytoML@2.18.3", repo = repo)
```

The first call lists compatible builds. The second checks the exact version,
source and checksum before installation. It stops if no verified match exists.
Use `@latest` explicitly for the newest approved compatible version. Neither
command edits the project lockfile.

[Upstream coverage](COVERAGE.md) · [Historical tests and provider setup](AUDIT.md) ·
[Build and release guide](RELEASES.md)

## How do I keep the release in my project?

After explicitly installing a release binary with the URL-aware installer
([renvvv #120](https://github.com/MiguelRodo/renvvv/pull/120)), use the package
in your project and run `renv::snapshot()` when you want to record it.
Review the diff for the versioned GitHub release URL. On a compatible system,
`renv::restore()` can fetch that file directly. Native renv skips the
catalogue's target and checksum checks. Use an immutable release for a
long-lived project. Its notes include upstream source and binary hashes.

Keep the original source records for [historical projects](HISTORICAL.md)
and image warming. A snapshot that records a Linux binary URL ties that
package to the matching environment.

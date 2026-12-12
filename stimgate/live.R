# The pinned dependency image has the other 74 packages and no CytoML.
stopifnot(!length(find.package("CytoML", quiet = TRUE)))
repo <- "SATVILab/r-binaries"
options(timeout = 300L, renv.config.pak.enabled = FALSE)
lib <- file.path(getwd(), "library")
dir.create(lib)
deps <- list.files("/opt/stimgate/library", full.names = TRUE)
stopifnot(all(file.symlink(deps, file.path(lib, basename(deps)))))
.libPaths(c(lib, .libPaths()))
file.copy("/opt/stimgate/renv.lock", "renv.lock")
before <- tools::md5sum("renv.lock")
available <- renvvv::renv3_github_release_binaries("CytoML", repo = repo)
print(available)
stopifnot(sum(available$version == "2.18.3") == 1L)
elapsed <- system.time(asset <- renvvv::renv3_install_github_release_binary(
  "CytoML@2.18.3", repo = repo, library = lib))
print(elapsed)
stopifnot(identical(before, tools::md5sum("renv.lock")),
          identical(as.character(packageVersion("CytoML", lib.loc = lib)), "2.18.3"),
          identical(asset$revision, "fee1f6f77fb66a28f90bacb007f62713f1166ff9"))
loadNamespace("CytoML", lib.loc = lib)
stopifnot(identical(packageDescription("CytoML", lib.loc = lib, fields = "RemoteUrl"), asset$url))
message("Verified installed release ", asset$url, " SHA-256 ", asset$sha256)


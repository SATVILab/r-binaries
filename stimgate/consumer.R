# Follow the historical native restore path. Reuse only the pinned upstream
# dependencies from the base. The two containers share only the CytoML cache.
# Both containers run with --network none. Avoid curl's exponential retry
# backoff on unavailable repository metadata while retaining locked origins.
options(renv.config.connect.retry = 0L, renv.config.connect.timeout = 1L)
Sys.setenv(BIOCONDUCTOR_ONLINE_VERSION_DIAGNOSIS = "FALSE")
cold <- identical(Sys.getenv("PHASE"), "cold")
lib <- normalizePath("library")
lock <- renv::lockfile_read("renv.lock")
records <- lock$Packages
pins <- read.csv("/opt/stimgate/packages.csv", colClasses = "character")
deps <- pins$package
pkg <- "CytoML"
stopifnot(!anyDuplicated(deps), !pkg %in% deps, all(deps %in% names(records)),
          identical(as.character(getRversion()), "4.4.2"),
          identical(lock$Bioconductor$Version, "3.20"),
          identical(records$CytoML$Version, "2.18.3"),
          identical(records$CytoML$git_last_commit, "fee1f6f"),
          !length(find.package(pkg, quiet = TRUE)),
          identical(cold, dir.exists("/stage")))
if (cold) stopifnot(!length(list.files("/cache")))
for (p in deps) {
  path <- file.path("/opt/stimgate/library", p)
  d <- read.dcf(file.path(path, "DESCRIPTION"))[1L, ]
  stopifnot(d["Package"] == p, d["Version"] == records[[p]]$Version,
            file.symlink(path, file.path(lib, p)))
}
# renv bootstraps BiocManager if absent from this exact library, even when
# it is in the ambient site library. Check the L7 pin before going further.
stopifnot("BiocManager" %in% deps,
          as.character(packageVersion("BiocManager", lib.loc = lib)) == records$BiocManager$Version)
lock$Packages <- records[c(pkg, deps)]
Sys.setenv(RENVVV_PROVIDER_PROFILE = if (cold) "custom" else "none",
           RENVVV_PROVIDER_URLS = if (cold) "file:///stage" else "")
options(renvvv.providers = function() {
  # Limit discovery to the private staged index in this disconnected test.
  providers <- renvvv::renvvv_providers(repos = character(), bioc = NA_character_)
  print(providers$providers)
  providers
})
start <- proc.time()[["elapsed"]]
dir.create("downloads")
plan <- renvvv:::.policy_plan(lock, lib, "exact", cold, character(), normalizePath("downloads"))
method <- plan$acquisition[[pkg]]
cat("Private staging test:", Sys.getenv("PHASE"), pkg, method, "\n")
target <- lock
if (cold) {
  candidate <- plan$records[[pkg]]
  stopifnot(identical(method, "binary"), identical(candidate$Source, "Local"),
            identical(candidate$Version, "2.18.3"),
            identical(renvvv:::.policy_sha256(candidate$Path),
                      jsonlite::read_json("/stage/build.json")$sha256))
  target$Packages[[pkg]] <- candidate
} else {
  stopifnot(identical(method, "cache"), startsWith(plan$reuse[[pkg]], "/cache/"))
  # Pass the cache key verified by the planner to native renv. The project
  # lock itself is deliberately left byte-for-byte unchanged.
  target$Packages[[pkg]]$Hash <- basename(dirname(plan$reuse[[pkg]]))
}
urls <- plan$repositories
urls["BioCsoft"] <- "https://bioconductor.org/packages/3.20/bioc"
options(renv.cache.linkable = TRUE, pkgType = "source", renv.config.install.shortcuts = FALSE,
        renv.bioconductor.repos = urls["BioCsoft"], renv.config.pak.enabled = FALSE)
cat("Starting offline native restore", Sys.getenv("PHASE"), "\n")
renv::restore(project = getwd(), library = lib, lockfile = target, packages = pkg,
              exclude = deps, repos = urls, strict = TRUE, prompt = FALSE,
              transactional = FALSE, retry = FALSE)
installed <- file.path(lib, pkg)
d <- read.dcf(file.path(installed, "DESCRIPTION"))[1L, ]
# A Docker bind mount can be a different filesystem. renv may copy
# rather than symlink from the cache during the first install.
cached <- list.files("/cache", pattern = "^CytoML[.]so$", recursive = TRUE, full.names = TRUE)
stopifnot(length(cached) == 1L,
          identical(renvvv:::.policy_sha256(cached),
                    renvvv:::.policy_sha256(file.path(installed, "libs", "CytoML.so"))),
          d["Version"] == "2.18.3", startsWith(d["git_last_commit"], "fee1f6f"),
          d["X-Binary-Source"] == "Bioconductor",
          d["X-Binary-Source-SHA256"] == "8d9eb04679cded746cb138e548673231f7f801310561a569f227db7f2acbcebe",
          length(list.files(file.path(installed, "libs"), pattern = "[.]so$")) > 0L)
loadNamespace(pkg, lib.loc = lib)
cat("Verified", normalizePath(installed), "seconds", proc.time()[["elapsed"]] - start, "\n")
row <- data.frame(package = pkg, requested = records[[pkg]]$Version, actual = unname(d["Version"]),
                  planned = method, origin = if (cold) plan$repo_of[[pkg]] else NA_character_, repository = unname(d["Repository"]),
                  remote = unname(d["RemoteRepos"]), built = unname(d["Built"]), native_library = TRUE)
write.csv(rbind(pins, row), "packages.csv", row.names = FALSE)
write.csv(row, paste0("/out/", Sys.getenv("PHASE"), "-package.csv"), row.names = FALSE)

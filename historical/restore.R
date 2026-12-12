# Disconnected consumers use the archived records. Change transport only in memory.
options(renv.config.connect.retry = 0L, renv.config.connect.timeout = 1L,
        renv.config.pak.enabled = FALSE, renv.config.auto.snapshot = FALSE,
        renv.cache.linkable = TRUE, renv.config.install.shortcuts = FALSE)
cold <- Sys.getenv("PHASE") == "cold"
lock <- renv::lockfile_read("renv.lock")
lib <- tempfile()
stopifnot(dir.create(lib))
deps <- read.csv("packages.csv", colClasses = "character")$package
stopifnot(all(file.symlink(file.path(getwd(), "library", deps), file.path(lib, deps))))
files <- c(scamp = "stage/src/contrib/scamp_0.5.0.tar.gz", igraph = "igraph_2.2.1.tar.gz")
pkgs <- c(if (file.exists("request.json")) "scamp", if (lock$R$Version == "4.4.2") "igraph")
stopifnot(all(file.exists(files[pkgs]) == cold), !any(pkgs %in% deps))
target <- lock
target$Packages <- lock$Packages[c(deps, pkgs)]
for (pkg in pkgs) {
  pin <- lock$Packages[[pkg]]
  if (cold) {
    pin$Path <- normalizePath(files[[pkg]])
    pin$Hash <- NULL
    if (pkg == "igraph") {
      pin$RemoteType <- "standard"
      pin$RemoteReposName <- pin$Repository
    }
    target$Packages[[pkg]] <- pin
  } else {
    hash <- readLines(paste0(pkg, ".hash"))
    stopifnot(length(hash) == 1L, grepl("^[a-f0-9]{32}$", hash))
    target$Packages[[pkg]]$Hash <- hash
  }
}
time <- system.time(if (cold) {
  renv::install(target$Packages[pkgs], project = getwd(), library = lib,
                dependencies = FALSE, prompt = FALSE, transactional = FALSE)
} else renv::restore(project = getwd(), library = lib, lockfile = target,
  packages = pkgs, exclude = deps, prompt = FALSE, transactional = FALSE,
  retry = FALSE, strict = TRUE))
.libPaths(c(lib, .Library))
for (pkg in pkgs) {
  pin <- lock$Packages[[pkg]]
  path <- normalizePath(file.path(lib, pkg), mustWork = TRUE)
  d <- read.dcf(file.path(path, "DESCRIPTION"))[1L, ]
  stopifnot(startsWith(path, paste0(normalizePath("cache"), "/")),
            d["Version"] == pin$Version, file.exists(file.path(path, "libs", paste0(pkg, ".so"))))
  if (pkg == "scamp") {
    for (key in c("RemoteHost", "RemoteUsername", "RemoteRepo", "RemoteSha"))
      stopifnot(identical(d[[key]], pin[[key]]))
  }
  ns <- loadNamespace(pkg, lib.loc = lib)
  stopifnot(normalizePath(getNamespaceInfo(ns, "path")) == path)
  if (pkg == "igraph") stopifnot(igraph::vcount(igraph::make_ring(7)) == 7)
  if (cold) writeLines(basename(dirname(path)), paste0(pkg, ".hash"))
  cat("Verified", pkg, d["Version"], path, "\n")
}
print(time)

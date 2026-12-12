source("repository.R")
test <- function() {
  work <- tempfile()
  dir.create(work)
  old <- setwd(work)
  on.exit(setwd(old))
  dir.create("tinyindex/R", recursive = TRUE)
  writeLines(c("Package: tinyindex", "Version: 1.0-0", "Title: Test Only",
               "Author: SATVI test", "Maintainer: SATVI <test@example.org>",
               "Description: Exercise a local binary index.", "License: CC0"),
             "tinyindex/DESCRIPTION")
  writeLines("export(double_it)", "tinyindex/NAMESPACE")
  writeLines("double_it <- function(x) x * 2", "tinyindex/R/f.R")
  utils::tar("tiny.tar.gz", "tinyindex", compression = "gzip", tar = "internal")
  origin <- paste0("file://", normalizePath(work, winslash = "/"), "/missing")
  ns <- stage("tiny.tar.gz", "local", "tinyindex", "1.0-0", "CC0", origin)
  stopifnot(ns$double_it(3) == 6)
  paths <- list.files("local", recursive = TRUE, full.names = TRUE)
  dcf <- read.dcf(paths[basename(paths) == "PACKAGES"])
  stopifnot(dcf[1L, "BinaryOrigin"] == origin, grepl("^[0-9a-f]{64}$", dcf[1L, "SHA256"]))
  if (identical(Sys.getenv("TEST_RENVVV"), "true")) {
    unloadNamespace("tinyindex")
    dir.create("cache")
    Sys.setenv(RENV_PATHS_CACHE = file.path(work, "cache"),
               RENV_PATHS_ROOT = file.path(work, "root"), RENV_CONFIG_CACHE_ENABLED = "TRUE",
               RENV_CONFIG_AUTOLOADER_ENABLED = "FALSE")
    lock <- list(R = list(Version = as.character(getRversion()),
                          Repositories = list(CRAN = origin)),
                 Packages = list(tinyindex = list(Package = "tinyindex", Version = "1.0-0",
                                                  Source = "Repository", Repository = "CRAN")))
    path <- file.path(work, "renv.lock")
    renv::lockfile_write(lock, path)
    before <- tools::md5sum(path)
    restore <- function(target) {
      lib <- file.path(work, target)
      dir.create(lib)
      result <- renvvv::renvvv_restore(args_restore = list(lockfile = path, library = lib, project = work),
                                       binary_policy = "exact", details = TRUE)
      row <- result$packages[[1L]]
      message(target, " acquisition: ", row$acquisition)
      stopifnot(row$actual_version == "1.0-0", row$usability$loadability == "loadable")
      row$acquisition
    }
    stopifnot(identical(restore("cold"), "binary"))
    stopifnot(file.rename("local", "offline"))
    stopifnot(identical(restore("warm"), "cache"), identical(tools::md5sum(path), before))
  }
}
test()

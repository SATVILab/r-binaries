# Build one immutable repository snapshot from a reviewed local source archive.
stage <- function(archive, root, package, version, license, origin = NULL, provenance = NULL) {
  archive <- normalizePath(archive, mustWork = TRUE)
  stopifnot(!file.exists(root))
  work <- tempfile()
  dir.create(work)
  on.exit(unlink(work, recursive = TRUE))
  build <- file.path(work, "library")
  dir.create(build)
  old <- setwd(work)
  on.exit(setwd(old), add = TRUE, after = FALSE)
  status <- system2(file.path(R.home("bin"), "R"),
                    c("CMD", "INSTALL", "--build", shQuote(paste0("--library=", build)),
                      shQuote(archive)))
  stopifnot(status == 0)
  desc <- packageDescription(package, lib.loc = build)
  stopifnot(identical(desc$Version, version), identical(desc$License, license),
            !is.null(desc$Built), nzchar(desc$Built))
  binary <- list.files(pattern = "[.](tar[.]gz|tgz|zip)$", full.names = TRUE)
  stopifnot(length(binary) == 1L)
  binary <- normalizePath(binary)
  if (!is.null(provenance) && identical(Sys.info()[["sysname"]], "Linux")) {
    # Annotate the installed copy only. Keep source bytes and all upstream
    # DESCRIPTION fields intact, including any upstream repository metadata.
    setwd(build)
    path <- file.path(package, "DESCRIPTION")
    old_fields <- read.dcf(path)[1, ]
    common <- intersect(names(provenance), names(old_fields))
    stopifnot(!any(startsWith(common, "X-Binary-")),
              all(old_fields[common] == provenance[common]))
    provenance <- provenance[!names(provenance) %in% common]
    cat(paste(names(provenance), provenance, sep = ": "), file = path,
        sep = "\n", append = TRUE)
    meta <- file.path(package, "Meta", "package.rds")
    info <- readRDS(meta)
    info$DESCRIPTION <- c(info$DESCRIPTION, provenance)
    saveRDS(info, meta)
    utils::tar(binary, package, compression = "gzip", tar = "internal")
  }
  setwd(old)
  dir.create(root, recursive = TRUE)
  root <- normalizePath(root, winslash = "/")
  url <- paste0(if (.Platform$OS.type == "windows") "file:///" else "file://", root)
  type <- .Platform$pkgType
  directory <- sub("^file://", "", contrib.url(url, type))
  if (.Platform$OS.type == "windows") directory <- sub("^/", "", directory)
  dir.create(directory, recursive = TRUE)
  suffix <- switch(type, source = ".tar.gz", win.binary = ".zip", ".tgz")
  dest <- file.path(directory, paste0(package, "_", version, suffix))
  stopifnot(file.copy(binary, dest))
  tools::write_PACKAGES(directory, fields = "Built",
                        type = if (startsWith(type, "mac.binary")) "mac.binary" else type)
  if (!is.null(origin)) {
    db <- readRDS(file.path(directory, "PACKAGES.rds"))
    sha <- if ("sha256sum" %in% getNamespaceExports("tools")) {
      unname(tools::sha256sum(dest))
    } else {
      # Older R toolchains. Python is already required by the staging command.
      script <- "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())"
      system2("python3", c("-c", shQuote(script), shQuote(dest)), stdout = TRUE)
    }
    stopifnot(length(sha) == 1L, grepl("^[0-9a-f]{64}$", sha))
    db <- cbind(db, BinaryOrigin = origin, SHA256 = sha, Platform = R.version$platform)
    saveRDS(db, file.path(directory, "PACKAGES.rds"))
    write.dcf(db, file.path(directory, "PACKAGES"))
    con <- gzfile(file.path(directory, "PACKAGES.gz"), "wt")
    tryCatch(write.dcf(db, con), finally = close(con))
  }
  verify(url, package, version)
}

verify <- function(url, package, version) {
  Sys.setenv(RENVVV_PROVIDER_PROFILE = "custom", RENVVV_PROVIDER_URLS = url)
  repos <- Sys.getenv("RENVVV_PROVIDER_URLS")
  if (requireNamespace("renvvv", quietly = TRUE) &&
      "renvvv_providers" %in% getNamespaceExports("renvvv")) {
    providers <- renvvv::renvvv_providers(repos = character(), bioc = NA_character_)
    stopifnot(url %in% providers$repos, any(providers$providers$selected))
    repos <- providers$repos
  }
  type <- .Platform$pkgType
  index <- available.packages(repos = repos, type = type, fields = "Built")
  stopifnot(index[package, "Version"] == version, !is.na(index[package, "Built"]))
  lib <- tempfile()
  dir.create(lib)
  install.packages(package, lib = lib, repos = repos, dependencies = FALSE,
                   type = type, quiet = TRUE)
  ns <- loadNamespace(package, lib.loc = lib)
  stopifnot(read.dcf(file.path(lib, package, "DESCRIPTION"), "Version")[1, 1] == version,
            normalizePath(getNamespaceInfo(ns, "path")) == normalizePath(file.path(lib, package)))
  invisible(ns)
}

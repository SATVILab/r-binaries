source("repository.R")
args <- commandArgs(TRUE)
stopifnot(length(args) == 10L, as.character(getRversion()) == args[6])
if (args[7] != "plain") {
  stopifnot(startsWith(as.character(packageVersion("BiocVersion")), paste0(args[7], ".")))
}
origin <- switch(args[8],
  Bioconductor = paste0("https://bioconductor.org/packages/", args[7], "/bioc"),
  CRAN = "https://cloud.r-project.org", NULL)
fields <- c("X-Binary-Source" = args[8], "X-Binary-Revision" = args[9],
            "X-Binary-Source-SHA256" = args[10])
stage(args[1], args[2], args[3], args[4], args[5], origin, fields)

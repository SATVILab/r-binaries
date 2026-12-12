source("repository.R")
args <- commandArgs(TRUE)
stopifnot(length(args) == 8L, as.character(getRversion()) == args[6],
          startsWith(as.character(packageVersion("BiocVersion")), paste0(args[7], ".")))
origin <- if (args[8] == "Bioconductor") {
  paste0("https://bioconductor.org/packages/", args[7], "/bioc")
}
stage(args[1], args[2], args[3], args[4], args[5], origin)

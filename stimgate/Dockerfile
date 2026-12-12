FROM docker.io/bioconductor/bioconductor_docker:RELEASE_3_20@sha256:5053f59de1c1a79b5a05d820ba722bae62ded0c1042e547189aa0226f111ea7e AS base
USER root
ENV BIOCONDUCTOR_VERSION=3.20 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MAKEFLAGS=-j2 RENV_CONFIG_AUTOLOADER_ENABLED=FALSE
RUN if ! command -v python3; then apt-get update && apt-get install -y --no-install-recommends python3 && rm -rf /var/lib/apt/lists/*; fi

FROM base AS deps
COPY build-deps.sh restore.R /src/
RUN bash /src/build-deps.sh

FROM base
WORKDIR /opt/stimgate
COPY --from=deps /opt/stimgate/ /opt/stimgate/
COPY --from=deps /opt/tools/ /opt/tools/
COPY validate.R reference.R ./
ENV R_LIBS_USER=/opt/stimgate/library
RUN Rscript --vanilla -e 'p <- read.csv("packages.csv", colClasses="character"); stopifnot(nrow(p) == 74L, all(p$actual == p$requested), !length(find.package("CytoML", quiet=TRUE)), as.character(packageVersion("BiocVersion")) == "3.20.0", as.character(packageVersion("BiocManager", lib.loc="/opt/stimgate/library")) == "1.30.26"); for (i in seq_len(nrow(p))) stopifnot(read.dcf(file.path("library", p$package[i], "DESCRIPTION"), "Version")[1L, 1L] == p$requested[i]); loadNamespace("flowWorkspace")' && \
    R_LIBS_USER=/opt/tools Rscript --vanilla -e 'stopifnot(packageVersion("renv") == "1.3.1", requireNamespace("jsonlite"), "renvvv_install_github_release_binary" %in% getNamespaceExports("renvvv"))'

# Isolated checks of ACS and StimGate pins

[Run 49006029782](https://github.com/SATVILab/r-binaries/actions/runs/49006029782) used two digest-pinned official Bioconductor images on Linux x86_64. These are selected-package checks with the locked dependency subset already installed. Timings exclude image startup, dependency preparation, production and the final smoke checks.

| Project and target | Selected packages | Cold binary install | Offline restore | Cache hits |
|---|---|---:|---:|---:|
| ACS FAUST L4, R 4.2.3 / Bioc 3.16 / jammy | scamp 0.5.0 | 1.208 s | 5.230 s | 1/1 |
| StimGate L7, R 4.4.2 / Bioc 3.20 / noble | scamp 0.5.0, igraph 2.2.1 | 2.448 s | 3.593 s | 2/2 |

Both consumers ran disconnected with compiler guards. The first installed verified archives with renv. The second restored the selected records in a new library using their measured cache hashes in memory, without the original binary paths. No selected package failed, compiled on the consumer or changed version. The cached restore includes renv's restore checks and took longer than direct installation here. The project files retained their SHA-256 values.

The producer compiled RGLab/scamp at ef0a40b911c42b9bb5d98969d7e8da0fd9e79224 once per target after distinguishing an upstream source fallback by digest. The private test archives were 5,611,362 and 5,479,488 bytes respectively. Both consumers verified the installed Git identity, shared object and namespace. The private ACS and StimGate trial artifacts were removed. Publishing scamp requires separate review.

For igraph, the existing 5,845,419-byte Posit archive built with R 4.4.0 loaded under 4.4.2 and created a seven-vertex ring. Reuse that archive for this configuration. This check does not establish compatibility across all R patches. Neither the upstream archive nor the project locks are uploaded as release assets.

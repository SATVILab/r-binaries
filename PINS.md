# Historical Linux pin audit

Inspected 2026-12-12T10:55:04.572962+00:00.

Each row combines lockfiles requesting the same pin on the same target. A candidate passed archive checks only. A gap requires an absent exact binary, readable indexes and an exact source archive. This audit performs no installs, compilation or publication.

| R | Bioc | Ubuntu amd64 | Pin | Revision | Locks | Bioc binary HTTP | Outcome |
|---|---|---|---|---|---|---|---|
| 4.2.3 | 3.15 | unresolved | flowCore 2.10.0 | — | L6 | — | review |
| 4.2.3 | 3.15 | unresolved | cytolib 2.10.1 | — | L6 | — | review |
| 4.2.3 | 3.15 | unresolved | COMPASS 1.36.2 | — | L6 | — | review |
| 4.2.3 | 3.16 | jammy | CytoML 2.10.0 | a073fe2 | L2, L3 | 200 | binary candidate |
| 4.2.3 | 3.16 | jammy | flowWorkspace 4.10.1 | af121c6 | L2, L3, L4, L5 | 200 | binary candidate |
| 4.2.3 | 3.16 | jammy | ncdfFlow 2.44.0 | 9d6dbfa | L2, L3, L4, L5 | 200 | binary candidate |
| 4.2.3 | 3.16 | jammy | flowCore 2.10.0 | 2bb3556 | L1, L2, L3, L4, L5 | 200 | binary candidate |
| 4.2.3 | 3.16 | jammy | cytolib 2.10.1 | b293526 | L1, L2, L3, L4, L5 | 200 | binary candidate |
| 4.2.3 | 3.16 | jammy | COMPASS 1.36.2 | 920d377 | L1, L2, L3 | 200 | binary candidate |
| 4.4.2 | 3.20 | noble | CytoML 2.18.3 | fee1f6f | L7 | 404 | gap with source |
| 4.4.2 | 3.20 | noble | flowWorkspace 4.18.0 | 58cdf1d | L7 | 200 | binary candidate |
| 4.4.2 | 3.20 | noble | ncdfFlow 2.52.1 | e9b6fb5 | L7 | 200 | binary candidate |
| 4.4.2 | 3.20 | noble | flowCore 2.18.0 | b94a145 | L7 | 200 | binary candidate |
| 4.4.2 | 3.20 | noble | cytolib 2.18.2 | 77ce963 | L7 | 200 | binary candidate |
| 4.4.2 | 3.20 | noble | COMPASS 1.44.0 | 865b5b9 | L7 | 200 | binary candidate |

See [pins.json](pins.json) for source and binary URLs, HTTP results, checksums, byte counts, release branches and platform metadata. See [validation and publication notes](README.md#historical-cytometry-pins) before considering a build.

## Inputs

- [L1](https://github.com/SATVILab/CompACSCyTOFTCells/blob/8ed33b304fc75c73010a5b1abdcfc5575c6e6865/.devcontainer/renv/AnalysisACSCyTOFCytokinesTCells-flowsom_branch/renv.lock) CompACSCyTOFTCells / .devcontainer/renv/AnalysisACSCyTOFCytokinesTCells-flowsom_branch/renv.lock
- [L2](https://github.com/SATVILab/CompACSCyTOFTCells/blob/8ed33b304fc75c73010a5b1abdcfc5575c6e6865/.devcontainer/renv/DataTidyACSCyTOFCytokinesTCells-flowsom_renv_profile/renv.lock) CompACSCyTOFTCells / .devcontainer/renv/DataTidyACSCyTOFCytokinesTCells-flowsom_renv_profile/renv.lock
- [L3](https://github.com/SATVILab/CompACSCyTOFTCells/blob/8ed33b304fc75c73010a5b1abdcfc5575c6e6865/.devcontainer/renv/DataTidyACSCyTOFCytokinesTCells-main_renv_profile/renv.lock) CompACSCyTOFTCells / .devcontainer/renv/DataTidyACSCyTOFCytokinesTCells-main_renv_profile/renv.lock
- [L4](https://github.com/SATVILab/CompACSCyTOFTCells/blob/8ed33b304fc75c73010a5b1abdcfc5575c6e6865/.devcontainer/renv/DataTidyACSCyTOFFAUST-flowsom_branch/renv.lock) CompACSCyTOFTCells / .devcontainer/renv/DataTidyACSCyTOFFAUST-flowsom_branch/renv.lock
- [L5](https://github.com/SATVILab/CompACSCyTOFTCells/blob/8ed33b304fc75c73010a5b1abdcfc5575c6e6865/.devcontainer/renv/PipelineDataACSCytokines-primary_branch/renv.lock) CompACSCyTOFTCells / .devcontainer/renv/PipelineDataACSCytokines-primary_branch/renv.lock
- [L6](https://github.com/SATVILab/CompACSCyTOFTCells/blob/8ed33b304fc75c73010a5b1abdcfc5575c6e6865/.devcontainer/renv/ReportACSCyTOFTCells/renv.lock) CompACSCyTOFTCells / .devcontainer/renv/ReportACSCyTOFTCells/renv.lock — **review** declares 3.15, pins BiocVersion 3.16.0. No host selected.
- [L7](https://github.com/SATVILab/Comp24StimGate/blob/3c8376fbd7abbc45b0d2cf5c6debb70652140952/renv.lock) Comp24StimGate / renv.lock

# Maintaining the binary archive

- Read `README.md`, `AUDIT.md` and `RELEASES.md` before working on the distribution path. Keep private inventories and build candidates separate from published assets. Do not expose private sources, locks or credentials.
- Start with one measured request. Check upstream indexes and archives for the exact source revision, version, R, Bioconductor, distribution and architecture. A failed lookup is unknown. Reuse matching upstream binaries and avoid copying them here.
- Preserve the distinction between demand, verified availability and release approval. Regenerate derived reports with their scripts. Preserve existing release receipts and checksums. A successful stage or a test fixture does not authorize publication.
- Verify the source, licence, notices, authors and local changes. Record the reviewer, builder digest and toolchain. Keep a scientific validation record for analysis-sensitive changes. Run installation code without publishing credentials in an isolated builder.
- For selection changes use `python3 -m unittest test_catalogue test_pins test_selection`. For staging or promotion exercise the offline rehearsal in `RELEASES.md`, including clean reinstallation and namespace loading. State which platforms and exact package versions were exercised.

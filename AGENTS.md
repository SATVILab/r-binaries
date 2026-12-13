# Maintaining the binary archive

- Read `README.md`, `AUDIT.md` and `RELEASES.md` before working on the distribution path. This repository is public. Treat issues, PRs, Actions logs and uploaded artifacts as public. Check the CytoML publication status in `RELEASES.md` before staging. Keep unreviewed candidates outside public Actions. Do not expose private sources, locks or credentials.
- Start with one measured request. Check upstream indexes and archives for the exact source revision, version, R, Bioconductor, distribution and architecture. A failed lookup is unknown. Reuse matching upstream binaries and avoid copying them here.
- Preserve the distinction between demand, verified availability and release approval. Regenerate derived reports with their scripts. Preserve existing release receipts and checksums. A successful stage or a test fixture does not authorize publication.
- Verify the source, licence, notices, authors and local changes. Record the reviewer, builder digest and toolchain. Keep a scientific validation record for analysis-sensitive changes. Run installation code without publishing credentials in an isolated builder.
- For selection changes use `python3 -m unittest test_catalogue test_pins test_selection test_compiled test_prepare test_request`. For staging or promotion exercise the offline rehearsal in `RELEASES.md`, including clean reinstallation and namespace loading. State which platforms and exact package versions were exercised.

## Coding and review

For coding and code review, read `.agents/skills/ponytail/SKILL.md` and use full mode by default. Use ultra only when explicitly requested. Repository-specific requirements for correctness, reproducibility, security and validation take precedence.

## Engineering principles

Optimise for operational simplicity, reliability, reproducibility and
recoverability. Assume capable coding agents will maintain the
implementation. Additional implementation complexity is acceptable when
it demonstrably improves these properties or reduces human intervention.
Prefer the simplest design that achieves those outcomes. Avoid unnecessary
coupling, dependencies and failure modes. Preserve deliberate safeguards
unless they are redundant, obsolete or better addressed by a simpler design.

Keep scientific assumptions, statistical methods, data transformations
and analytical decisions transparent, independently testable and
understandable to human researchers.

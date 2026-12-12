# StimGate release staging

The separate manifest `stimgate/approved-CytoML-2.18.3.json` records
MiguelRodo’s approval for the unpatched CytoML target, subject to the
redistribution terms. It leaves the original unapproved inventory and
private rehearsal unchanged. Check the manifest against the original
request and the build recipe with `bash stimgate/approved-builder.sh --check`.

On the default branch, run **Stage one reviewed target** with that path.
Leave **upload** off for a diagnostic build. The workflow checks the gap,
builds from the pinned official base, verifies the resulting image ID, and
records the image, recipe, compiler and Git revision. It checks the binary
in two disconnected containers against the exact dependency versions,
the same 24 reference counts and independent gate checks. It also checks
for symbols from linked libraries. Review the linker command, symbol
reports, notices and the source review. The absence of a symbol alone
cannot establish permission to redistribute.

Diagnostic uploads contain only test evidence. Even with **upload** enabled,
a pending corresponding-source review blocks the verified artifact. A cleared
run retains the binary, verified receipt, exact CytoML source and corresponding
source bundle for the separate publisher. Keep the AGPLv3 licence and all
required upstream notices and source alongside any authorized binary.

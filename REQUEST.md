# Draft a binary request from a lockfile

Use Python 3.10+ and curl from this repository's root. Choose a **public package**. Live lookups disclose the requested package and repository to upstream services. Keep sensitive projects and metadata out of public logs.

```sh
python3 request.py L7 CytoML --output cytoml-draft.json
python3 request.py /path/to/renv.lock scamp --distro noble --output scamp-draft.json
```

The first argument accepts a local JSON lockfile, a [survey label](pins.json) such as `L4` or `L7`, or a public `https://raw.githubusercontent.com/OWNER/REPO/FULL_COMMIT/path/to/renv.lock` URL. Labels also verify the recorded SHA-256. No lockfile is uploaded or edited. Use a new output path each time.

The command reads the exact package version, source and R patch. It checks the Bioconductor version against the `BiocVersion` marker when present. Linux x86_64 targets follow the [lookup](lookup.py) combinations of R 4.2 / Bioconductor 3.16 / jammy, 4.4 / 3.20 / noble and 4.6 / 3.24 / resolute. For a plain R lockfile, provide one of these distributions explicitly. Omit `--builder` until the image is known, or supply its immutable `NAME@sha256:DIGEST` reference.

## Read the result

- **Exit 0** writes an unapproved manifest for a live `gap` with verified source. The JSON on standard output includes the upstream evidence. If it includes `inventory_suggestion`, review the proposed tuple and add a matching row to `current.csv` before staging. Neither inventory changes nor approval happen automatically.
- **Exit 1** prints evidence without creating a manifest. Reuse a compatible published or upstream build. Investigate `review` candidates and retry `unknown` checks when all providers are accessible. A previous survey can become stale.
- **Exit 2** means the inputs, source or destination could not be validated. Requests for private repositories, subdirectories, noncanonical origins, mutable Git pins and redirected source downloads are unsupported. A repository label such as `RSPM` alone cannot establish a CRAN origin.

Supported origins are public GitHub repositories pinned by full commit, Bioconductor software releases and named CRAN records using an official CRAN URL. Short Bioconductor commits require matching full revision evidence. For example, the historical CytoML pin uses the existing reviewed checksum and revision metadata. Source DESCRIPTION fields are read as text. The command neither extracts package trees nor runs archive code. Review the author and licence fields, bundled work, redistribution obligations, scientific impact and measured demand before following the [release guide](RELEASES.md). The manifest uses the exact public source URL and SHA-256. No package is built, approved or published by this command.

Run `python3 -m unittest test_request` for the offline request tests.

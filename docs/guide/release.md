# Web browser and data release

## Static browser

```bash
openframecat web --db openframecat.db --out site
```

`site/index.html` is a single page with no external dependencies: filterable,
sortable tables of calculations and sites, a detail view of every record and
a structure download. Open it from disk, or publish the folder with GitHub
Pages or next to the data deposit.

## Release

```bash
openframecat release --db openframecat.db --out release-v1.0 --version 1.0
```

writes the database, an extended XYZ of converged structures, JSON tables,
the record JSON Schema, the protocols with hashes, a data card, Zenodo
metadata and SHA-256 checksums. Upload the folder to Zenodo or Materials
Cloud Archive. The release refuses to package synthetic demo records.

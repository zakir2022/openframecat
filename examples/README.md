# Examples

`frameworks.json` is a starting list of N4-pocket frameworks for the first
release. Download each CIF (CURATED COFs for COFs, CoRE MOF 2024 for MOFs),
put it in `cifs/`, fill in `source` with the database identifier, then:

```bash
openframecat plan examples/frameworks.json --budget 1000 --out plan.csv
openframecat bundle examples/frameworks.json --budget 1000 --out release1 --archive
```

Large MOF cells (PCN-222 has several hundred atoms per primitive cell) cost
much more per job than COF layers; check `jobs.csv` and the atom counts
before you submit, and consider a cluster carved around the site for those.

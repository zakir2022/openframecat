# Ten-minute quickstart

This runs the whole pipeline on the synthetic demo database, so it works
before any DFT exists. The structures are real site models; the energies
are made up and every record is flagged `synthetic`.

## 1. Build the demo database

```bash
openframecat demo --db demo.db
openframecat stats --db demo.db
```

## 2. Query it

```bash
openframecat query --db demo.db --metal Co --adsorbate clean
openframecat query --db demo.db --metal Co --ground        # lowest spin state only
```

## 3. Descriptors and limiting potentials

```bash
openframecat analyze --db demo.db --out sites.csv
```

One row per (framework, site, metal): binding free energies at U = 0
(`dG_H`, `dG_COOH`, ...), limiting potentials (`U_L_HER`, `U_L_CO2RR_CO`,
`U_L_NO3RR_NH3`) and potential-determining steps.

## 4. Browse it

```bash
openframecat web --db demo.db --out site
```

Open `site/index.html` in a browser: filterable tables of calculations and
sites, and a structure download for every record.

## 5. Write the first real jobs

```bash
openframecat pilot pilot/ --archive
```

This writes the three pilot bundles (cutoff test, M–N4 reference set, U
test). Copy them to the cluster and follow [Running on the server](guide/server.md).

## In Python

```python
from openframecat import Database, site_table

db = Database("demo.db")
rows = site_table(db)
ground = db.ground_states(metal="Fe")
```

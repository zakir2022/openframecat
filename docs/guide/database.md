# The database

The database is an ASE SQLite file. One row is one calculation; the final
structure (with energy, forces and magnetic moments) is the row's atoms, and
every record field is a key-value pair, so the plain `ase db` tool works too:

```bash
ase db openframecat.db metal=Co,status=converged
```

## Ingestion

```bash
openframecat ingest release1 --db openframecat.db
```

Each finished job is read, checked and written. A record is rejected if:

- it fails the schema checks (see {doc}`../schema`), for example a converged
  record without an energy, or a total moment that differs from the imposed
  number of unpaired electrons;
- its protocol hash does not match the named protocol.

Jobs that have not run yet are reported as pending. Re-ingesting a bundle
replaces existing records with the same `job_id`, so it is safe to ingest
as results arrive.

## Querying

```python
from openframecat import Database

db = Database("openframecat.db")
db.records(metal="Fe", adsorbate="COOH", status="converged")
db.ground_states(framework="COF-366")        # lowest converged spin state per structure
db.spin_gaps(metal="Fe")                     # energies of each spin state vs the lowest
db.gas_energies()
rec, atoms = db.get("COF-366/site00-N4/Fe/clean/S2")
```

```bash
openframecat query --metal Fe --adsorbate clean --ground
openframecat stats
```

## Export

```python
db.to_extxyz("converged.extxyz", status="converged")    # for ML training
db.to_json("records.json")
```

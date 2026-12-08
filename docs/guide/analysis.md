# Analysis

`site_table` gives one row per (framework, site, metal), built from the
lowest-energy converged spin state of every structure and the gas
references in the same database:

| Column | Meaning |
|---|---|
| `ground_unpaired` | spin ground state of the clean site |
| `dG_<X>` | free energy of state *X at U = 0 relative to the clean site and the reaction's reactants |
| `U_L_<reaction>` | limiting potential (V vs RHE) |
| `PDS_<reaction>` | potential-determining step |
| `missing` | states or gas references not yet computed |

```bash
openframecat analyze --out sites.csv --ph 0
```

The thermochemistry is the computational hydrogen electrode of the shared
core library, reticore.

## Corrections

Only the common constant +0.24 eV for *H is applied by default. For a
publication pass computed zero-point and entropy corrections:

```python
from openframecat import site_table
rows = site_table(db, corrections={"*H": 0.21, "*COOH": 0.35, "*CO": 0.15})
```

Gas references in the database are electronic energies; add your gas-phase
free-energy corrections with `gas={...}` if you need them.

## Volcano plots

```python
from openframecat import volcano
volcano(rows, x="dG_H", y="U_L_HER")
volcano(rows, x="dG_COOH", y="U_L_CO2RR_CO")
```

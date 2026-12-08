# The DFT protocol

Every record in the dataset is computed with one protocol, and every record
carries the protocol's hash. Ingestion refuses a record whose hash does not
match, so an INCAR edited by hand on the server cannot slip in.

## Release protocol: `OFC-PBEU-D3-v1`

| Setting | Value | Why |
|---|---|---|
| Functional | PBE | Comparable with the large public datasets |
| Hubbard U (Dudarev, d shell) | Materials Project values: V 3.25, Cr 3.7, Mn 3.9, Fe 5.3, Co 3.32, Ni 6.2, Mo 4.38, W 6.2 eV; none for Cu and Zn | One published, widely used set instead of hand-tuned values |
| Dispersion | D3(BJ) (`IVDW = 12`) | Stacked layers and adsorbates |
| Spin | `ISPIN = 2`, total moment fixed with `NUPDOWN`, one run per spin state | Nothing is left to the SCF |
| Cutoff | 520 eV, `PREC = Accurate`, `LASPH = .TRUE.` | Checked by pilot 1 |
| Smearing | Gaussian, 0.05 eV; energies at sigma → 0 | |
| Relaxation | forces below 0.03 eV/Å (`EDIFFG = -0.03`), `EDIFF = 1e-5` | |
| k-points | Gamma-centred, n = ceil(25 Å / a); 1 along any axis with a vacuum gap above 7 Å | |
| Output | `LCHARG = .FALSE.`, `LWAVE = .FALSE.` (no charge densities for ~1,000 jobs; Bader analysis is a separate run) | Disk |
| PAW sets | `_pv` for early 3d metals (Mn, Cr, V, Ti), standard sets for Fe to Zn and main-group elements | Listed in each `job.json` |

```python
from openframecat import DEFAULT_PROTOCOL
DEFAULT_PROTOCOL.hash          # stamped on every record
DEFAULT_PROTOCOL.vasp_incar(["C", "N", "Co", "H"])
```

## Subset protocol: `OFC-R2SCAN-D3-SP-v1`

r2SCAN-D3(BJ) single points on the PBE+U geometries of a subset, with no U and
the same spin constraint. It answers how much the PBE+U spin ordering and
adsorption energies depend on U.

## Pilot test protocols

`OFC-test-ENCUT400`, `-ENCUT450`, `-ENCUT600` (cutoff convergence) and
`OFC-test-U0` (U sensitivity). They are accepted at ingestion but are not
release protocols; keep their results in a separate database.

## Changing the protocol

A protocol is frozen. To change a setting, make a new one with
`openframecat.protocol.variant(DEFAULT_PROTOCOL, "OFC-PBEU-D3-v2", encut=550.0)`,
register it, and recompute. Mixing protocols in one release defeats the
point of the dataset.

<h1 align="center">OpenFrameCat</h1>

<p align="center">
  <b>An open, consistently computed dataset of metal sites in COF and MOF catalysts, and a benchmark of universal ML potentials on them.</b>
</p>

<p align="center">
  <a href="https://github.com/zakir2022/openframecat/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/zakir2022/openframecat/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="https://pypi.org/project/openframecat/"><img alt="PyPI" src="https://img.shields.io/pypi/v/openframecat"></a>
  <a href="https://doi.org/10.5281/zenodo.24994484"><img alt="DOI" src="https://zenodo.org/badge/DOI/10.5281/zenodo.24994484.svg"></a>
  <img alt="Status" src="https://img.shields.io/badge/status-alpha-orange">
</p>

---

## Overview

Open datasets of frameworks cover gas adsorption (Open DAC) or pristine
structures (uMOF), and single-atom catalysis datasets cover graphene-like
hosts. None gives catalytic intermediates on metal sites in frameworks with
explicit spin states, all computed the same way.

**OpenFrameCat** is that dataset, and the software that builds it:

```
framework CIFs ─► site models     ─► sampling plan ─► VASP job bundles ─► cluster
                  (sites, metals,      (budget,          (Slurm / PBS,
                   intermediates,       spin trimming)    restarts, NELECT)
                   spin states)
cluster ─► ingestion ─► database ─► descriptors, U_L ─► ML benchmark ─► web browser + release
           (schema +    (ASE db)    (CHE, ground       (energies, spin
            protocol                 spin states)       blindness, ranking)
            hash checks)
```

The first release covers N4 sites with Mn, Fe, Co, Ni, Cu and Zn, every HER,
CO2RR → CO and NO3RR → NH3 intermediate, every plausible spin state, about
1,000 relaxations under one PBE+U-D3(BJ) protocol.

## Features

| Stage | What OpenFrameCat does |
|---|---|
| **Protocol** | One frozen DFT protocol with a content hash stamped on every record; r2SCAN subset protocol; pilot test protocols for cutoff and U |
| **Sampling** | Enumerates (framework, site, metal, intermediate, spin) jobs (site finding from reticore) and trims them to a budget with explicit, reported rules |
| **Job bundles** | Self-contained VASP folders with Slurm and PBS array scripts, POTCAR and NELECT built on the server, restarts from CONTCAR, DONE/FAILED markers |
| **Database** | Schema-checked ASE database; rejects records with a wrong protocol hash or an inconsistent magnetic moment; ground spin states and spin gaps |
| **Analysis** | Binding free energies, limiting potentials and potential-determining steps per site; volcano plots |
| **ML benchmark** | MACE-MP, UMA, ORB or any MACE model file: adsorption-energy errors by metal, spin-state blindness, site-ranking correlation; fine-tuning splits |
| **Publishing** | Static, dependency-free web browser; release folder with data card, JSON Schema, Zenodo metadata and checksums |

## Installation

```bash
pip install openframecat            # also installs reticore, the shared core library
pip install "openframecat[plot]"    # adds matplotlib for volcano and parity plots
```

OpenFrameCat 0.1.0 is an early (alpha) release; interfaces may still change.

## Quick start

```bash
openframecat demo --db demo.db                 # synthetic demo data, runs anywhere
openframecat analyze --db demo.db --out sites.csv
openframecat web --db demo.db --out site       # open site/index.html

openframecat pilot pilot/ --archive            # the first real DFT jobs
openframecat ingest pilot/02-reference --db openframecat.db
```

```python
from openframecat import Database, site_table, volcano

db = Database("openframecat.db")
rows = site_table(db)
volcano(rows, "dG_H", "U_L_HER")
```

## Data

Every job input sent to the cluster is in [`data/`](data/README.md), and the outputs are added
after each run, so any record can be checked or rerun. POTCARs are never included (VASP licence).

## Documentation

The manual (installation, quickstart, user guide, tutorials, worked example,
API reference and FAQ) is in [`docs/`](docs/index.md) and builds with Sphinx.

## Citation

If OpenFrameCat or its data helps your research, please cite it:

> Zakir Ullah. *OpenFrameCat: an open dataset of metal sites in framework
> catalysts*. Zenodo. https://doi.org/10.5281/zenodo.24994484

```bibtex
@software{openframecat,
  author    = {Ullah, Zakir},
  title     = {OpenFrameCat: an open dataset of metal sites in framework catalysts},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24994484},
  url       = {https://doi.org/10.5281/zenodo.24994484}
}
```

This DOI always points to the latest version; each release also has its own
DOI on Zenodo. GitHub's "Cite this repository" button gives the same from
[CITATION.cff](CITATION.cff).

## Contributing and support

Bug reports, questions and pull requests are welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md) for how to report a problem, set up a
development install and run the tests, and the [code of conduct](CODE_OF_CONDUCT.md).

## License

Code: MIT. Data releases: CC BY 4.0.

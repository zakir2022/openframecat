# Changelog

All notable changes to OpenFrameCat are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/).

## [Unreleased]

### Added
- Zenodo DOI (10.5281/zenodo.24994484) in the README badge, citation section and `CITATION.cff`.

## [0.1.0] - 2026-12-08

First public release.

### Added
- Site models (site finding, metalation, intermediates, spin states) are built directly on reticore, so reticore is the only scientific dependency besides ASE and NumPy
- Code of conduct, support section and issue templates for the public repository.
- Frozen, hashed DFT protocol (`OFC-PBEU-D3-v1`), r2SCAN subset protocol and pilot test protocols
- Sampling plan from reticore site models with budget trimming and a report of what was dropped
- Self-contained VASP job bundles with Slurm and PBS array scripts, POTCAR/NELECT handling and restarts
- Schema-checked ASE database with ingestion, queries, ground spin states and spin gaps
- Site table with binding free energies and limiting potentials (HER, CO2RR, NO3RR)
- ML-potential benchmark: adsorption energies, spin-state blindness, site ranking; fine-tuning splits
- Static web browser, data release packaging with data card, Zenodo metadata and checksums
- Pilot bundles: cutoff convergence, M–N4 reference set, U sensitivity
- Active learning (`openframecat next`, `openframecat.active`): grows the data set in rounds, choosing the structures a Gaussian-process model of adsorption energies is least sure about, diverse and within a job budget; clean sites and gas references come first
- Fine-tuned baselines (`openframecat finetune`, `openframecat.finetune`): export the records split by structure, with a held-out metal, and write a MACE fine-tuning bundle for the server
- Manual with quickstart, user guide, four tutorials and a worked example

### Changed
- Depends on reticore 0.4.0 from PyPI (no vendored wheel); the generated QuantumATK pilot inputs under `data/pilot_atk/` are refreshed for it.

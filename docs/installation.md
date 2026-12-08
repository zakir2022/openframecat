# Installation

OpenFrameCat needs Python 3.11 or newer. It depends on reticore, ASE and
NumPy; everything else is optional.

## pip

```bash
pip install git+https://github.com/zakir2022/reticore.git
pip install git+https://github.com/zakir2022/openframecat.git
pip install "openframecat[plot]"      # volcano and parity plots (matplotlib)
```

Once both packages are on PyPI this becomes `pip install openframecat`.

## conda

```bash
conda create -n ofc -c conda-forge python=3.12 ase numpy matplotlib
conda activate ofc
pip install git+https://github.com/zakir2022/reticore.git
pip install git+https://github.com/zakir2022/openframecat.git
```

## ML potentials (benchmark only)

Install the package of the model you want to test. None is required.

| Model | Install | Name in OpenFrameCat |
|---|---|---|
| MACE-MP | `pip install mace-torch` | `mace-mp` |
| Any MACE file (fine-tuned, MOF-specific) | `pip install mace-torch` | `mace:<path>` |
| UMA | `pip install fairchem-core` (model access needs a Hugging Face login) | `uma` |
| ORB | `pip install orb-models` | `orb` |

## Development

```bash
git clone https://github.com/zakir2022/openframecat.git
cd openframecat
pip install -e ".[dev,docs]"
pytest
sphinx-build docs docs/_build/html
```

## On the DFT server

Nothing from this package is needed on the server. A job bundle carries its
own shell scripts; they need `bash`, `python3` (standard library only) and
VASP.

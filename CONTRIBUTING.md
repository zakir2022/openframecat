# Contributing to OpenFrameCat

Bug reports, new framework structures, ML-potential benchmarks and pull
requests are welcome.

## Reporting issues

Please open an [issue](https://github.com/zakir2022/openframecat/issues) and include:

- the OpenFrameCat version (`openframecat --version`) and Python version,
- the command or script you ran,
- for a dataset record, its job id and protocol name,
- the expected and actual behaviour.

## Development setup

```bash
git clone https://github.com/zakir2022/openframecat.git
cd openframecat
pip install ci/wheels/*.whl   # shared core (reticore), until it is on PyPI
pip install -e ".[dev]"
```

## Before opening a pull request

```bash
ruff check src tests
pytest -q
```

- Add or update tests in `tests/` for any change in behaviour.
- Do not change a released protocol. A new protocol gets a new name and its
  results go in a new database.
- Inputs under `data/` are generated, not hand-written; `tests/test_data.py`
  checks they match the code byte for byte.
- Add a line to the `[Unreleased]` section of `CHANGELOG.md`.

Continuous integration runs the same checks on Python 3.11, 3.12 and 3.13.

## Getting help

Questions about using OpenFrameCat are welcome as
[GitHub issues](https://github.com/zakir2022/openframecat/issues); please search the
existing ones first. For anything you would rather not post publicly, email the
maintainer, Zakir Ullah (azazay1@gmail.com).

## Code of conduct

Everyone taking part in this project is expected to follow the
[code of conduct](CODE_OF_CONDUCT.md).

"""Fine-tuned baselines: train MACE on the OpenFrameCat records themselves.

The benchmark measures universal potentials as they come. A fine-tuned
baseline answers the follow-up question the data set exists for: how much
does a model gain from consistently computed metal-site data, and does that
gain carry over to a metal it never saw? :func:`write_finetune` exports the
converged records as a training set (whole structures, all their relaxation
frames stay in one set; ``hold_out`` keeps a metal or framework out for
testing transfer) and writes a MACE fine-tuning bundle for the server with
:mod:`reticore.ml.finetune`. Benchmark the result like any other model:
``openframecat benchmark --model mace:<trained model file>``.

Needs reticore 0.4 or later.
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path


def _structure(a) -> str:
    jid = str(a.info.get("job_id", ""))
    return jid.rsplit("/", 1)[0] if "/" in jid else jid


def export_dataset(
    db,
    outdir: str | Path,
    hold_out: Mapping[str, Iterable[str]] | None = None,
    valid: float = 0.1,
    test: float = 0.1,
    seed: int = 0,
) -> dict:
    """Converged records as ``train/valid/test.extxyz`` (+ manifest), split by structure.

    ``hold_out`` puts every record whose field matches into the test set, e.g.
    ``{"metal": ["Cu"]}``; ``test`` is then 0 unless given.
    """
    from reticore.ml.data import read_frames, write_dataset

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "records.extxyz"
        if db.to_extxyz(path, status="converged") == 0:
            raise ValueError("no converged records with structures in the database")
        frames = read_frames(path, "extxyz")
    for a in frames:
        a.info["source"] = "openframecat"
        a.info["config_type"] = str(a.info.get("kind", "site"))
    return write_dataset(
        frames, outdir, valid=valid, test=0.0 if hold_out and test == 0.1 else test,
        group=_structure, hold_out=hold_out, seed=seed,
    )


def write_finetune(
    db,
    outdir: str | Path,
    hold_out: Mapping[str, Iterable[str]] | None = None,
    seeds: Iterable[int] = (0, 1, 2),
    scheduler=None,
    **config,
) -> Path:
    """Export the data set and write the fine-tuning bundle; return the bundle folder.

    ``config`` goes to :class:`reticore.ml.finetune.FinetuneConfig`
    (``foundation_model``, ``device``, ``max_num_epochs``, ``E0s``, ...).
    """
    from reticore.ml.finetune import FinetuneConfig, write_finetune_bundle

    out = Path(outdir)
    export_dataset(db, out / "dataset", hold_out=hold_out)
    return write_finetune_bundle(out / "dataset", out / "bundle", FinetuneConfig(**config),
                                 seeds=tuple(seeds), name="ofc_ft", scheduler=scheduler)

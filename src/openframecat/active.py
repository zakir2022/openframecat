"""Active learning: spend the DFT budget on the calculations that teach the most.

Instead of trimming the plan by fixed rules only (:func:`~openframecat.sampling.trim`),
the data set is grown in rounds. After each round a Gaussian-process model
of the adsorption energies (``E(*X) - E(*) - ref(X)``, ground spin state) is
fitted on the structures computed so far, and the next round takes the
structures it is least sure about, spread over the descriptor space and
limited by a job budget. Every spin state of a chosen structure is run, and
its clean site and the gas references come first.

The first round has no model: it picks a diverse set by descriptors alone
(farthest-point sampling).

Descriptors (one row per structure, spin excluded): metal atomic number,
period, group, d-electron count at its oxidation state, oxidation state,
largest spin option, the adsorbate (one-hot), the site kind and the
framework (one-hot). They are deliberately simple and cheap; the model
needs no DFT input other than the labels.

Needs reticore 0.4 or later (``reticore.ml``) and scikit-learn.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from .sampling import Job

_FIRST_TM_Z = {4: 21, 5: 39, 6: 71}  # first group-3 element counted per period (Lu for 6)


def metal_descriptors(symbol: str, oxidation_state: int | None) -> dict[str, float]:
    """Z, period, group and d-electron count for a d-block metal.

    >>> metal_descriptors("Fe", 2)["d_electrons"]
    6.0
    """
    from ase.data import atomic_numbers

    z = atomic_numbers[symbol]
    period = 4 if z <= 36 else 5 if z <= 54 else 6
    group = z - _FIRST_TM_Z[period] + 3 if z >= _FIRST_TM_Z[period] else 2
    ox = 2 if oxidation_state is None else oxidation_state
    return {"Z": float(z), "period": float(period), "group": float(group),
            "d_electrons": float(max(group - ox, 0)), "oxidation_state": float(ox)}


def structures(jobs: Sequence[Job]) -> dict[str, list[Job]]:
    """Site jobs grouped by structure (``model_id``: everything but the spin)."""
    out: dict[str, list[Job]] = {}
    for j in jobs:
        if j.kind == "site":
            out.setdefault(j.model_id, []).append(j)
    return out


def featurize(
    groups: dict[str, list[Job]], vocab: dict | None = None
) -> tuple[np.ndarray, list[str], dict]:
    """Descriptor matrix for each structure in ``groups`` (in order), names and vocabulary.

    Pass the returned ``vocab`` again to featurize new structures in the same columns.
    """
    firsts = [g[0] for g in groups.values()]
    if vocab is None:
        vocab = {
            "adsorbate": sorted({j.adsorbate for j in firsts}),
            "site_kind": sorted({j.site_kind for j in firsts}),
            "framework": sorted({j.framework for j in firsts}),
        }
    names = ["Z", "period", "group", "d_electrons", "oxidation_state", "max_unpaired"]
    names += [f"ads={a or '*'}" for a in vocab["adsorbate"]]
    names += [f"site={s}" for s in vocab["site_kind"]]
    names += [f"fw={f}" for f in vocab["framework"]]
    rows = []
    for g in groups.values():
        j = g[0]
        d = metal_descriptors(j.metal, j.oxidation_state)
        row = [d[k] for k in names[:5]] + [float(max(x.unpaired or 0 for x in g))]
        row += [float(j.adsorbate == a) for a in vocab["adsorbate"]]
        row += [float(j.site_kind == s) for s in vocab["site_kind"]]
        row += [float(j.framework == f) for f in vocab["framework"]]
        rows.append(row)
    return np.array(rows, float).reshape(len(rows), len(names)), names, vocab


@dataclass
class Round:
    """The next batch of jobs and why they were chosen."""

    jobs: list[Job]
    report: dict = field(default_factory=dict)


def propose_next(
    plan: Sequence[Job],
    db=None,
    budget: int = 200,
    strategy: str = "uncertainty",
    goal: str = "min",
    min_labels: int = 8,
    diversity: float = 0.5,
    seed: int = 0,
) -> Round:
    """Choose the next jobs from ``plan`` that are not yet in ``db``.

    ``budget`` is the number of jobs (each spin state is one job).
    ``strategy`` is passed to :func:`reticore.ml.select`: ``"uncertainty"``
    builds the most accurate model for the whole space (the data set's aim);
    ``"ei"`` or ``"ucb"`` with ``goal`` hunt the strongest or weakest
    binders. Missing gas references and the clean site of every chosen
    structure are added first and count against the budget.
    """
    from reticore.ml import select

    from .benchmark import adsorption_energies

    done = set()
    labels: dict[str, float] = {}
    if db is not None:
        done = {r.job_id for r in db.records()}
        energies = {r.job_id: r.energy for r in db.records(status="converged")}
        ads = adsorption_energies(db, energies, db.gas_energies())
        labels = {jid.rsplit("/", 1)[0]: e for jid, e in ads.items()}

    chosen: list[Job] = [j for j in plan if j.kind == "gas" and j.job_id not in done]
    room = budget - len(chosen)
    groups = structures(plan)
    # the clean-site structure of each (framework, site, metal)
    clean_of = {k.rsplit("/", 1)[0]: k for k, g in groups.items() if not g[0].adsorbate}

    def _clean_key(model_id: str) -> str:
        return clean_of.get(model_id.rsplit("/", 1)[0], "")

    todo = {k: [j for j in g if j.job_id not in done] for k, g in groups.items()}
    todo = {k: g for k, g in todo.items() if g}
    cand = {k: g for k, g in todo.items() if groups[k][0].adsorbate}
    report: dict = {"labelled_structures": len(labels), "budget": budget,
                    "gas_jobs": len(chosen), "strategy": strategy}

    if not cand:
        clean = [j for g in todo.values() for j in g][: max(room, 0)]
        report["note"] = "no adsorbate structures left"
        return Round(chosen + clean, report)

    _, names, vocab = featurize(groups)
    keys = list(cand)
    X, _, _ = featurize({k: cand[k] for k in keys}, vocab)
    labelled = [k for k in labels if k in groups]
    if len(labelled) < min_labels:
        mean, std = np.zeros(len(keys)), np.ones(len(keys))
        X_train = None
        report["mode"] = f"cold start (< {min_labels} labels): diverse descriptors"
        strategy_used = "uncertainty"
        diversity_used = 1.0
    else:
        from reticore.ml.tabular import GPRegressor

        Xl, _, _ = featurize({k: groups[k] for k in labelled}, vocab)
        yl = np.array([labels[k] for k in labelled])
        model = GPRegressor(target="E_ads", feature_names=tuple(names), seed=seed,
                            n_restarts=2).fit(Xl, yl)
        mean, std = model.predict(X)
        X_train = Xl
        report["mode"] = "model"
        if len(labelled) >= 10:
            cv = model.cross_validate(Xl, yl, n_splits=min(5, len(labelled)))
            report["cv"] = {k: cv[k] for k in ("n", "mae", "rmse", "r2", "spearman")}
            if "calibration" in cv:
                report["cv"]["uncertainty_spearman"] = cv["calibration"]["spearman"]
        strategy_used, diversity_used = strategy, diversity

    # clean sites shared by several candidates are charged once: select greedily,
    # then drop the already-paid clean jobs from the cost of the rest
    picked, spent, paid = [], 0, set()
    order = select(mean, std, n=len(keys), strategy=strategy_used, goal=goal, X=X,
                   X_train=X_train, diversity=diversity_used)
    for k_idx, score in zip(order.indices, order.scores, strict=True):
        k = keys[k_idx]
        ck = _clean_key(k)
        c = len(cand[k]) + (0 if ck in paid else len(todo.get(ck, [])))
        if spent + c > room:
            continue
        picked.append((k, score, float(mean[k_idx]), float(std[k_idx])))
        spent += c
        paid.add(ck)
    clean_jobs = [j for ck in paid for j in todo.get(ck, [])]
    ads_jobs = [j for k, *_ in picked for j in cand[k]]
    report.update({
        "chosen_structures": [
            {"structure": k, "score": s, "predicted_E_ads": m, "std": sd} for k, s, m, sd in picked
        ],
        "clean_site_jobs": len(clean_jobs),
        "adsorbate_jobs": len(ads_jobs),
        "jobs": len(chosen) + len(clean_jobs) + len(ads_jobs),
        "remaining_structures": len(cand) - len(picked),
    })
    return Round(chosen + clean_jobs + ads_jobs, report)

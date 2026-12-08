# ML-potential benchmark

The benchmark asks three questions on exactly the structures the DFT used.

**Energies.** How well does the potential reproduce adsorption energies,
E(*X) − E(*) − E(X), with gas references built from H2, H2O, CO and NH3?
Absolute energies are not compared because ML potentials and DFT differ by
per-element offsets. Reported as MAE, RMSE, maximum and mean signed error,
overall and per metal.

**Spin states.** Universal potentials take no spin input, so one geometry
gets one energy whatever the spin. The benchmark reports how much of the DFT
spin-state energy spread is hidden (`mean_hidden_spin_error`), and for
structures whose spin states differ by more than 0.1 eV, how often the ML
energies of the separately relaxed spin geometries pick the DFT ground state
(`ground_state_accuracy`) or cannot tell them apart at all
(`ground_state_unresolved`).

**Site ranking.** Screening only needs the order of sites. Spearman
correlation and top-5 overlap on a descriptor (default *H).

```bash
openframecat benchmark --model mace-mp --out mace-mp.json
openframecat benchmark --model uma --out uma.json
openframecat benchmark --model mace:my-finetuned.model --metal Cu
```

```python
from openframecat.benchmark import run_benchmark, parity_plot
res = run_benchmark(db, "mace-mp")
parity_plot(res)
```

To fine-tune and test transfer, hold out a metal or a framework:

```python
from openframecat.benchmark import split_for_finetuning
split_for_finetuning(db, "split", by="metal", test=["Cu"])
```

See {doc}`../tutorials/02-finetune-split` and
{doc}`../tutorials/04-worked-example-ml-failure`.

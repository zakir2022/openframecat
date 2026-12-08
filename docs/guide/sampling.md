# Sampling plan

## What is enumerated

For each framework, reticore finds the anchoring sites, merges equivalent
ones, places each metal, adds every intermediate of each reaction and lists
the plausible spin states. OpenFrameCat turns that into one job per
(framework, site, metal, intermediate, spin):

```text
<framework>/site00-N4/<metal>/<state>/S<unpaired>      e.g. COF-366/site00-N4/Co/COOH/S2
```

States shared by several reactions (the clean site) are generated once.
Gas references (H2, H2O, CO2, CO, HNO3, NH3) are added to every plan.

The first release covers N4 pockets with the 3d family Mn, Fe, Co, Ni, Cu
and Zn(II) as a closed-shell control, and the HER, CO2RR → CO and
NO3RR → NH3 pathways.

## Framework list

A JSON or CSV file:

```json
[
  {"name": "COF-366", "path": "cifs/COF-366.cif", "source": "CURATED-COFs:<id>", "family": "porphyrin COF"},
  {"name": "PCN-222", "path": "cifs/PCN-222.cif", "source": "CoRE MOF 2024:<refcode>", "family": "porphyrin MOF"}
]
```

Paths are relative to the list file. A starting list of candidate
frameworks is in `examples/frameworks.json`; fill in the CIF paths and
source identifiers from the database you download them from.

## Fitting a budget

The full space is large. `trim` applies four rules in order and reports
what each one dropped, so the paper can state exactly what was computed:

1. gas references are always kept;
2. `max_priority` drops low-priority states (the NO3RR tail goes first);
3. `spins_per_state` keeps the N lowest spin states per structure by
   ML-prescreened energy, or the highest and lowest spin if no energies are
   given (they bracket the ground state);
4. whole (framework, site, metal) blocks are dropped from the end of the list
   until the plan fits, so every kept site stays complete.

```bash
openframecat plan frameworks.json --budget 1000 --spins-per-state 2 --out plan.csv
```

With six metals and two spin states per structure, one N4 site costs about
140 jobs, so a 1,000-job first release covers about seven frameworks.

## Active learning: choosing each round from what has been computed

Instead of fixing the whole plan in advance, the data set can grow in rounds,
each spent where it teaches the most:

```bash
openframecat next frameworks.json --db openframecat.db --jobs 200 --out round_03
```

1. The plan is built as for `openframecat plan`, with `--spins-per-state`.
2. Gas references that are missing come first. Then, for each candidate
   structure (framework, site, metal, intermediate), every spin state runs
   together with the clean site it needs.
3. In the first round there are no labels, so the structures are spread over
   the descriptor space (metal Z, period, group, d-electron count, oxidation
   state, spin options, intermediate, site kind, framework).
4. From then on a Gaussian process is fitted on the adsorption energies
   computed so far (`E(*X) - E(*) - ref(X)`, ground spin state). The round takes the
   structures it is least sure about, spread out so the batch has no near
   duplicates, until the job budget is used. The JSON report gives the
   cross-validated error of the model, and how well its uncertainty ranks its
   errors, so you can see when more rounds stop paying off.

`--strategy ei --goal min` hunts the strongest binders instead of improving
the model everywhere. That suits a screening study, not a data set.

On the synthetic demo database, three rounds of 60 jobs (35 labelled
structures) gave a cross-validated R² of 0.88 for adsorption energies, and
a rank correlation of 0.80 between the model's uncertainty and its error.

## Fine-tuned baselines

```bash
openframecat finetune --db openframecat.db --out ft_cu --hold-out metal=Cu
```

This exports the converged records as `train/valid/test.extxyz`. All
relaxation frames of one structure stay in one set, and Cu goes entirely to the
test set to measure transfer to an unseen metal. It also writes a MACE
fine-tuning bundle with three seeds (`reticore.ml.finetune`). After training,
benchmark the models like any other: `openframecat benchmark --model mace:ft_cu/bundle/ofc_ft_s0/model/<file>.model`.

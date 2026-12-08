# OpenFrameCat

An open, consistently computed dataset of single metal sites in covalent and
metal-organic frameworks, and a benchmark of how universal ML potentials do
on them.

OpenFrameCat is also the software that builds the dataset: it plans the
calculations, writes job bundles for a DFT cluster, reads the results into a
schema-checked database, derives binding free energies and limiting
potentials, benchmarks ML potentials, and publishes the data with a static
web browser and a data card. Site finding, metalation and the
thermochemistry come from [reticore](https://github.com/zakir2022/reticore).

```{toctree}
:maxdepth: 1
:caption: Getting started

installation
quickstart
```

```{toctree}
:maxdepth: 1
:caption: User guide

guide/protocol
guide/sampling
guide/server
guide/database
guide/analysis
guide/benchmark
guide/release
```

```{toctree}
:maxdepth: 1
:caption: Tutorials

tutorials/01-query-and-volcano
tutorials/02-finetune-split
tutorials/03-add-sites
tutorials/04-worked-example-ml-failure
```

```{toctree}
:maxdepth: 1
:caption: Reference

schema
api
faq
```

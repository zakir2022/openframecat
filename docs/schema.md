# Record schema (data dictionary)

Schema version 1.0. One record is one relaxation of one structure in one spin
state under one protocol. The JSON Schema is written into every release as
`schema.json`.

```{eval-rst}
.. autoclass:: openframecat.schema.Record
   :members:
   :undoc-members:
   :exclude-members: key_value_pairs, data, state
```

## Checks applied at ingestion

```{eval-rst}
.. autofunction:: openframecat.schema.validate
```

- `job_id`, `kind`, `status` present and valid;
- converged records have an energy and a residual force;
- site records name the framework, site kind, metal and spin;
- the total magnetic moment matches the imposed number of unpaired electrons
  within 0.1 μB;
- the protocol hash matches the named protocol.

# FAQ and common failures

**A job ends with `FAILED`.** Look at `vasp.out` and the `restartN/` folders.
Common causes: SCF not converging for a high-spin state (try
`ALGO = All` and a smaller `AMIX` in a new protocol variant, never by editing
the INCAR), or the walltime ran out (raise it and resubmit; `DONE` jobs are
skipped).

**Ingestion rejects records with "protocol hash".** The INCAR or protocol
was changed after the bundle was written, or the bundle came from another
package version. Rebuild the bundle.

**"total moment does not match".** With `NUPDOWN` fixed, VASP returns the
imposed moment. A mismatch usually means `NUPDOWN` was dropped from the
INCAR or the run is from a different job.

**`missing` is not empty in the site table.** A state or gas reference has
no converged spin state yet. The row is kept and its limiting potentials are
left out rather than guessed.

**Which spin state is the ground state?** The lowest converged one among
those computed. A state that was trimmed from the plan cannot be the ground
state, so check `trim`'s report before drawing conclusions.

**POTCAR not found.** Set `VASP_PP_PATH` to the folder that contains
`potpaw_PBE/`. The PAW set for each element is listed in `job.json` and in
{doc}`guide/protocol`.

**Can I use Quantum ESPRESSO or CP2K?** The parsers read QE output, and the
shared core writes QE and CP2K inputs, but the release protocol is VASP.
Results from another code are a different protocol and belong in a separate
database.

**The tutorials show synthetic data.** They run on the demo database so they
work on a laptop. Replace `make_demo_db("demo.db")` with
`Database("openframecat.db")`.

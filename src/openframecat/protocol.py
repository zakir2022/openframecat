"""The single DFT protocol every OpenFrameCat calculation uses.

A dataset is only useful if every number in it was computed the same way. The
protocol is therefore a frozen object with a content hash: each record in the
database stores the hash of the protocol it was run with, and ingestion
refuses records whose hash does not match the release protocol.

Defaults (``OFC-PBEU-D3-v1``):

* PBE + Hubbard U (Dudarev) on 3d metals, Materials Project U values so the
  numbers are directly comparable with the largest public inorganic dataset.
* Grimme D3(BJ) dispersion.
* Spin polarised, total moment fixed with ``NUPDOWN`` (one calculation per
  spin state; nothing is left to the SCF to decide).
* 520 eV plane-wave cutoff, Gaussian smearing 0.05 eV, forces to 0.03 eV/A.
* Gamma-centred k-points at a length density of 25 A (1 along vacuum axes).

The :class:`Protocol` class, U values and PAW-set table live in the shared
core library (``reticore.protocol``); this module holds the OpenFrameCat
protocol instances.

An optional r2SCAN-D3(BJ) single-point protocol (``OFC-R2SCAN-D3-SP-v1``) is
run on a subset to check spin ordering and adsorption energies.
"""

from __future__ import annotations

from reticore.protocol import (  # noqa: F401
    MP_U_VALUES,
    POTCARS,
    R2SCAN_D3BJ,
    Protocol,
    variant,
)

DEFAULT_PROTOCOL = Protocol(
    name="OFC-PBEU-D3-v1",
    # No CHGCAR for ~1,000 relaxations (about 50 MB each); Bader runs are separate.
    incar={"LCHARG": ".FALSE."},
    description=(
        "Relaxation protocol for every OpenFrameCat record: PBE+U (Dudarev, Materials "
        "Project U), D3(BJ), fixed total moment per spin state, 520 eV, 0.03 eV/A."
    ),
)

R2SCAN_SP_PROTOCOL = Protocol(
    name="OFC-R2SCAN-D3-SP-v1",
    functional="R2SCAN",
    hubbard_u={},
    incar={"NSW": 0, "IBRION": -1, "LMAXMIX": 4},
    description=(
        "Single points on PBE+U geometries for a subset: r2SCAN-D3(BJ), no U, same "
        "cutoff, k-points and spin constraint. Used to check spin ordering and energies."
    ),
)

ATK_PROTOCOL = variant(
    DEFAULT_PROTOCOL,
    "OFC-ATK-PBEU-D3-v1",
    "QuantumATK counterpart of OFC-PBEU-D3-v1: LCAO (PseudoDojo Medium), PBE + U on the "
    "metal d shell (Materials Project values, Dual), D3, spin from initial moments (no "
    "fixed total moment: the reached moment is recorded), forces to 0.03 eV/A. Its "
    "energies are not comparable with VASP records.",
    code="atk",
)

PROTOCOLS = {p.name: p for p in (DEFAULT_PROTOCOL, R2SCAN_SP_PROTOCOL, ATK_PROTOCOL)}


def engine_of(protocol: Protocol) -> str:
    """The DFT code a protocol runs with (``"vasp"`` or ``"atk"``)."""
    return protocol.code


#: Protocols for the pilot tests (cutoff convergence and U sensitivity). They are
#: accepted at ingestion but are not release protocols.
TEST_PROTOCOLS: dict[str, Protocol] = {}
for _e in (400, 450, 600):
    TEST_PROTOCOLS[f"OFC-test-ENCUT{_e}"] = variant(
        DEFAULT_PROTOCOL, f"OFC-test-ENCUT{_e}", f"Cutoff test: ENCUT = {_e} eV", encut=float(_e))
TEST_PROTOCOLS["OFC-test-U0"] = variant(
    DEFAULT_PROTOCOL, "OFC-test-U0", "U sensitivity: plain PBE-D3(BJ), no Hubbard U",
    hubbard_u={})


def get_protocol(name_or_protocol: str | Protocol | None) -> Protocol:
    if name_or_protocol is None:
        return DEFAULT_PROTOCOL
    if isinstance(name_or_protocol, Protocol):
        return name_or_protocol
    known = {**PROTOCOLS, **TEST_PROTOCOLS}
    if name_or_protocol not in known:
        raise KeyError(f"Unknown protocol {name_or_protocol!r}; choose from {sorted(known)}")
    return known[name_or_protocol]


def all_protocols() -> dict[str, Protocol]:
    return {**PROTOCOLS, **TEST_PROTOCOLS}

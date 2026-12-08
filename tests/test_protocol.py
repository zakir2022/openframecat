from openframecat.protocol import (
    DEFAULT_PROTOCOL,
    R2SCAN_SP_PROTOCOL,
    TEST_PROTOCOLS,
    Protocol,
    get_protocol,
    variant,
)


def test_hash_is_stable_and_sensitive():
    assert DEFAULT_PROTOCOL.hash == Protocol.from_dict(DEFAULT_PROTOCOL.to_dict()).hash
    assert variant(DEFAULT_PROTOCOL, "x", encut=600.0).hash != DEFAULT_PROTOCOL.hash
    assert len({p.hash for p in TEST_PROTOCOLS.values()}) == len(TEST_PROTOCOLS)


def test_ldau_tags_follow_species_order():
    tags = DEFAULT_PROTOCOL.vasp_incar(["C", "N", "Co", "H"])
    assert tags["LDAU"] == ".TRUE."
    assert tags["LDAUL"] == "-1 -1 2 -1"
    assert tags["LDAUU"] == "0 0 3.32 0"
    assert tags["IVDW"] == 12


def test_no_u_for_closed_shell_metals():
    tags = DEFAULT_PROTOCOL.vasp_incar(["C", "N", "Zn", "H"])
    assert "LDAU" not in tags


def test_r2scan_single_point():
    tags = R2SCAN_SP_PROTOCOL.vasp_incar(["C", "Fe"])
    assert tags["METAGGA"] == "R2SCAN" and "GGA" not in tags
    assert tags["NSW"] == 0 and "LDAU" not in tags
    assert abs(tags["VDW_A2"] - 5.73083694) < 1e-8


def test_get_protocol():
    assert get_protocol(None) is DEFAULT_PROTOCOL
    assert get_protocol("OFC-test-U0").hubbard_u == {}

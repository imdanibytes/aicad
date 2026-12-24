"""W3 Task 2 fuzz: a conductor's rating is monotone non-increasing in ambient, loaded cores and grouping, and a
socket holds a ferrule exactly when its size lies in the socket's wire range and under its ferrule limit."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.wiring.ampacity import rated_amps
from aicad.kits.wiring.cable_catalogue import CABLES, TERMINALS
from aicad.kits.wiring.device_sockets import SOCKETS

specs = st.sampled_from(sorted(CABLES))
ambient = st.floats(min_value=0, max_value=70, allow_nan=False)


@given(specs, ambient, ambient, st.integers(1, 61), st.sampled_from([1.0, 0.8]))
def test_rating_is_monotone_in_ambient(name, a, b, loaded, grouped):
    a1, a2 = sorted((a, b))
    r1 = rated_amps(CABLES[name], ambient=a1, loaded=loaded, grouped=grouped)
    r2 = rated_amps(CABLES[name], ambient=a2, loaded=loaded, grouped=grouped)
    assert r2 is None or (r1 is not None and r2.amps <= r1.amps + 1e-9)


@given(specs, ambient, st.integers(1, 61), st.integers(1, 61), st.sampled_from([1.0, 0.8]))
def test_more_loaded_cores_and_grouping_never_raise_it(name, a, n1, n2, grouped):
    lo, hi = sorted((n1, n2))
    few = rated_amps(CABLES[name], ambient=a, loaded=lo)
    many = rated_amps(CABLES[name], ambient=a, loaded=hi, grouped=grouped)
    if few is None or many is None:
        assert many is None or few is not None
    else:
        assert many.amps <= few.amps + 1e-9


@given(st.sampled_from(sorted(SOCKETS)), st.sampled_from(["FERRULE_05", "FERRULE_075", "FERRULE_10", "FERRULE_15"]))
def test_a_socket_holds_a_ferrule_exactly_when_its_size_fits(sname, fname):
    sock, ferrule = SOCKETS[sname], TERMINALS[fname]
    size = ferrule.wire[0]
    why = sock.holds(ferrule, size)
    if sock.mate is not None:
        assert why is not None
        return
    in_wire = sock.wire is None or sock.wire[0] <= size <= sock.wire[1]
    under = sock.ferrule_max is None or size <= sock.ferrule_max
    takes = "ferrule" in sock.takes
    assert (why is None) == (in_wire and under and takes)


@given(st.integers(30, 60), st.floats(0.5, 100, allow_nan=False), ambient, ambient)
def test_a_spec_at_any_base_is_monotone_in_ambient_and_equals_its_table_at_the_base(base, amps, a, b):
    """Review m10: the fuzz only met `amps_base=30` rows. A table stated at `base` reads back as itself there."""
    from aicad import mm
    from aicad.kits.wiring.cable_catalogue import CableSpec

    spec = CableSpec("FZ", 5 * mm, 4, k_moving=7.5, k_fixed=4, amps=amps, amps_base=base, source="fuzz")
    a1, a2 = sorted((a, b))
    r1, r2 = rated_amps(spec, ambient=a1, loaded=1), rated_amps(spec, ambient=a2, loaded=1)
    assert r2 is None or (r1 is not None and r2.amps <= r1.amps + 1e-9)
    at_base = rated_amps(spec, ambient=base, loaded=1)
    assert at_base.amps == pytest.approx(amps)


@given(st.sampled_from(sorted(SOCKETS)), st.sampled_from(["JST_XH", "JST_VH", "GX16", "HARWIN_254", "MINIFIT_JR"]),
       st.floats(0.05, 5))
def test_a_housing_is_held_only_by_the_socket_that_mates_it(sname, tname, mm2):
    """Review I1: no socket takes a crimp housing unless it is the header that mates it."""
    sock = SOCKETS[sname]
    why = sock.holds(TERMINALS[tname], mm2)
    if sock.mate != tname:
        assert why is not None

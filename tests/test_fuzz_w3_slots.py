"""W3 fix batch 14 fuzz: the slotted clearance hole's invariants (`hole.clearance(..., slot=, along=)`) and the
adjusted switch's mount read from it.

- The spec keeps what it was given: its free length and its direction, in its call and its resolved value.
- A screw `shift` off a slot's middle along it (the plate of `tests/holes/test_slots`, slots 4mm free over two M4
  taps): `screw_fits` passes it and the connections graph finds it exactly while |shift| is within the slot's half
  free length, and the record says how far along it sits.
- trips' `adjusted=True` on the trips bed's dog layout: the mount passes exactly when its slots leave each screw the
  round hole's +/-0.2mm each way (0.4mm free at least), and t then takes no mount tolerance."""
import functools

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import M3, M4, M5, build, hole, mm, s
from aicad.profile import Profile
from tests.holes.test_slots import Joint
from tests.w3_trips_bed import Checked

frees = st.integers(1, 40).map(lambda k: k / 4)  # a slot's free length, mm, 0.25 apart
axes = st.sampled_from(["u", "v", "x", "y", "+x", "+v"])
screws = st.sampled_from([M3, M4, M5])


@given(screws, frees, axes)
def test_the_spec_keeps_its_free_length_and_direction(screw, free, along):
    spec = hole.clearance(screw, seat="counterbore", slot=free * mm, along=along)
    key = along if along.startswith("+") else "+" + along
    assert (spec.slot_length.value, spec.slot_along) == (free, key)
    assert spec.resolve("cnc", Profile()).slot == (free, key)
    assert f"along={key[1:]!r})" in str(spec), str(spec)


shifts = st.integers(-12, 12).map(lambda k: k / 4)  # the plate's offset along its slots, mm, 0.25 apart


@functools.cache
def _joint(shift: float) -> tuple:
    from aicad.kernel.connections import graph
    from aicad.kernel.units import view

    r = build(type("_J", (Joint,), {"shift": shift})())
    fit = next(c for c in r.checks if c.name.startswith("screw_fits"))
    found = [sc for sc in graph(view(r.built)).all_screws if {sc.a, sc.b} == {"plate", "block"}]
    return fit.passed, fit.message, len(found)


@given(shifts)
def test_a_screw_within_the_slot_fits_and_is_found(shift):
    passed, message, found = _joint(shift)
    inside = abs(shift) <= 2.0
    assert passed == inside, (shift, message)
    assert found == (2 if inside else 0), (shift, found)
    if inside:
        assert f"{-shift + 0.0:+.2f}mm along them" in message, (shift, message)  # + 0.0: no "-0.00"


slots = st.integers(1, 12).map(lambda k: k / 10)  # the bed bracket's slot, mm free, 0.1 apart


@functools.cache
def _bed(slot: float) -> tuple:
    cls = type("_S", (Checked,), {"_slotted": lambda self, g: {"slot": slot * mm, "pd": 3.1 * mm}})
    bed = cls(trips_kw={"seek_only": True, "accel": 1000 * mm / s**2}, layout="dog", switch_name="D2HW_ROLLER")
    [c] = [c for c in build(bed).checks if c.name.startswith("trips(")]
    mount = next(i for i in c.inputs if i.name == "mount tolerance")
    return "set at assembly: adjusted=True, but" not in c.message, mount.value.value


@given(slots)
def test_adjusted_holds_exactly_when_the_slots_give_the_round_tolerance(slot):
    settable, t_mount = _bed(slot)
    assert settable == (slot >= 0.4 - 1e-9), (slot, settable)
    assert (t_mount == 0) == settable, (slot, t_mount)
    assert t_mount == pytest.approx(0 if settable else 0.2), (slot, t_mount)

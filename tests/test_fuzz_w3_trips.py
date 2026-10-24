"""W3 Task 8 fuzz (spec §10.2; fix batch 9 adds the bolt property below, fix batch 15 the hard stop's): `trips` itself, on the `Bed` of
`tests/w3_trips_bed.py` built with its head-on switch offset `δ` along its stroke (away from the carriage), on a 0.05mm
grid from -3 to 3mm: the trip position moves by `δ` to 0.01mm, and the offsets that pass form one interval (any offset
between two passing ones passes)."""
import functools

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from aicad import build, deg, mm, s
from tests.w3_trips_bed import bed

SEEK = dict(seek_only=True, accel=1000 * mm / s**2)
offsets = st.integers(-60, 60).map(lambda k: k / 20)  # δ in mm, 0.05 apart


@functools.cache
def _trip(delta: float) -> tuple[float, bool]:
    """(the trip position, whether trips passes) with the switch `delta` away from the carriage along its stroke."""
    [check] = [c for c in build(bed(toward=-delta * mm, **SEEK)).checks if c.name.startswith("trips(")]
    trip = next(i for i in check.inputs if i.name == "trip").value.value
    return trip, check.status == "pass"


@given(offsets)
def test_moving_the_switch_along_its_stroke_moves_the_trip_by_as_much(delta):
    assert _trip(delta)[0] == pytest.approx(_trip(0.0)[0] + delta, abs=0.01)


@given(offsets, offsets, offsets)
def test_the_passing_offsets_are_one_interval(a, b, c):
    lo, mid, hi = sorted((a, b, c))
    if _trip(lo)[1] and _trip(hi)[1]:
        assert _trip(mid)[1], (lo, mid, hi)


# fix batch 9 (the Task 8 review's I1): a 3x2x2mm bolt head 3mm proud of the carriage's face, its middle at (y, z) on
# a grid across the lever's envelope (y -9.25 to 9.25, z 9.35 to 14.65) and past it, the travel ending at 98mm (the
# face then 1.5mm short of the tip): wherever the bolt enters the envelope, `trips` fails, on its line ("no false
# trip") or off it ("struck off its line"), so `turns`, which leaves the pair to it, hides nothing; clear of the
# envelope, nothing is "struck off its line".
bolt_ys = st.integers(-12, 12)  # mm, 1 apart
bolt_zs = st.sampled_from((7.0, 9.5, 12.0, 14.5, 17.0))


@functools.cache
def _bolted(y: int, z: float) -> tuple[str, str]:
    [check] = [c for c in build(bed(bolt=True, bolt_y=y * mm, bolt_z=z * mm, end_at=98 * mm, **SEEK)).checks
               if c.name.startswith("trips(")]
    return check.status, check.message


@given(bolt_ys, bolt_zs)
def test_a_bolt_in_the_actuators_envelope_never_passes_trips(y, z):
    status, message = _bolted(y, z)
    inside = abs(y) - 1 < 9.25 and z - 1 < 14.65 and z + 1 > 9.35
    if inside:
        assert status == "fail" and ("struck off its line" in message or "no false trip" in message), (y, z, message)
    else:
        assert "struck off its line" not in message, (y, z, message)


# fix batch 10 (the re-review's m2): the profiled path, a dog crossing the travel. A plain ramp-and-flat dog at any of
# four ramp angles, the switch moved across it (side, -2.5 to 2mm), is never "struck off its line"; a 0.3mm rib 0.5mm
# proud of the flat beside the line (0.75 to 2mm off, inside the 5.3mm-wide envelope), anywhere along the dog that
# the axis reaches, always is, at its offset across the travel.
ramps = st.sampled_from((20.0, 30.0, 45.0, 60.0))
sides = st.integers(-5, 4).map(lambda k: k / 2)  # mm
rib_ys = st.sampled_from((-2.0, -1.5, -1.0, -0.75, 0.75, 1.0, 1.5, 2.0))
rib_ats = st.integers(1, 12)  # mm behind the dog's front


@functools.cache
def _dog(ramp: float, side: float) -> str:
    [check] = [c for c in build(bed(layout="dog", switch_name="D2HW_ROLLER", ramp=ramp * deg, side=side * mm,
                                    **SEEK)).checks if c.name.startswith("trips(")]
    return check.message


@functools.cache
def _ribbed(y: float, at: int) -> tuple[str, str]:
    [check] = [c for c in build(bed(layout="dog", switch_name="D2HW_ROLLER", rib=True, rib_y=y * mm, rib_at=at * mm,
                                    rib_dx=0.3 * mm, rib_h=5.5 * mm, **SEEK)).checks if c.name.startswith("trips(")]
    return check.status, check.message


@given(ramps, sides)
def test_a_plain_dog_is_never_struck_off_its_line(ramp, side):
    message = _dog(ramp, side)
    assert "struck off its line" not in message, (ramp, side, message)


@given(rib_ys, rib_ats)
def test_a_rib_beside_the_line_on_a_dog_always_fails(y, at):
    status, message = _ribbed(y, at)
    assert status == "fail" and "struck off its line" in message, (y, at, message)
    assert f"{abs(y) - 0.25:g}mm off its contact line" in message, (y, at, message)


# fix batch 15 (the fix batch 13 review's I3 and M5): fix batch 13's invariant, the hard stop is a contact the stroke
# runs into. A contact that begins during the stroke is always the stop: a 4x4x1mm block the skid meets at s `at`, past
# the travel's end and before the end block (103.4), whether a part of its own (a new pair) or a ledge of the base the
# skid already rides in (the same pair, driven deeper), stops it there. A constant contact present at the end never
# is: with the skid riding in the base all along, the end block moved δ toward the carriage moves the stop by δ, as
# with no skid.
stop_ats = st.integers(1, 12).map(lambda k: 100 + k / 4)  # s 100.25 to 103mm
end_moves = st.integers(-4, 6).map(lambda k: k / 2)  # δ in mm, -2 to 3 (the stop within the search: 105.53mm)


def _stop(check) -> tuple[float, str]:
    stop = next(i for i in check.inputs if i.name == "hard stop")
    return stop.value.value, stop.source


@functools.cache
def _met(at: float, ledge: bool) -> tuple[float, str]:
    kw = {"ledge_at": at * mm} if ledge else {"bump_at": at * mm}
    [check] = [c for c in build(bed(skid=True, **kw, **SEEK)).checks if c.name.startswith("trips(")]
    return _stop(check)


@functools.cache
def _ended(delta: float, skid: bool) -> tuple[float, str]:
    [check] = [c for c in build(bed(skid=skid, stop=delta * mm, **SEEK)).checks if c.name.startswith("trips(")]
    return _stop(check)


@given(stop_ats, st.booleans())
@example(103.0, False)  # its first falsifying example: a bump 0.4mm before the end block, read past (fixed)
def test_a_contact_that_begins_in_the_stroke_is_always_the_stop(at, ledge):
    value, source = _met(at, ledge)
    assert value == pytest.approx(at, abs=0.01), (at, ledge, source)
    assert ("skid_part against base, driven deeper" if ledge else "skid_part against bump") in source, source


@given(end_moves)
def test_a_constant_contact_present_at_the_end_is_never_the_stop(delta):
    value, source = _ended(delta, True)
    assert value == pytest.approx(103.4 - delta, abs=0.01), (delta, source)
    assert "carriage against end" in source and "skid_part against base" in source, source
    assert value == pytest.approx(_ended(delta, False)[0], abs=1e-6), delta

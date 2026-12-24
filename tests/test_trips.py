"""`mech.trips_ok` (W3 Task 8; spec §6; plan Decisions 22 to 28) on the `Bed` of `tests/w3_trips_bed.py`: each rule
fails alone when one thing moves, and passes on its fix; `turns` leaves a switch's actuator to `trips`."""
import pytest

from aicad import build, mm, s
from aicad.checks import Input
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.kits.cnc import GRBL
from aicad.kits.devices.device_catalogue import switch
from tests.w3_trips_bed import CONTACT, bed

SEEK = dict(seek_only=True, accel=1000 * mm / s**2)  # grbl's 500mm/min seek on a 1000mm/s² axis
RAPID = dict(speed=100 * mm / s, accel=1000 * mm / s**2)  # the router's X: d = 5.0mm


def _trips(result):
    [check] = [c for c in result.checks if c.name.startswith("trips(")]
    return check


def _inputs(check) -> dict:
    return {i.name: i for i in check.inputs}


def test_a_head_on_lever_trips_where_its_depression_reaches_op():
    check = _trips(build(bed(**SEEK)))
    assert check.status == "pass", check.message
    spec = switch("D2HW_LONG_HINGE")
    got = _inputs(check)
    assert got["trip"].value.value == pytest.approx(CONTACT + spec.fp - spec.op, abs=0.01)
    assert got["d"].value.value == pytest.approx((500 / 60) ** 2 / 2000, abs=1e-4)
    assert "set at assembly" in got["mount tolerance"].source
    assert got["hard stop"].value.value == pytest.approx(103.4, abs=0.1)
    assert "101.7" in check.message


def test_not_struck_names_how_far_off_the_line():
    check = _trips(build(bed(side=25 * mm, **SEEK)))
    assert check.status == "fail" and "not struck" in check.message, check.message
    assert "10mm" in check.message  # the carriage's side at y 15, the line at y 25


def test_not_struck_in_line_names_how_far_short_the_striker_stops():
    # the switch 40mm away along its stroke: met at s 139.5, the carriage 30mm past the end at s 130
    check = _trips(build(bed(toward=-40 * mm, stop=40 * mm, **SEEK)))
    assert check.status == "fail" and "not struck" in check.message, check.message
    assert "9.5mm short" in check.message and "0mm off" not in check.message


def test_a_switch_too_close_trips_inside_the_travel():
    check = _trips(build(bed(toward=2 * mm, **SEEK)))
    assert check.status == "fail" and "no false trip" in check.message, check.message
    assert "in time" not in check.message and "not crushed" not in check.message
    # dep at the travel's end 2.5mm, op_lo 1.4mm (adjusted: no mount tolerance): move it 1.1mm or more away
    assert "1.1mm" in check.message and "away" in check.message


def test_a_hard_stop_before_the_trip_plus_d_fails():
    check = _trips(build(bed(stop=3 * mm, **SEEK)))
    assert check.status == "fail" and "in time" in check.message, check.message
    assert "no false trip" not in check.message and "not crushed" not in check.message
    assert "100.4" in check.message and "102.5" in check.message  # s_hs and the latest trip
    assert "stopping distance" in check.message


def test_a_head_on_lever_at_rapid_is_crushed():
    # the end block 20mm farther: the switch's own case is the hard stop, as head-on it always is at last
    check = _trips(build(bed(switch_name="SS-5GL", stop=-20 * mm, **RAPID)))
    assert check.status == "fail" and "not crushed" in check.message, check.message
    assert _inputs(check)["d"].value.value == pytest.approx(5.0, abs=1e-6)
    assert "dog with a flat" in check.message and "proximity sensor" in check.message


def test_a_dog_with_a_flat_passes_at_rapid():
    ok = _trips(build(bed(layout="dog", switch_name="D2HW_ROLLER", **RAPID)))
    assert ok.status == "pass", ok.message
    assert "r(1 - cos" in _inputs(ok)["line"].source  # a roller's radius is not modelled: the record says so
    short = _trips(build(bed(layout="dog", switch_name="D2HW_ROLLER", flat=4 * mm, **RAPID)))
    assert short.status == "fail" and "not crushed" in short.message, short.message
    assert "flat" in short.message and "releases" in short.message


def test_a_contact_already_present_at_the_end_is_no_hard_stop():
    """W3 fix batch 13: a skid under the carriage, in the base all along the travel and past it (the router's cutter
    in its spoilboard at a moved Z), is carried, not run into: the end block stays the hard stop, the skid named as
    present; `turns` judges it over the travel, and fails it. Fix batch 15 (the review's I3): with no `turns` of the
    slide beside it, nothing would judge it, so `trips` fails it, naming the pair (it passed before)."""
    alone = _trips(build(bed(skid=True, **SEEK)))
    assert alone.status == "fail" and "carried contact" in alone.message, alone.message
    assert "skid_part against base" in alone.message and "mech.turns_ok(self" in alone.message, alone.message
    assert "in time" not in alone.message, alone.message
    built = build(bed(skid=True, turns=True, **SEEK))
    check = _trips(built)
    assert check.status == "pass", check.message
    stop = _inputs(check)["hard stop"]
    assert stop.value.value == pytest.approx(103.4, abs=0.1), stop.source
    assert "carriage against end" in stop.source
    assert "already in contact at the travel's end" in stop.source and "skid_part against base" in stop.source
    turns = [c for c in built.checks if c.name.startswith("turns(")]
    assert [c.status for c in turns] == ["fail"] and "skid_part" in turns[0].message


def test_a_contact_present_at_the_end_that_the_stroke_drives_deeper_is_the_hard_stop():
    """W3 fix batch 15 (the review's I3): a pair present at the end is swept on, and is the stop where it goes deeper:
    the end block set 1mm inside the travel (touching the carriage from s 99) stops it at the end, so the trip + d
    is past it (fix batch 13 skipped it for the rest of the sweep); a ledge on the base the skid rides in
    (one solid with it, so the same pair) stops it at s 101.5, as a separate bump does."""
    inside = _trips(build(bed(stop=4.4 * mm, turns=True, **SEEK)))
    assert inside.status == "fail" and "in time" in inside.message, inside.message
    stop = _inputs(inside)["hard stop"]
    assert stop.value.value == pytest.approx(100.0, abs=0.01), stop.source
    assert "carriage against end, driven deeper than it already touches" in stop.source, stop.source
    ledge = _trips(build(bed(skid=True, ledge_at=101.5 * mm, turns=True, **SEEK)))
    assert ledge.status == "fail" and "in time" in ledge.message, ledge.message
    stop = _inputs(ledge)["hard stop"]
    assert stop.value.value == pytest.approx(101.5, abs=0.01), stop.source
    assert "skid_part against base, driven deeper" in stop.source, stop.source


def test_a_contact_that_begins_in_the_stroke_is_the_hard_stop():
    """W3 fix batch 13: the same skid meeting a bump on the base at s 101.5 stops there, before the trip + d; an end
    block set at the travel's end (touching from the end on, apart inside the travel) is a stop at the end."""
    check = _trips(build(bed(skid=True, bump_at=101.5 * mm, **SEEK)))
    assert check.status == "fail" and "in time" in check.message, check.message
    stop = _inputs(check)["hard stop"]
    assert stop.value.value == pytest.approx(101.5, abs=0.01) and "skid_part against bump" in stop.source
    at_end = _trips(build(bed(stop=3.4 * mm, **SEEK)))
    assert at_end.status == "fail" and "in time" in at_end.message, at_end.message
    stop = _inputs(at_end)["hard stop"]
    assert stop.value.value == pytest.approx(100.0, abs=0.01) and "carriage against end" in stop.source
    assert "already in contact" not in stop.source


def test_pull_off_under_md_names_dollar_27():
    check = _trips(build(bed(switch_name="V-156-1C25", pull_off=1 * mm, **SEEK)))
    assert check.status == "fail" and "pull-off" in check.message, check.message
    assert "$27" in check.message and "1.5" in check.message and "pulloff_mm" in check.message


def test_an_inductive_sensor_holds_its_gap_on_aluminium():
    """W3 fix batch 15 (review M4): adjusted=False, its mount's +/-0.4 counted (a sensor's adjusted=True is read now,
    and fails: no screw of its mount), so it passes at 0.8mm (1.2mm at worst, under the assured 1.28mm), not 1mm."""
    prox = {"layout": "prox", "switch_name": "LJ12A3-4-Z/BX", "adjusted": False}
    ok = _trips(build(bed(gap=0.8 * mm, **prox, **SEEK)))
    assert ok.status == "pass", ok.message
    sa = _inputs(ok)["assured gap"]
    assert sa.value.value == pytest.approx(3.2 * 0.4) and "aluminium" in sa.source
    far = _trips(build(bed(gap=1.5 * mm, **prox, **SEEK)))
    assert far.status == "fail" and "not sensed" in far.message and "1.28" in far.message, far.message
    touching = _trips(build(bed(gap=0 * mm, **prox, **SEEK)))
    assert touching.status == "fail" and "touch" in touching.message, touching.message


def test_an_adjusted_sensor_is_read_and_fails_with_no_screw_to_set():
    """W3 fix batch 15 (review M4): a sensor's adjusted=True is read as a lever's, not taken: an LJ12A3 held by its own
    nuts (no screw of its mount found into a host) fails "set at assembly" naming adjusted=False, and its mount's
    tolerance is counted (0 before: declared)."""
    check = _trips(build(bed(layout="prox", switch_name="LJ12A3-4-Z/BX", gap=0.8 * mm, **SEEK)))
    assert check.status == "fail" and "set at assembly" in check.message, check.message
    assert "no screw of its mount is found" in check.message and "adjusted=False" in check.message, check.message
    mount = _inputs(check)["mount tolerance"]
    assert mount.value.value == pytest.approx(0.4) and "adjusted=True not taken" in mount.source, mount.source


def test_the_mount_tolerance_depends_on_the_host():
    spec = switch("D2HW_LONG_HINGE")
    fdm = _inputs(_trips(build(bed(adjusted=False, host="fdm", **SEEK))))
    assert fdm["t"].value.value == pytest.approx(spec.op_tol + 0.4)
    assert "0.4" in fdm["mount tolerance"].source and "printed" in fdm["mount tolerance"].source
    cnc = _inputs(_trips(build(bed(adjusted=False, host="cnc", **SEEK))))
    assert cnc["t"].value.value == pytest.approx(spec.op_tol + 0.2)  # the hole about 12mm from the bracket's datum
    assert "ISO 2768" in cnc["mount tolerance"].source
    set_ = _inputs(_trips(build(bed(adjusted=True, host="cnc", **SEEK))))
    assert set_["t"].value.value == pytest.approx(spec.op_tol)
    assert "set at assembly" in set_["mount tolerance"].source


def test_speed_comes_from_drives_or_is_refused():
    from aicad.kits.mech.kernel.trips_measured import speeds
    from aicad.kits.mech.sizing import Drives

    b = bed()
    b.record()
    decl = mech.trips_ok(b.sw, b.slide, "high", homing=GRBL)
    sibling = Drives(slide=b.slide, speed=100 * mm / s, accel=1000 * mm / s**2)
    got = speeds(decl, [decl, sibling])
    assert got[0] == pytest.approx(100.0) and got[1] == pytest.approx(1000.0)
    check = _trips(build(bed()))
    assert check.status == "fail" and check.code == "bad-check-args", check.message
    assert "speed=self.x.speed, accel=self.x.accel" in check.message


def test_trips_refusals():
    b = bed()
    b.record()
    for args, words in (((b.base, b.slide, "high"), "LimitSwitch"), ((b.sw, b.slide, "top"), '"low" or "high"'),
                        ((b.sw, b.base, "high"), "mech.Slide")):
        with pytest.raises(AicadError) as err:
            mech.trips_ok(*args, homing=GRBL)
        assert words in err.value.message and err.value.code == "bad-check-args"
    with pytest.raises(AicadError) as err:
        mech.trips_ok(b.sw, b.slide, "high", pull_off=0 * mm, homing=GRBL)
    assert "pull_off" in err.value.message


def test_turns_passes_the_pressed_actuator_only_with_trips():
    with_trips = build(bed(turns=True, **SEEK))
    [sweep] = [c for c in with_trips.checks if c.name.startswith("turns(")]
    assert sweep.status == "pass", sweep.message
    assert "pressed by design (trips(sw))" in sweep.message
    alone = build(bed(turns=True, trips=False))
    [sweep] = [c for c in alone.checks if c.name.startswith("turns(")]
    assert sweep.status == "fail" and "sw.travel" in sweep.message, sweep.message
    case = build(bed(turns=True, toward=15 * mm, **SEEK))  # the carriage runs into the switch's case
    [sweep] = [c for c in case.checks if c.name.startswith("turns(")]
    assert sweep.status == "fail" and "sw.case" in sweep.message, sweep.message


def test_turns_sets_the_actuators_pairs_apart():
    from aicad.mechanism.moving import sweep_units

    b = bed()
    b.record()
    sweep = mech.turns_ok(b, b.slide)
    assert sweep.pressed and all(type(p[1]).__name__ == "SwitchActuator" for p in sweep.pressed)
    assert not any(type(x).__name__ == "SwitchActuator" for pair in sweep.pairs for x in pair)
    assert len(sweep.pairs) + len(sweep.pressed) == len(sweep_units(b)) - 1  # the carriage against every still unit


def test_the_check_cache_keys_turns_on_trips():
    """The Bed built twice, `trips` removed the second time: turns' key changes, so it is measured again, never
    replayed (Decision 24: `depends_on` keys RigidSweep and Swept on the Trips they read; Trips on the drives)."""
    from aicad.cache import BuildCache
    from aicad.check_cache import CheckStore
    from aicad.kits.mech.sizing import Drives
    from aicad.profile import Profile

    cache = BuildCache(None)
    built = build(bed(turns=True, **SEEK), cache=cache, checks=False).built
    declared = list(built.part.checks())
    sweep = next(d for d in declared if type(d).__name__ == "RigidSweep")
    tripped = next(d for d in declared if type(d).__name__ == "Trips")
    assert sweep.depends_on(declared) == [tripped]
    assert sweep.depends_on([sweep]) == []
    drives = Drives(slide=built.part.slide, speed=100 * mm / s, accel=1000 * mm / s**2)
    # fix batches 13 and 15: trips reads the turns beside it too (their allow=, and whether one judges a contact
    # present at the end), so the turns is keyed with the drives
    assert tripped.depends_on([tripped, drives, sweep]) == [drives, sweep]
    store = CheckStore(cache, Profile())
    with_trips, without = store.key(built, sweep, declared), store.key(built, sweep, [sweep])
    assert with_trips is not None and without is not None and with_trips != without, store.uncached


def test_the_record_lists_each_figure_with_its_source():
    check = _trips(build(bed(**SEEK)))
    got = _inputs(check)
    for name in ("trip", "t", "op tolerance", "mount tolerance", "d", "speed", "accel", "hard stop",
                 "depression at the stop", "crush limit", "pull_off", "release band"):
        assert name in got, (name, list(got))
        assert isinstance(got[name], Input) and got[name].source, name
    assert "grbl" in got["speed"].source and "500" in got["speed"].source
    assert "soft limits" in check.message  # seek_only: the design depends on them


# --- fix batch 9 (the Task 8 review): I1, I2, M1, M5, M6 ---------------------------------------------------------


def test_a_bolt_beside_the_contact_line_fails_trips_with_turns_or_without():
    """I1: the review's probe. A 3x2x2mm bolt head on the carriage's +x face, 8mm off the contact line and 3mm proud,
    strikes the lever's envelope at s 96.5, inside the travel (its end at 98), while the line, through the tip, is not
    pressed. Before the fix `trips` passed and `turns` passed it as pressed by design: nothing reported the hit."""
    with_trips = build(bed(bolt=True, end_at=98 * mm, turns=True, **SEEK))
    check = _trips(with_trips)
    assert check.status == "fail" and "struck off its line" in check.message, check.message
    assert "bolt_head" in check.message and "inside the travel" in check.message
    assert "96.5" in check.message and "7.07mm off its contact line" in check.message
    alone = build(bed(bolt=True, end_at=98 * mm, turns=True, trips=False))
    [sweep] = [c for c in alone.checks if c.name.startswith("turns(")]
    assert sweep.status == "fail" and "bolt_head" in sweep.message and "sw.travel" in sweep.message, sweep.message


def test_turns_leaves_to_trips_only_its_own_strikers_on_its_own_slide():
    """I1: a pressed pair is owned by a trips only on a sweep along its slide alone and with one of its strikers: with
    striker=self.dog, the carriage's pair with the lever is swept; a sweep that is no one slide's sweeps them all."""
    import dataclasses

    from aicad.kits.mech.kernel.trips_measured import _owner

    b = bed(layout="dog", switch_name="D2HW_ROLLER")
    b.record()
    sweep = mech.turns_ok(b, b.slide)
    owned_by = mech.trips_ok(b.sw, b.slide, "high", striker=[b.dog], homing=GRBL, **SEEK)
    owned = {id(b.sw): [owned_by]}
    got = {type(p[0]).__name__: _owner(sweep, p, owned) for p in sweep.pressed}
    assert got["Dog"] is owned_by and got["Block"] is None, got  # the carriage (a Block) is swept
    anyone = {id(b.sw): [mech.trips_ok(b.sw, b.slide, "high", homing=GRBL, **SEEK)]}
    assert all(_owner(sweep, p, anyone) is not None for p in sweep.pressed)
    gridded = dataclasses.replace(sweep, slide=None)  # a grid of several slides, or a motion that is no slide's
    assert all(_owner(gridded, p, anyone) is None for p in sweep.pressed)


def test_a_dog_on_a_machined_host_counts_its_hole_error_along_the_travel():
    """I2: a dog's switch on a tapped (cnc) bracket, ISO 2768-m +/-0.2: the hole's error along the travel moves its
    latest trip 0.2mm later (104.67 at rapid, + d 5mm = 109.67), past an end block at 109.55. Counted only along the
    stroke (through the ramp), it read 104.47 and passed with 0.08mm to spare."""
    check = _trips(build(bed(layout="dog", switch_name="D2HW_ROLLER", adjusted=False, host="cnc", stop=2.45 * mm,
                             **RAPID)))
    assert check.status == "fail" and "in time" in check.message, check.message
    assert "104.67" in check.message and "along the travel" in check.message
    assert "along its holes' line" in _inputs(check)["mount tolerance"].source
    ok = _trips(build(bed(layout="dog", switch_name="D2HW_ROLLER", adjusted=False, host="cnc", **RAPID)))
    assert ok.status == "pass", ok.message


def test_a_side_sensed_sensor_counts_the_mount_on_its_gap():
    """I2: an LJ12A3 beside the flag on an unmachined mount (+/-0.4): at 1.0mm from aluminium its gap may be 1.4mm,
    over the assured 1.28mm, so it fails "not sensed" (before the fix it passed); at 0.8mm (1.2mm at worst) it
    passes, its trip spread +/-0.4mm along the travel."""
    far = _trips(build(bed(layout="prox", switch_name="LJ12A3-4-Z/BX", adjusted=False, **SEEK)))
    assert far.status == "fail" and "not sensed" in far.message, far.message
    assert "1.4mm" in far.message and "1.28" in far.message and "make the target steel" in far.message
    assert "adjusted=True" not in far.message  # fix batch 15: no longer offered, a sensor's is refused unread
    near = _trips(build(bed(layout="prox", switch_name="LJ12A3-4-Z/BX", adjusted=False, gap=0.8 * mm, **SEEK)))
    assert near.status == "pass", near.message
    assert "from 101.6mm to 102.4mm" in near.message  # the mount's +/-0.4 along the travel, measured


def test_a_head_on_sensor_may_trip_as_far_out_as_1_21_sn():
    """M1: head-on on aluminium (k 0.4), a unit may operate as far out as 1.21 x 4 x 0.4 = 1.94mm (Sr within 10% of
    Sn, Su within 10% of Sr): 1.8mm from the carriage at the travel's end may trip inside the travel (before the fix
    its 0.1 sn repeat only, 1.68mm, passed it); 2.4mm does not. W3 fix batch 15 (review M4): adjusted=False, its
    unread mount's +/-0.4 on the gap counted (it was taken as 0 while a sensor's adjusted=True was declared): the
    earliest at 99.46mm (was 99.86), and the pass at 2.4mm, not 2.2 (2.0mm at nearest, over 1.94), its end block
    0.4mm farther (stop 1.5mm) for its latest trip, 0.4mm later."""
    head = {"layout": "headprox", "switch_name": "LJ12A3-4-Z/BX", "adjusted": False}
    close = _trips(build(bed(gap=1.8 * mm, stop=1.9 * mm, **head, **SEEK)))
    assert close.status == "fail" and "no false trip" in close.message, close.message
    assert "1.21 x sn" in close.message and "99.46" in close.message
    ok = _trips(build(bed(gap=2.4 * mm, stop=1.5 * mm, **head, **SEEK)))
    assert ok.status == "pass", ok.message
    assert _inputs(ok)["trip"].value.value == pytest.approx(100 + 2.4 - 1.28, abs=0.01)
    assert "1.21" in _inputs(ok)["op tolerance"].source and "Su" in _inputs(ok)["op tolerance"].source


def test_a_slot_sensor_trips_where_its_beam_meets_the_flag():
    """M6: a TCST2103 on the base, a 1.5mm fin through its 3.1mm slot: it trips where the fin's front crosses the
    beam (s 102); a 3.5mm fin runs into its walls and fails "not touched"."""
    ok = _trips(build(bed(layout="slot", switch_name="TCST2103", adjusted=False, **SEEK)))  # fix batch 15: unread
    assert ok.status == "pass", ok.message
    assert _inputs(ok)["trip"].value.value == pytest.approx(102.0, abs=0.01)
    assert "assumed" in _inputs(ok)["trip"].source and "beam" in _inputs(ok)["trip"].source
    wide = _trips(build(bed(layout="slot", switch_name="TCST2103", adjusted=False, fin=3.5 * mm, **SEEK)))
    assert wide.status == "fail" and "not touched" in wide.message, wide.message


def test_the_low_end_trips_as_the_high_end_mirrored():
    """M6: the head-on Bed with its slide along -x (0 to -100), trips(..., "low"): the trip, the hard stop and the
    verdict mirror the high end's (101.7 and 103.4)."""
    check = _trips(build(bed(mirror=True, **SEEK)))
    assert check.status == "pass", check.message
    got = _inputs(check)
    assert got["trip"].value.value == pytest.approx(-101.7, abs=0.01)
    assert got["hard stop"].value.value == pytest.approx(-103.4, abs=0.1)
    close = _trips(build(bed(mirror=True, toward=2 * mm, **SEEK)))
    assert close.status == "fail" and "no false trip" in close.message, close.message


def test_the_record_names_its_assumptions():
    """M5: the line's and the sensor's assumptions, and the hole's datum, are marked assumed in the record."""
    lever = _inputs(_trips(build(bed(adjusted=False, host="cnc", **SEEK))))
    assert "assumed" in lever["line"].source and "struck off its line" in lever["line"].source
    assert "assumed" in lever["mount tolerance"].source and "origin" in lever["mount tolerance"].source
    sensor = _inputs(_trips(build(bed(layout="prox", switch_name="LJ12A3-4-Z/BX", adjusted=False, **SEEK))))
    assert "assumed" in sensor["line"].source and "SENSOR_BEHIND" in sensor["line"].source


# --- fix batch 10 (the fix 7 / fix 9 re-review): I1, m1 ------------------------------------------------------------


@pytest.mark.parametrize("at, long", [(15.66, 0.3), (12.66, 0.8), (9.36, 0.3)])
def test_a_short_rib_on_the_line_is_the_lines_own(at, long):
    """I1: a rib on the contact line, shorter along the travel than the envelope's 1mm profile step and 0.2mm proud of
    the dog's flat, fell between two samples and failed "struck off its line ... deeper than" its own depth. The line
    sees it, so the contact is rechecked where it falls and passes as the line's own."""
    check = _trips(build(bed(layout="dog", switch_name="D2HW_ROLLER", rib=True, rib_at=at * mm, rib_dx=long * mm,
                             **SEEK)))
    assert "struck off its line" not in check.message, check.message
    assert check.status == "pass", check.message


def test_a_rib_beside_the_line_names_its_offset_across_the_travel():
    """I1 and m1: a 0.3mm rib 1.5mm beside the line (its near side 1.25mm off), 0.5mm proud of the flat, still fails,
    and the message gives its offset across the travel, not its distance along it to the envelope's edge."""
    check = _trips(build(bed(layout="dog", switch_name="D2HW_ROLLER", rib=True, rib_at=12 * mm, rib_dx=0.3 * mm,
                             rib_y=1.5 * mm, rib_h=5.5 * mm, **SEEK)))
    assert check.status == "fail" and "struck off its line" in check.message, check.message
    assert "rib_part" in check.message and "1.25mm off its contact line" in check.message


@pytest.mark.parametrize("touches", [
    lambda u, line: line == 1 and u >= 0.5,  # only on the line its mount's error shifts
    lambda u, line: abs(u - 1.2) < 0.1,  # only where the stop falls, between two samples
])
def test_a_sensor_touched_on_a_shifted_line_or_at_the_bound_is_touched(monkeypatch, touches):
    """#207: "not touched" read the unshifted line at the samples only."""
    from types import SimpleNamespace

    from aicad.kits.mech.kernel import trips_measured as tm

    at = [0.0]
    lines = [((0.0, float(y), 0.0), (1.0, 0.0, 0.0)) for y in (0, 1)]
    spec = SimpleNamespace(family="inductive", sa=4.0, sn=5.0, hysteresis=0.5, factors=(), name="s", origin=None,
                           source="test")
    decl = SimpleNamespace(label="trips", switch=SimpleNamespace(path="sw", adjusted=False, spec=spec), end="max",
                           pull_off=2.0, seek_only=False,
                           homing=SimpleNamespace(pull_off_words=lambda: "declared", pull_off_fix=str))
    monkeypatch.setattr(tm, "_hard_stop", lambda *a, **kw: (None, "", "", [], False, []))
    monkeypatch.setattr(tm, "_factor", lambda *a: (1.0, "steel"))
    monkeypatch.setattr(tm, "_shifted", lambda *a: lines)
    monkeypatch.setattr(tm, "_gap", lambda shape, origin, n: (
        10.0 if at[0] < 0.5 else 0.0 if touches(at[0], round(origin.Y())) else 3.5))
    status, message = tm._sensor(
        None, decl, lines[0], [object()], [SimpleNamespace(name="t", _name="t", path="t", _owner=None)],
        lambda u: (at.__setitem__(0, u), [None])[1], [0.0, 1.0, 2.0, 3.0], lambda u: u, 0.0, 0.7, 0.0, "test", [],
        None, lambda node, decl, status, message, *a, **kw: (status, message), across=(0.0, 1.0, 0.0))
    assert status == "fail" and "touches the sensor" in message, message

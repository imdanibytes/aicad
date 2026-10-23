"""`mech.trips` (W3 Task 8; spec §6; plan Decisions 22 to 28) on the `Bed` of `tests/w3_trips_bed.py`: each rule
fails alone when one thing moves, and passes on its fix; `turns` leaves a switch's actuator to `trips`."""
import pytest

from aicad import build, mm, s
from aicad.checks import Input
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.parts.elec_data import switch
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


def test_pull_off_under_md_names_dollar_27():
    check = _trips(build(bed(switch_name="V-156-1C25", pull_off=1 * mm, **SEEK)))
    assert check.status == "fail" and "pull-off" in check.message, check.message
    assert "$27" in check.message and "1.5" in check.message and "pulloff_mm" in check.message


def test_an_inductive_sensor_holds_its_gap_on_aluminium():
    ok = _trips(build(bed(layout="prox", switch_name="LJ12A3-4-Z/BX", **SEEK)))
    assert ok.status == "pass", ok.message
    sa = _inputs(ok)["assured gap"]
    assert sa.value.value == pytest.approx(3.2 * 0.4) and "aluminium" in sa.source
    far = _trips(build(bed(layout="prox", switch_name="LJ12A3-4-Z/BX", gap=1.5 * mm, **SEEK)))
    assert far.status == "fail" and "not sensed" in far.message and "1.28" in far.message, far.message
    touching = _trips(build(bed(layout="prox", switch_name="LJ12A3-4-Z/BX", gap=0 * mm, **SEEK)))
    assert touching.status == "fail" and "touch" in touching.message, touching.message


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
    from aicad.kernel.trips import speeds
    from aicad.kits.mech.sizing import Drives

    b = bed()
    b.record()
    decl = mech.trips(b.sw, b.slide, "high")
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
            mech.trips(*args)
        assert words in err.value.message and err.value.code == "bad-check-args"
    with pytest.raises(AicadError) as err:
        mech.trips(b.sw, b.slide, "high", pull_off=0 * mm)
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
    from aicad.kits.mech.checks import _units

    b = bed()
    b.record()
    sweep = mech.turns(b, b.slide)
    assert sweep.pressed and all(type(p[1]).__name__ == "SwitchActuator" for p in sweep.pressed)
    assert not any(type(x).__name__ == "SwitchActuator" for pair in sweep.pairs for x in pair)
    assert len(sweep.pairs) + len(sweep.pressed) == len(_units(b)) - 1  # the carriage against every still unit


def test_the_check_cache_keys_turns_on_trips():
    """The Bed built twice, `trips` removed the second time: turns' key changes, so it is measured again, never
    replayed (Decision 24: `_siblings` keys RigidSweep and Swept on the Trips they read; Trips on the drives)."""
    from aicad.cache import BuildCache
    from aicad.check_cache import CheckStore, _siblings
    from aicad.kits.mech.sizing import Drives
    from aicad.profile import Profile

    cache = BuildCache(None)
    built = build(bed(turns=True, **SEEK), cache=cache, checks=False).built
    declared = list(built.part.checks())
    sweep = next(d for d in declared if type(d).__name__ == "RigidSweep")
    tripped = next(d for d in declared if type(d).__name__ == "Trips")
    assert _siblings(sweep, declared) == [tripped]
    assert _siblings(sweep, [sweep]) == []
    drives = Drives(slide=built.part.slide, speed=100 * mm / s, accel=1000 * mm / s**2)
    assert _siblings(tripped, [tripped, drives, sweep]) == [drives]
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

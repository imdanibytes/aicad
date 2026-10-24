"""W3 fix batch 14 (the Task 11 review's critical): `LimitSwitch(adjusted=True)` is read, not taken. trips takes no
mount tolerance only where the mount can be set: the screws between the switch and its host pass slots along the
travel, each free at least the round hole's tolerance each way, and its locating post sits in a slot too. Else it
fails "set at assembly", naming the slot to cut or adjusted=False, and t takes the round tolerance. On the trips
bed (`tests/w3_trips_bed`): its dog layout's bracket behind a D2HW roller, slotted 2mm along x by default."""
from aicad import build, mm, s
from tests.w3_trips_bed import Checked, CncBracket


def _seek():
    return {"seek_only": True, "accel": 1000 * mm / s**2}  # grbl's 500mm/min seek on a 1000mm/s² axis


def _trips(bed_cls, **layout):
    bed = bed_cls(trips_kw=_seek(), layout="dog", switch_name="D2HW_ROLLER", **layout)
    [c] = [c for c in build(bed).checks if c.name.startswith("trips(")]
    return c, {i.name: i for i in c.inputs}


class _Round(Checked):
    """adjusted=True on the bed's tapped bracket: nothing in the mount moves."""

    def _slotted(self, g):
        return {}


class _Short(Checked):
    """Slots 0.2mm free (+/-0.1mm), under the round hole's +/-0.2mm."""

    def _slotted(self, g):
        return {"slot": 0.2 * mm, "pd": 3.1 * mm}


class _AcrossBracket(CncBracket):
    slot_along = "z"  # the dog layout drills the back face (+y): z lies in it, across the travel


class _Across(Checked):
    cnc_bracket = _AcrossBracket


class _PinnedBracket(CncBracket):
    post_round = True


class _Pinned(Checked):
    cnc_bracket = _PinnedBracket


def test_slots_along_the_travel_take_no_mount_tolerance():
    c, got = _trips(Checked)
    assert c.passed, c.message
    mount = got["mount tolerance"]
    assert mount.value.value == 0 and "set at assembly" in mount.source, mount.source
    assert "pass slots along the travel" in mount.source and "1mm free each way at least" in mount.source, \
        mount.source
    assert "the round hole's would be +/-" in mount.source, mount.source


def test_a_mount_that_cannot_move_fails_adjusted_naming_the_slot():
    c, got = _trips(_Round)
    assert not c.passed and "set at assembly: adjusted=True, but" in c.message, c.message
    assert "slot=" in c.message and "along=" in c.message and "drop adjusted" in c.message, c.message
    assert got["mount tolerance"].value.value > 0  # t takes the round hole's tolerance


def test_slots_shorter_than_the_round_tolerance_fail():
    c, _ = _trips(_Short)
    assert not c.passed and "set at assembly" in c.message, c.message
    assert "bracket.holes's slot leaves its screw 0.1mm free" in c.message and "at least 0.4mm free" in c.message, \
        c.message  # the screw's slot, not the post's (the post in its hole is no screw)


def test_slots_across_the_travel_fail():
    c, _ = _trips(_Across)
    assert not c.passed and "set at assembly" in c.message, c.message


def test_a_post_in_a_round_hole_pins_the_switch():
    c, _ = _trips(_Pinned)
    assert not c.passed and "set at assembly" in c.message and "post" in c.message, c.message


def test_adjusted_false_on_the_same_bed_takes_the_round_tolerance_and_says_nothing_of_slots():
    c, got = _trips(_Round, adjusted=False)
    assert "set at assembly" not in c.message, c.message
    assert got["mount tolerance"].value.value > 0

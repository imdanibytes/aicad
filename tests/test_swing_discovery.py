"""What takes a Swing (probe FINDINGS quick fix 7): `aicad help gears` and docs/guide/gears.md say which calls take a
`mech.Swing` and which take none yet, so an agent stops learning it from refusals (the SCARA wrote a four-call test
part; the orrery and the Strandbeest hunted for it). Each row is held to the code here: what the table says is taken
is taken, and what it says is refused is refused. `planar_motion` is documented beside it."""
from pathlib import Path

import pytest

from aicad import Assembly, deg, mm, reach, s
from aicad.kits.wiring import cables_ok
from aicad.errors import AicadError
from aicad.help.pages import topic_text
from aicad.kits import mech
from aicad.kits.wiring import Cable
from aicad.kits.mech import Idler, Nema, Pulley
from tests.mech.test_swing import PenLift
from tests.mech.test_sweep_fixes import Arm, Block

GUIDE = Path(__file__).parents[1] / "docs" / "guide" / "gears.md"


class Rig(PenLift):
    """The pen lift of tests/mech/test_swing.py, with a motor, a pulley and an idler to offer the Swing to."""

    def build(self):
        super().build()
        self.motor = Nema(17, length=40 * mm).at(0 * mm, 60 * mm, 0 * mm)
        self.pulley = Pulley(20).at(0 * mm, 60 * mm, 50 * mm)
        self.idler = Idler(20).at(100 * mm, 60 * mm, 50 * mm)


@pytest.fixture
def rig():
    r = Rig().record()
    swing = r.lift()
    return r, swing, mech.Follower(r.collar, along="+z", rides_on=swing)


def _section(text: str) -> str:
    start = text.index("Swings (G2b): what takes one")
    return text[start:text.index("\n\n", start)]


def test_help_gears_has_the_table():
    section = _section(topic_text("gears"))
    for words in ("mech.turns_ok(self, swing)", "mech.turns_ok(self, [swing, follower])", "at=swing.to(",
                  "mech.lifts_ok(servo, follower)", "cables_ok(self, by=[slide, swing])", "takes no Swing yet",
                  "covers_ok(", "drives_ok(", "tensioner=", "two joints"):
        assert words in section, words


def test_the_guide_has_the_table():
    text = GUIDE.read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| ")]
    table = "\n".join(rows)
    for words in ("`mech.turns_ok(self, swing)`", "at=swing.to(", "`cables_ok(self, by=[slide, swing])`", "mech.covers_ok(",
                  "mech.drives_ok(", "tensioner=", "two joints", "Not yet"):
        assert words in table, words


def test_what_takes_a_swing_takes_one(rig):
    r, swing, pen = rig
    assert mech.turns_ok(r, swing) and mech.turns_ok(r, [swing, pen])
    assert reach(r.servo.tabs, at=swing.to(20 * deg))
    assert mech.lifts_ok(r.servo, pen)


class Cabled(Assembly):
    """An arm on a swing with a cable from its tip to a still block (tests/mech/test_sweep_fixes.py's parts)."""

    def build(self):
        self.base = Block().at(0 * mm, -150 * mm, 0 * mm)
        self.arm = Arm().at(0 * mm, 0 * mm, 20 * mm)
        self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(-60 * deg, 60 * deg), at=0 * deg)
        self.cable = Cable("CF9_4X05", ends=(self.arm.tip, self.base.lead))


def test_cables_ok_takes_a_swing_in_by_not_at():
    r = Cabled().record()
    assert cables_ok(r, by=[r.swing])
    with pytest.raises(AicadError) as exc:
        cables_ok(r, by=[r.swing.to(10 * deg)])
    assert exc.value.message.startswith("cables_ok by= lists the motions that move the cables' ends (mech.Slide, "
                                        "mech.Swing"), exc.value.message


@pytest.mark.parametrize("call, words", [
    (lambda r, sw: mech.covers_ok(r.servo.shaft, r.servo.base, by=[sw]), "covers by is the slides"),
    (lambda r, sw: mech.drives_ok(r.motor, sw, accel=1000 * mm / s ** 2, speed=100 * mm / s),
     "drives speed (a rotary coordinate: 4000*rpm)"),  # E5: drives_ok takes a swing, in rpm
    (lambda r, sw: mech.Belt([(r.pulley, "ccw"), (r.idler, "ccw")], closed=True, tensioner=sw),
     "tensioner is the mech.Slide"),
    (lambda r, sw: mech.turns_ok(r, sw, over=10 * deg), "turns of a swing takes no over"),
    (lambda r, sw: sw.to(40 * deg), "lies outside its range"),
])
def test_what_takes_no_swing_refuses_one(rig, call, words):
    r, swing, _ = rig
    with pytest.raises(AicadError) as exc:
        call(r, swing)
    assert words in exc.value.message, exc.value.message


@pytest.mark.parametrize("other", [
    lambda r: mech.Swing(r.collar, about=r.servo.shaft, range=(0 * deg, 10 * deg)),
    lambda r: mech.Slide(r.collar, along="+z", range=(0 * mm, 5 * mm)),
])
def test_a_swing_listed_with_another_motion_is_one_mixed_check(rig, other):
    """E1 (e): a list mixing a swing with another swing or a slide is one check of lines (it was refused before)."""
    from aicad.checks import Swept

    r, swing, _ = rig
    assert isinstance(mech.turns_ok(r, [swing, other(r)]), Swept)


def test_planar_motion_is_documented():
    text = " ".join(topic_text("gears").split())
    assert "mech.planar_motion(p0, p1)" in text and "(turn deg, du mm, dv mm)" in text
    assert "mech.planar_motion" in GUIDE.read_text(encoding="utf-8")
    assert "moves nothing" in mech.planar_motion.__doc__

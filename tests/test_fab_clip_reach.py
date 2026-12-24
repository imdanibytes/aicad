"""Fab gaps 2026-11-07: each screwed clip's screw is reached in the finished machine (`kernel.mount_reach`), so the
pack no longer lists every clip screw as "reached by hand": its key's envelope from the screw's head outward, cut
against every other part, the cables and the clip itself left out; a part in the way is the one to fit after it."""
import math

import pytest

from aicad import Assembly, Box, Part, build, mm, xyz
from aicad.kernel.mount_reach import mount_screw_reach
from aicad.parts import Foot
from aicad.kits.wiring import Clip


class Base(Part):
    """60 x 60 x 20 6061 under z 0: the clip's host."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)


class Roof(Part):
    """A 60 x 60 x 3 plate `over` mm above the base's top: over the clip's screw."""
    process = "cnc"
    material = "aluminium_6061"
    over = 30.0

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 3 * mm).at(0 * mm, 0 * mm, self.over * mm)


def _rig(roof: bool):
    class Rig(Assembly):
        def build(self):
            self.base = Base()
            if roof:
                self.roof = Roof()
            self.clip = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
    return build(Rig(), checks=False).built


def test_a_clip_screw_with_nothing_over_it_is_reached():
    [r] = mount_screw_reach(_rig(roof=False))
    assert (r.screw, r.before, r.blocked, r.host) == ("M3", (), None, "rig.base"), r


def test_a_part_over_a_clip_screw_is_the_one_to_fit_after_it():
    [r] = mount_screw_reach(_rig(roof=True))
    assert r.blocked is None and r.before == ("roof",), r


def test_the_pack_notes_say_which_clip_goes_on_before_which_part():
    from aicad.kernel.fab_export import clip_notes

    reached = {r.clip: r for r in mount_screw_reach(_rig(roof=True))}
    notes = clip_notes(reached, "rig")
    assert list(notes) == ["rig.base"] and "screw clip clip down before roof goes on" in notes["rig.base"][0], notes


@pytest.mark.parametrize("desk", [70, 94])  # past the plates, or between the clip and the first
@pytest.mark.parametrize("plates", [3, 4])
def test_the_desk_is_not_counted_among_the_parts_in_the_way(desk, plates):
    """#227: a clip under a base on feet: the desk took one of the tries, so the last plate read as blocking."""
    class Rig(Assembly):
        def build(self):
            self.base = Base().at(0 * mm, 0 * mm, 120 * mm)
            self.foot = Foot("720").at(25 * mm, 25 * mm, desk * mm)
            for i in range(plates):
                setattr(self, f"p{i}", Roof().at(0 * mm, 0 * mm, (90 - 6 * i - Roof.over) * mm))
            self.clip = Clip("HT_MB4A", on=self.base, face="-z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
    [r] = mount_screw_reach(build(Rig(), checks=False).built)
    assert (r.before, r.blocked, r.bench) == (("p0", "p1", "p2"), "p3" if plates > 3 else None, True), r


@pytest.mark.parametrize("deg", [0, 30, 45])
def test_a_seats_face_is_measured_along_its_own_axes(deg):
    """#242: a 40 x 3 edge turned in its host's axes read 30.4 x 30.4."""
    from types import SimpleNamespace

    from build123d import Face, Rot

    from aicad.kits.wiring.kernel.clip_bodies import face_extent

    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    face = (Rot(0, 0, deg) * Face.make_rect(40, 3)).wrapped
    seat = SimpleNamespace(face=face, u=(c, s, 0.0), v=(-s, c, 0.0), n=(0.0, 0.0, 1.0))
    assert face_extent(seat) == pytest.approx((3.0, 40.0), abs=1e-6)

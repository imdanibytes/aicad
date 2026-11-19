"""Fab gaps 2026-11-07: each screwed clip's screw is reached in the finished machine (`kernel.clip_reach`), so the
pack no longer lists every clip screw as "reached by hand": its key's envelope from the screw's head outward, cut
against every other part, the cables and the clip itself left out; a part in the way is the one to fit after it."""
from aicad import Assembly, Box, Part, build, mm, xyz
from aicad.cables.kernel.clip_reach import clip_screw_reach
from aicad.parts import Clip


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
    [r] = clip_screw_reach(_rig(roof=False))
    assert (r.screw, r.before, r.blocked, r.host) == ("M3", (), None, "rig.base"), r


def test_a_part_over_a_clip_screw_is_the_one_to_fit_after_it():
    [r] = clip_screw_reach(_rig(roof=True))
    assert r.blocked is None and r.before == ("roof",), r


def test_the_pack_notes_say_which_clip_goes_on_before_which_part():
    from aicad.kernel.fab_export import clip_notes

    reached = {r.clip: r for r in clip_screw_reach(_rig(roof=True))}
    notes = clip_notes(reached, "rig")
    assert list(notes) == ["rig.base"] and "screw clip clip down before roof goes on" in notes["rig.base"][0], notes

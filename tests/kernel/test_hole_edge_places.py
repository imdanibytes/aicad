"""`hole-edge` by hole and place (findings and allows round two, W3 §2 and §4): a break-out flags only the holes that
break out (their pattern instances), and where each breaks out (the feature whose face its side cuts through), one
finding per hole and place, so `allow(on=self.holes[2])` covers one hole and `allow(on=self.transfer,
with_=self.gallery)` one end of it (#57.5, #60.1); a drilling started in air or on a curved boss is not a break-out
where it enters (#55.3)."""
from aicad import Box, Chamfer, Cylinder, Datum, Extrude, Holes, Part, Pose, Sketch, build, mm

from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")


def _edges(part, profile=CNC):
    return [d for d in build(part, profile).diagnostics if d.code == "hole-edge" and d.level == "warning"]


class Pads(Part):
    """A 60 x 24 x 6 plate with three 10mm pads on it, a Ø4 hole through each pad 4mm off its centre toward +y: the
    pads at y=7 (instances 0 and 2) put their holes 1mm past the plate's back edge (y=12), the middle one's stays in."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.base = Box(60 * mm, 24 * mm, 6 * mm)
        self.pads = Box(10 * mm, 10 * mm, 2 * mm).at_each([Pose(x * mm, y * mm, 5 * mm)
                                                            for x, y in ((-20, 7), (0, 0), (20, 7))])
        self.holes = Holes(4 * mm, at=[(0 * mm, 4 * mm)]).through(self.pads.top)


def test_a_break_out_flags_only_the_holes_that_break_out():
    found = _edges(Pads())
    holes = sorted(s for d in found for s in d.subject if s.startswith("holes"))
    assert holes == ["holes[0]", "holes[2]"], [(d.subject, d.message) for d in found]
    assert all(len([s for s in d.subject if s.startswith("holes")]) == 1 for d in found)  # one hole per finding


def test_an_allow_on_one_hole_covers_that_hole():
    class One(Pads):
        def build(self):
            super().build()
            self.allow("hole-edge", on=self.holes[0], reason="a half hole, meant")

    class Both(Pads):
        def build(self):
            super().build()
            self.allow("hole-edge", on=[self.holes[0], self.holes[2]], reason="half holes, meant")

    one = _edges(One())
    assert {d.suppressed_reason is not None for d in one if "holes[0]" in d.subject} == {True}
    assert {d.suppressed_reason is not None for d in one if "holes[2]" in d.subject} == {False}
    assert all(d.suppressed_reason for d in _edges(Both()))


class Gallery(Part):
    """A 60 x 40 x 30 block, a Ø10 gallery along x at mid-height 60mm in from +x (to x=-30: through), a Ø6 tap down
    from the top at x=15 into it: the gallery's slice at x=15 breaks out into the tap; and a pocket from the top at
    x=-15 down past the gallery's crown, so its slice there breaks out into the pocket (#60.1)."""

    process = "cnc"
    material = "aluminium_6061"
    pocket_depth = 13.0  # from the top (z=30) to z=17, under the gallery's crown (z=20)

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 30 * mm)
        self.gal_at = Datum.frame(at=(30 * mm, 0 * mm, 15 * mm), normal="+x")
        self.gallery = Holes(10 * mm, depth=60 * mm).through(self.gal_at)
        self.tap = Holes(6 * mm, depth=12 * mm, at=[(15 * mm, 0 * mm)]).through(self.body.top)
        self.pocket = Extrude(Sketch.rect(8 * mm, 8 * mm).on(self.body.top, offset=(-15 * mm, 0 * mm)),
                              self.pocket_depth * mm, cut=True)


def test_a_break_out_flags_where_it_breaks_out():
    found = [d for d in _edges(Gallery()) if "gallery" in d.subject]
    assert sorted(d.subject for d in found) == [("gallery", "pocket"), ("gallery", "tap")], \
        [(d.subject, d.message) for d in found]
    into = {d.subject: d.message for d in found}
    assert "breaks out through gallery.tap.wall" in into[("gallery", "tap")]
    assert "with_=self.tap" in into[("gallery", "tap")]  # the allow that scopes it, named


def test_an_allow_naming_one_place_leaves_the_other():
    class TapAllowed(Gallery):
        def build(self):
            super().build()
            self.allow("hole-edge", on=self.gallery, with_=self.tap, reason="the tap feeds the gallery")

    covered = {d.subject: d.suppressed_reason is not None for d in _edges(TapAllowed()) if "gallery" in d.subject}
    assert covered == {("gallery", "tap"): True, ("gallery", "pocket"): False}

    class GalleryAllowed(Gallery):  # on= alone: the hole, wherever it breaks out
        def build(self):
            super().build()
            self.allow("hole-edge", on=self.gallery, reason="open by design")

    assert all(d.suppressed_reason for d in _edges(GalleryAllowed()) if "gallery" in d.subject)


class Boss(Part):
    """A Ø20 upright boss, a Ø16 drilling into its side from 2mm out in air (x=12 toward -x; its mouth where its axis
    meets the boss, x=10), 12mm deep: its first slice, 3mm in, lies where the drill is still entering the curved face
    (beside the hole, 8mm off its axis, the boss's face is 4mm further in), which is no break-out (#55.3)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.boss = Cylinder(10 * mm, 40 * mm)
        self.at_ = Datum.frame(at=(12 * mm, 0 * mm, 20 * mm), normal="+x")
        self.drilling = Holes(16 * mm, depth=12 * mm).through(self.at_)


def test_a_drilling_started_outside_the_part_does_not_break_out_where_it_enters():
    assert _edges(Boss()) == [], [d.message for d in _edges(Boss())]


def test_a_drilling_that_does_break_out_past_its_entry_still_does():
    class Through(Boss):  # a Ø8 drilling 7mm off the boss's axis: its side runs outside the boss, a real break-out
        def build(self):
            self.boss = Cylinder(10 * mm, 40 * mm)
            self.at_ = Datum.frame(at=(12 * mm, 7 * mm, 20 * mm), normal="+x")
            self.drilling = Holes(8 * mm, depth=24 * mm).through(self.at_)

    found = _edges(Through())
    assert found and all("drilling" in d.subject for d in found), [d.message for d in found]


class Notched(Part):
    """A 60 x 40 x 30 block, a 10 x 10 x 8 pocket from the top at its centre, a Ø6 hole 20mm deep from the top at
    x=6 (its side x=3..9 across the pocket's wall at x=5): the lines beside the hole that run down the pocket first
    meet material at its floor, 8mm down, but the hole's mouth is on the top face, so its slices there are read and
    it breaks out into the pocket (the drill is not entering the part there: #55.3 skips only an entry face's)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 30 * mm)
        self.pocket = Extrude(Sketch.rect(10 * mm, 10 * mm).on(self.body.top), 8 * mm, cut=True)
        self.hole = Holes(6 * mm, depth=20 * mm, at=[(6 * mm, 0 * mm)]).through(self.body.top)


def test_a_hole_cutting_into_a_pocket_open_at_its_mouth_breaks_out_into_it():
    found = _edges(Notched())
    assert [d.subject for d in found] == [("hole", "pocket")], [d.message for d in found]
    assert "breaks out through" in found[0].message and ".pocket." in found[0].message, found[0].message


def test_a_hole_started_partly_on_a_leaning_face_enters_it_and_does_not_break_out():
    """A Ø6 hole 20mm deep from a block's top at x=24, its side (x=21..27) running onto an 8mm 45deg chamfer along the
    top's +x edge: the lines beside it enter the top square to the axis and the chamfer obliquely, 5mm down at
    x=27, where its first slice lies: the drill is entering there (#55.3: a leaning face, as the head's oil plugs'
    taps beside their spot faces), not breaking out. Read only where the top's surface is, its slice at 5mm would
    show the chamfer's face at its side."""

    class Bevelled(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(60 * mm, 40 * mm, 30 * mm)
            self.bevel = Chamfer(8 * mm, edges_between=(self.body.top, self.body.side["+u"]))
            self.hole = Holes(6 * mm, depth=20 * mm, at=[(24 * mm, 0 * mm)]).through(self.body.top)

    assert _edges(Bevelled()) == [], [d.message for d in _edges(Bevelled())]


def test_a_wall_left_under_the_break_out_s_thickness_is_placed_where_it_is_thin():
    """A Ø6 hole 6mm deep from the top whose side lies 0.05mm from a 10 x 10 x 8 pocket's wall: no edge is shared
    with the pocket (the wall is not cut through), so the place is the face its ray leaves the material by, the
    pocket's side, not the top the hole's mouth shares an edge with."""

    class Thin(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(60 * mm, 40 * mm, 30 * mm)
            self.pocket = Extrude(Sketch.rect(10 * mm, 10 * mm).on(self.body.top, offset=(-20 * mm, 0 * mm)),
                                  8 * mm, cut=True)
            self.hole = Holes(6 * mm, depth=6 * mm, at=[(-11.95 * mm, 0 * mm)]).through(self.body.top)

    found = _edges(Thin())
    assert [d.subject for d in found] == [("hole", "pocket")], [d.message for d in found]
    assert "leaves 0.05mm" in found[0].message and "through thin.pocket.side" in found[0].message, found[0].message


def test_a_place_is_left_aside_by_on_alone_and_counted_with_with_():
    """The allow rule over a `Place` flag (`aicad.allows.covered`): `on=` alone covers by the other flags; with
    `with_=`, the place's flags count as the finding's, so `with_` must name the place."""
    from aicad.allows import covered
    from aicad.core.part_class import ScopedAllow
    from aicad.diagnostics import Place

    part = Gallery()
    part.record()
    hole, tap, pocket = part.gallery, part.tap, part.pocket
    flags = frozenset({hole, Place(frozenset({tap}))})
    assert covered(ScopedAllow("hole-edge", "r", (hole,)), flags, "hole-edge")
    assert not covered(ScopedAllow("hole-edge", "r", (tap,)), flags, "hole-edge")  # the place alone: not what fails
    assert covered(ScopedAllow("hole-edge", "r", (hole,), (tap,)), flags, "hole-edge")
    assert not covered(ScopedAllow("hole-edge", "r", (hole,), (pocket,)), flags, "hole-edge")
    assert not covered(ScopedAllow("hole-edge", "r", (hole,)), frozenset({Place(frozenset({hole}))}), "hole-edge")

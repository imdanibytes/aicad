"""F1 Task 6 (spec §3): every hole on a plate listed at its true position in the shop frame, with its kind, size,
depth, seat and screw; a plain Holes(d); a clip's mount tap; holes on a side face; a B-rep hole no feature lists."""
import csv
import io

import pytest

from aicad import M3, M4, M5, M5_FLAT, M6, Assembly, Box, Cut, Cylinder, Datum, Holes, Part, Tool, build, hole, mm, xyz
from aicad.fab.tables import holes_csv, holes_md
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.shop_frame import shop_frame
from aicad.kits.wiring import Clip


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 12 * mm)
        top = self.body.top
        self.cl = Holes(hole.clearance(M5), at=[xyz(x=-30 * mm, y=-20 * mm), xyz(x=30 * mm, y=-20 * mm)]).through(top)
        self.taps = Holes(hole.tapped(M4), 8 * mm, at=[xyz(x=-30 * mm, y=20 * mm), xyz(x=30 * mm, y=20 * mm)]
                          ).through(top)
        self.cb = Holes(hole.clearance(M6, seat="counterbore"), at=[xyz(x=0 * mm, y=0 * mm)]).through(top)
        self.cs = Holes(hole.clearance(M5_FLAT, seat="countersink"), at=[xyz(x=0 * mm, y=20 * mm)]).through(top)
        self.side = Holes(hole.tapped(M3), 6 * mm, at=[xyz(y=-10 * mm, z=6 * mm), xyz(y=10 * mm, z=6 * mm)]
                          ).through(self.body.right)
        self.pilot = Holes(8 * mm, at=[xyz(x=-10 * mm, y=-5 * mm)]).through(top)


class WithClip(Assembly):
    def build(self):
        self.plate = Plate()
        self.c = Clip("HT_MB4A", on=self.plate, face="+z", at=xyz(x=20 * mm, y=-5 * mm), along="x", fix="screw")


@pytest.fixture(scope="module")
def rows():
    r = build(WithClip(), checks=False)
    node = r.built.children["plate"]
    got, diags = hole_rows(node, shop_frame(node, r.profile), r.profile, {}, assembly=r.built)
    return got, diags


def test_every_hole_is_listed_once(rows):
    got, diags = rows
    assert len(got) == 2 + 2 + 1 + 1 + 2 + 1 + 1 and not diags, ([g.feature for g in got], diags)
    assert [g.hole for g in got][:3] == ["A1", "A2", "B1"]


def test_positions_are_the_mouths_in_the_shop_frame(rows):
    got, _ = rows
    [a1] = [g for g in got if g.hole == "A1"]
    # 80 x 60 x 12: the shop frame keeps x along x and z up (the taps' face), its least corner at the origin
    assert (a1.face, a1.x, a1.y, a1.z) == ("+Z", pytest.approx(10.0), pytest.approx(10.0), pytest.approx(12.0))


def test_a_tapped_holes_thread_and_drill_apart(rows):
    got, _ = rows
    [b1] = [g for g in got if g.hole == "B1"]
    assert (b1.kind, b1.size) == ("tapped", "M4x0.7, tap drill Ø3.3") and b1.depth.startswith("thread 8"), b1


def test_seats(rows):
    got, _ = rows
    cb = next(g for g in got if g.feature == "cb[0]")
    cs = next(g for g in got if g.feature == "cs[0]")
    assert cb.kind == "counterbore" and cb.seat.startswith("Ø11") and cs.kind == "countersink" and "90°" in cs.seat


def test_a_side_face_hole_names_its_face_and_setup(rows):
    got, _ = rows
    side = [g for g in got if g.feature.startswith("side")]
    assert {g.face for g in side} == {"+X"} and all(g.setup for g in side)
    assert all(g.x == pytest.approx(80.0) for g in side)  # the mouth on the +x face, in the shop frame


def test_a_plain_hole_and_a_clip_mount(rows):
    got, _ = rows
    [p] = [g for g in got if g.feature == "pilot[0]"]
    assert (p.kind, p.size, p.depth) == ("plain", "Ø8", "thru"), p
    [m] = [g for g in got if g.feature.startswith("c mount")]
    assert m.kind == "tapped" and m.size.startswith("M3"), m


def test_a_hole_no_feature_lists_is_unlisted_hole_with_its_position():
    class Drill(Tool):
        approach = "+z"

        def build(self):
            self.base = Cylinder(2 * mm, 20 * mm)

    class Sneaky(Assembly):
        def build(self):
            self.plate = Plate()
            self.drill = Drill().at(25 * mm, 0 * mm, 6 * mm)
            self.bore = Cut(self.plate, by=self.drill)

    r = build(Sneaky(), checks=False)
    node = r.built.children["plate"]
    _, [d] = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    assert d.code == "unlisted-hole" and "Ø4" in d.message and "(65, 30" in d.message, d.message
    assert "Holes(" in d.message  # the fix: make it a Holes feature


def test_a_milled_slots_round_ends_are_no_unlisted_hole_but_a_drilled_hole_still_is():
    """W4: a slot cut by an `Extrude` (the router's cord ways) has two half-turn ends, the cut's own and no hole; a
    drilled bore beside it, in no `Holes` feature, is still an unlisted hole."""
    from aicad import Extrude, Sketch

    class Drill(Tool):
        approach = "+z"

        def build(self):
            self.base = Cylinder(2 * mm, 20 * mm)

    class Slotted(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(80 * mm, 60 * mm, 12 * mm)
            self.way = Extrude(Sketch.slot(30 * mm, 16 * mm, along="u").on(self.body.top, offset=xyz(x=0 * mm, y=-10 * mm)),
                               12 * mm, cut=True)

    class Sneaky(Assembly):
        def build(self):
            self.plate = Slotted()
            self.drill = Drill().at(25 * mm, 20 * mm, 6 * mm)
            self.bore = Cut(self.plate, by=self.drill)

    r = build(Sneaky(), checks=False)
    assert r.built is not None, [d.message for d in r.diagnostics]
    node = r.built.children["plate"]
    _, found = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    assert [d.code for d in found] == ["unlisted-hole"] and "Ø4" in found[0].message, [d.message for d in found]


def test_the_tables_head_states_the_tolerance(rows):
    got, _ = rows
    md = holes_md([("P01 plate", got)], "ISO 2768-m")
    assert "ISO 2768-m unless noted" in md.splitlines()[2]
    table = list(csv.DictReader(io.StringIO(holes_csv(got))))
    assert list(table[0]) == ["hole", "feature", "face", "x", "y", "z", "kind", "size", "depth", "seat", "for"]


# --- the `for` column, the whole pack, the tolerance head ----------------------------------------------------------

class Tap(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Clear(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 6 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Joint(Assembly):
    def build(self):
        self.block = Tap()
        self.plate = Clear()


def test_for_is_the_screws_bom_id_on_both_its_holes_and_on_a_clip_mount():
    from aicad.hole.kernel.fab_holes import pack_hole_rows, screw_hole_ids
    from aicad.kernel.fab_screws import mount_screws, designation_of, screw_rows

    r = build(Joint(), checks=False)
    rows, _ = screw_rows(r.built, r.profile)
    ids = {designation_of(x): f"F{i + 7}" for i, x in enumerate(rows)}
    assert list(ids.values()) == ["F7"]
    tables, found = pack_hole_rows(r.built, r.profile, screw_hole_ids(rows, [], ids))
    assert not found and {k: [(h.hole, h.for_) for h in v] for k, v in tables.items()} == {
        "joint.block": [("A1", "F7")], "joint.plate": [("A1", "F7")]}, tables
    # the clip's mount tap: the clip's own screw row
    w = build(WithClip(), checks=False)
    clips = mount_screws(w.built)
    cids = {designation_of(c): "F2" for c in clips}
    tables, _ = pack_hole_rows(w.built, w.profile, screw_hole_ids([], clips, cids))
    [m] = [h for h in tables["with_clip.plate"] if h.feature.startswith("c mount")]
    assert m.for_ == "F2", m


def test_a_hole_with_no_screw_and_no_fit_has_an_empty_for_and_a_bores_fit_is_named():
    class Bored(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 12 * mm)
            self.bore = Holes(hole.bore(8 * mm, fit="snug"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    class A(Assembly):
        def build(self):
            self.p = Bored()

    r = build(A(), checks=False)
    node = r.built.children["p"]
    [row], diags = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    assert row.kind == "bore" and row.for_.endswith(" fit") and not diags, row


def test_setups_are_numbered_from_the_shop_frames_up_face(rows):
    got, _ = rows
    top = {g.setup for g in got if g.face == "+Z"}
    assert top == {"setup 1"}, top
    assert all(g.setup.startswith("setup ") for g in got)


def test_the_profiles_tolerance_is_a_cnc_key_defaulting_to_iso_2768_m(tmp_path):
    from aicad.profile import Profile, load_profile
    from aicad.settings import ProfileError

    assert Profile().settings("cnc").tolerance == "ISO 2768-m"
    f = tmp_path / "project.toml"
    f.write_text('[cnc]\ntolerance = "ISO 2768-f"\n')
    assert load_profile(f).settings("cnc").tolerance == "ISO 2768-f"
    f.write_text("[cnc]\ntolerance = 3\n")
    with pytest.raises(ProfileError, match="cnc.tolerance"):
        load_profile(f)


# --- review: a turned frame, a thread shorter than its drill, a clip's mouth ------------------------------------------

class Turned(Part):
    """50 (x) by 10 (y) by 40 (z) at (75..125, 25..35, 5..45), its thickness along y: the shop frame stands it on its
    +y face with the long side along X, so shop X = x - 75, shop Y = 45 - z, shop Z = y - 25 and the -y face is -Z."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(50 * mm, 10 * mm, 40 * mm).at(100 * mm, 30 * mm, 5 * mm)
        self.t = Holes(hole.tapped(M5, thread_length=8 * mm), 11 * mm, at=[xyz(x=90 * mm, z=15 * mm)]
                       ).through(self.body.back)
        self.b = Holes(hole.bore(8 * mm, fit="snug"), at=[xyz(x=115 * mm, z=35 * mm)]).through(self.body.front)


def _turned():
    class A(Assembly):
        def build(self):
            self.p = Turned()

    r = build(A(), checks=False)
    node = r.built.children["p"]
    return hole_rows(node, shop_frame(node, r.profile), r.profile, {})[0]


def test_a_turned_part_lists_each_mouth_in_the_shop_frame_with_the_face_it_is_drilled_from():
    t, b = _turned()
    assert (t.face, t.x, t.y, t.z) == ("+Z", pytest.approx(15.0), pytest.approx(30.0), pytest.approx(10.0)), t
    assert (b.face, b.x, b.y, b.z) == ("-Z", pytest.approx(40.0), pytest.approx(10.0), pytest.approx(0.0, abs=1e-9)), b


def test_a_taps_thread_depth_and_drill_depth_are_two_numbers_and_a_bores_class_is_named():
    t, b = _turned()
    assert t.depth == "thread 8, drill 11", t
    assert (b.kind, b.for_) == ("bore", "H7 fit"), b


def test_a_clips_mount_is_listed_at_its_mouth_on_the_hosts_face(rows):
    got, _ = rows
    [m] = [g for g in got if g.feature.startswith("c mount")]
    # the plate's shop frame shifts its centre (0, 0) to (40, 30); the clip is at x=20, y=-5 on the +z face (z=12)
    assert (m.face, m.x, m.y, m.z) == ("+Z", pytest.approx(60.0), pytest.approx(25.0), pytest.approx(12.0)), m


class CrossDrilledShaft(Part):  # the vise's screw head: a Ø30 shaft end cross-drilled for its handle
    process = "cnc"
    material = "steel"

    def build(self):
        self.head = Cylinder(15 * mm, 30 * mm)
        self.at_ = Datum.frame(at=(15 * mm, 0 * mm, 15 * mm), normal="+x")
        self.bar = Holes(12.5 * mm, depth=30 * mm).through(self.at_)


def test_a_cross_drilled_shaft_is_not_a_hole():
    """The vise's finding: the head's own cylinder read as a Ø30 hole, its one probe landing in the cross hole."""
    from aicad.hole.kernel.fab_holes import brep_holes

    node = build(CrossDrilledShaft()).built
    found = brep_holes(node.local_body.shape)
    assert [2 * max(h.radii) for h in found] == [12.5], found


class HalfBoreCap(Part):  # the router's clamp cap: a Ø52 half-bore in its underside, two M5 through it
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(36 * mm, 84 * mm, 31 * mm)
        self.face = Datum.frame(at=(-18 * mm, 0 * mm, 0 * mm), normal="-x")
        self.half = Holes(hole.bore(52 * mm, fit="slide"), at=[xyz(y=0 * mm, z=0 * mm)]).through(self.face)
        self.allow("hole-edge", on=self.half, reason="a split bore")
        self.screws = Holes(5.5 * mm, at=[xyz(x=0 * mm, y=-34 * mm), xyz(x=0 * mm, y=34 * mm)]).through(self.body.top)


def test_a_half_bore_is_a_hole_only_when_open_ones_are_asked_for():
    """O2 T1: a half-bore is no whole hole (W4); `whole=False` keeps it, on its axis, at its radius."""
    from aicad.hole.kernel.fab_holes import brep_holes

    shape = build(HalfBoreCap()).built.local_body.shape
    assert sorted(2 * max(h.radii) for h in brep_holes(shape)) == [5.5, 5.5]
    [half] = [h for h in brep_holes(shape, whole=False) if 26.0 in h.radii]
    assert abs(abs(half.dir[0]) - 1) < 1e-9 and max(abs(half.origin[1]), abs(half.origin[2])) < 1e-6, half


class PinnedCollar(Part):  # the vise's collar: a ring on a bore, cross-drilled through both walls for its pin
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(14 * mm, 6 * mm)
        self.bore = Holes(hole.bore(16 * mm, fit="slide")).through(self.body.bottom)
        self.at_ = Datum.frame(at=(0 * mm, 14 * mm, 3 * mm), normal="+y")
        self.pin = Holes(4 * mm, depth=28 * mm).through(self.at_)


def test_a_pin_hole_across_a_bore_is_listed_on_both_sides():
    """The vise's finding: the pin hole's far side, past the bore, read as a hole no feature lists."""
    r = build(PinnedCollar())
    _, unlisted = hole_rows(r.built, shop_frame(r.built, r.profile), r.profile, {})
    assert unlisted == [], [d.message for d in unlisted]

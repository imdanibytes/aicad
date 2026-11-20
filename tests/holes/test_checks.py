"""A spec-made Holes adds its own checks to its part's results (M6a Task 5, spec §4, §9 criterion 3): insert wall,
pilot wall, under seat and panel, named after the feature, passing and failing on real models with measured and
expected values and a fix."""
import re

import pytest

from aicad import (M3, M3_FLAT, M3_HEATSET, M4_HEATSET, PANEL_M8, PANEL_M12, Box, Chamfer, Cylinder, Extrude, Holes,
                   Length, Part, Sketch, build, deg, hole, joint, mm)
from aicad.profile import Profile


def checks(result, kind) -> list:
    return [c for c in result.checks if c.name.endswith(f": {kind}")]


class Boss(Part):
    process = "fdm"
    boss_d: Length = 8 * mm

    def build(self):
        self.base = Box(30 * mm, 30 * mm, 3 * mm)
        self.boss = Cylinder(self.boss_d / 2, 10 * mm).on(self.base.top)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.boss.top)


def test_an_insert_boss_wide_enough_passes():
    result = build(Boss())
    [c] = checks(result, "insert wall")
    assert (c.name, c.path, c.passed) == ("inserts: insert wall", "boss", True)
    assert c.measured.value == pytest.approx((8 - 4.2) / 2, abs=1e-3) and c.expected.value == 1.6 * mm
    assert c.message.startswith("insert wall 1.9mm ≥ 1.6mm (M3_HEATSET's min wall)")


def test_a_thin_insert_boss_fails_naming_its_fix():
    result = build(Boss(boss_d=6 * mm))
    [c] = checks(result, "insert wall")
    assert not c.passed and c.measured.value == pytest.approx(0.9, abs=1e-3)
    # M2_5_HEATSET (3.7mm hole, 1.6mm min wall) would leave 1.15mm here: it is not offered (fix round 1). L1:
    # M2_HEATSET's 3.4mm printed hole leaves 0.9 + 2.1·(1 − 1.7/2.1) = 1.3mm, its own 1.3mm minimum, so the
    # smaller-insert hint (M6a) now offers it in the 6mm boss
    assert c.message == ("insert wall 0.9mm < 1.6mm (M3_HEATSET's min wall): add material round the hole: ≥ 1.6mm "
                         "all round (a round boss ≥ 7.4mm across), or use M2_HEATSET")
    assert c.source is not None and c.source.startswith(__file__) and c.location is not None


@pytest.mark.parametrize("boss_d, passed, wall", [(6, True, 1.8), (5, False, 1.3)])
def test_a_pilot_wall_is_half_the_screw(boss_d, passed, wall):
    class Pilot(Part):
        process = "fdm"

        def build(self):
            self.base = Box(30 * mm, 30 * mm, 3 * mm)
            self.boss = Cylinder(boss_d / 2 * mm, 10 * mm).on(self.base.top)
            self.pilot = Holes(hole.pilot(M3, kind="forming"), 8 * mm).through(self.boss.top)

    [c] = checks(build(Pilot()), "pilot wall")
    assert c.passed is passed and c.measured.value == pytest.approx(wall, abs=1e-3)
    if not passed:
        assert c.message == ("pilot wall 1.3mm < 1.5mm (EJOT: a boss about 2·d): add material round the hole: "
                             "≥ 1.5mm all round (a round boss ≥ 5.4mm across)")


def lid(spec, thickness):
    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, thickness * mm)
            self.screws = Holes(spec, at=[(-8 * mm, 0 * mm), (8 * mm, 0 * mm)]).through(self.plate.bottom)

    return Lid()


@pytest.mark.parametrize("thickness, passed, left", [(3, True, 1.14), (2, False, 0.14)])
def test_under_a_countersink(thickness, passed, left):
    [c] = checks(build(lid(hole.clearance(M3_FLAT, seat="countersink"), thickness)), "under seat")
    assert c.name == "screws: under seat" and c.passed is passed
    assert c.measured.value == pytest.approx(left, abs=2e-3)
    if not passed:  # two holes: the worst is named
        assert re.match(r"under seat 0\.14mm < 0\.8mm \(the profile's \[fdm\] min_wall\) "
                        r"\(in lid\.screws hole [01] at \(-?8mm, 0mm\)\): ", c.message)
        assert "thicken the part to ≥ 2.66mm at the hole" in c.message


def test_under_seat_on_a_machined_part_says_whose_min_wall_it_holds():
    """Minor 2: every process is held to the profile's [fdm] min_wall under a seat (aicad's one wall setting), and a
    part that is not printed is told so."""
    part = lid(hole.clearance(M3_FLAT, seat="countersink"), 2)
    type(part).process = "cnc"
    [c] = checks(build(part), "under seat")
    assert not c.passed and "(the profile's [fdm] min_wall, which a cnc part is held to too)" in c.message


@pytest.mark.parametrize("thickness, passed", [(4, True), (3.5, False)])
def test_under_a_counterbore(thickness, passed):
    [c] = checks(build(lid(hole.clearance(M3, seat="counterbore"), thickness)), "under seat")
    assert c.passed is passed and c.measured.value == pytest.approx(thickness - 3.2, abs=2e-3)


def panel(part, wall):
    class Panel(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 40 * mm, wall * mm)
            self.mount = Holes(hole.panel(part)).through(self.plate.top)

    return Panel()


@pytest.mark.parametrize("part, wall, passed", [(PANEL_M8, 3, True), (PANEL_M8, 5, False), (PANEL_M8, 1.5, False),
                                                (PANEL_M12, 4.5, True), (PANEL_M12, 1, True)])
def test_a_panel_parts_wall(part, wall, passed):
    [c] = checks(build(panel(part, wall)), "panel")
    assert c.passed is passed and c.measured.value == pytest.approx(wall, abs=2e-3)
    if part is PANEL_M8 and wall == 5:
        assert c.message.startswith("panel 5mm > 4mm (PANEL_M8's panel, 2mm to 4mm): thin the wall at the hole to "
                                    "4mm or less")


def test_a_diameter_hole_brings_no_checks():
    class Plain(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.h = Holes(4 * mm).through(self.body.top)

    assert build(Plain()).checks == []


def test_the_automatic_checks_run_even_when_checks_raises():
    class Raising(Boss):
        def checks(self):
            raise RuntimeError("boom")

    result = build(Raising())
    assert checks(result, "insert wall") and any(c.name == "checks" and not c.passed for c in result.checks)


def test_a_through_pilot_in_a_boss_thinner_than_its_rays_reads_its_wall_inside_the_boss():
    """A through hole's depth comes from rays beside it; in a boss too thin for the outer ring (1.25·r + 0.05mm)
    the ring just outside the bore finds it, so the wall is read inside the boss, not in its top face's plane."""
    class Thin(Part):
        process = "fdm"

        def build(self):
            self.base = Box(30 * mm, 30 * mm, 3 * mm)
            self.boss = Cylinder(1.5 * mm, 10 * mm).on(self.base.top)
            self.pilot = Holes(hole.pilot(M3, kind="forming")).through(self.boss.top)

    [c] = checks(build(Thin()), "pilot wall")
    assert not c.passed and c.measured.value == pytest.approx(0.3, abs=1e-3)
    assert 3 < c.location[2] < 12  # inside the boss (its top face is at z=13)


def test_a_smaller_insert_is_offered_only_when_it_would_pass():
    """M2_5_HEATSET's hole is 3.7mm on FDM and its min wall 1.6mm: in a 7mm boss (1.4mm round M3_HEATSET's 4.2mm
    hole) it leaves 1.65mm, so it is offered; in a 6mm boss it would leave 1.15mm, so it is not."""
    [c] = checks(build(Boss(boss_d=7 * mm)), "insert wall")
    assert not c.passed and c.measured.value == pytest.approx(1.4, abs=1e-3)
    assert c.message.endswith("a round boss ≥ 7.4mm across), or use M2_5_HEATSET")
    [c] = checks(build(Boss(boss_d=6 * mm)), "insert wall")
    assert "M2_5_HEATSET" not in c.message


class PocketLid(Part):
    """Two countersinks from below; a pocket from the top over the second one (world x=-8: the bottom face's u
    runs along -x) is deeper than the plate's 3mm less the 1.86mm cone, so that cone opens into the pocket."""
    process = "fdm"

    def build(self):
        self.plate = Box(30 * mm, 30 * mm, 3 * mm)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                            at=[(-8 * mm, 0 * mm), (8 * mm, 0 * mm)]).through(self.plate.bottom)
        self.pocket = Extrude(Sketch.rect(10 * mm, 10 * mm).on(self.plate.top, offset=(-8 * mm, 0 * mm)), 1.5 * mm,
                              cut=True)


def test_a_seat_that_breaks_into_a_pocket_fails_though_its_sibling_measures():
    [c] = checks(build(PocketLid()), "under seat")
    assert not c.passed and c.measured.value == 0
    assert c.message == ("under seat 0mm < 0.8mm (the profile's [fdm] min_wall) (in pocket_lid.screws hole 1 at "
                         "(8mm, 0mm)): "
                         "the countersink breaks through into empty space: move the hole, or thicken the part to "
                         "≥ 2.66mm at the hole")
    assert c.location is not None and c.location[0] < 0


def test_a_hole_with_no_material_round_it_fails_though_its_sibling_measures():
    class OffPlate(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 10 * mm)
            self.pilots = Holes(hole.pilot(M3, kind="forming"),
                                at=[(0 * mm, 0 * mm), (25 * mm, 0 * mm)]).through(self.plate.top)

    [c] = checks(build(OffPlate()), "pilot wall")
    assert not c.passed and c.measured.value == 0
    assert c.message == ("pilot wall 0mm < 1.5mm (EJOT: a boss about 2·d) (in off_plate.pilots hole 1 at (25mm, 0mm)): "
                         "no material round the hole: move it onto the part, or add material round it")
    assert c.location is not None


def test_a_hole_that_breaks_out_of_the_side_fails_naming_where_to_move_it():
    """An insert 2.5mm from a plate's edge: the wall toward the edge is 0.4mm; the hole is moved, not given a boss."""
    class Edge(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 10 * mm)
            self.inserts = Holes(hole.insert(M3_HEATSET), at=[(12.5 * mm, 0 * mm)]).through(self.plate.top)

    [c] = checks(build(Edge()), "insert wall")
    assert not c.passed and c.measured.value == pytest.approx(0.4, abs=1e-3)
    assert c.message == ("insert wall 0.4mm < 1.6mm (M3_HEATSET's min wall): move the hole ≥ 1.2mm away from its "
                         "thin side (facing +x), so its centre is ≥ 3.7mm from that face, or add material there")


def test_a_thin_collar_at_the_mouth_of_an_insert_hole_is_read():
    """A 0.7mm-tall 5mm collar on an 8mm boss: the insert's knurl starts in it, 0.4mm of wall."""
    class Collar(Part):
        process = "fdm"

        def build(self):
            self.base = Box(30 * mm, 30 * mm, 3 * mm)
            self.boss = Cylinder(4 * mm, 9.3 * mm).on(self.base.top)
            self.collar = Cylinder(2.5 * mm, 0.7 * mm).on(self.boss.top)
            self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.collar.top)

    [c] = checks(build(Collar()), "insert wall")
    assert not c.passed and c.measured.value == pytest.approx(0.4, abs=1e-3)
    assert c.location[2] > 12.3  # in the collar (z 12.3 to 13)


def test_the_worst_instance_of_a_pattern_is_named_by_its_index():
    class Posts(Part):
        process = "fdm"

        def build(self):
            self.base = Box(40 * mm, 20 * mm, 3 * mm)
            self.posts = Cylinder(4 * mm, 8 * mm).on(self.base.top).at_each([(-10 * mm, 0 * mm), (10 * mm, 0 * mm)])
            self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
            self.notch = Extrude(Sketch.rect(2 * mm, 10 * mm).on(self.posts[1].top, offset=(3.5 * mm, 0 * mm)),
                                 5 * mm, cut=True)  # leaves 0.4mm of post beside instance 1's hole

    [c] = checks(build(Posts()), "insert wall")
    assert not c.passed and c.measured.value == pytest.approx(0.4, abs=1e-3)
    assert "(in posts.inserts[1]): " in c.message


def test_a_placed_parts_check_is_located_in_the_world():
    class Block(Part):
        def build(self):
            self.block = Box(30 * mm, 30 * mm, 10 * mm)
            self.port("mount", self.block.top)

    class Cover(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 3 * mm)
            self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink")).through(self.plate.bottom)
            self.port("mount", self.plate.bottom)

    class Assy(Part):
        def build(self):
            self.block = Block()
            self.cover = Cover()
            joint(self.block.mount, self.cover.mount)

    [c] = checks(build(Assy()), "under seat")
    assert c.path == "assy.cover" and c.passed
    assert c.location[2] == pytest.approx(10 + 1.86 + 1e-3, abs=1e-6)  # the cover sits on the block's top, z=10


def test_a_hole_that_opens_through_the_side_reads_0mm_facing_the_opening():
    class Edge(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 10 * mm)
            self.inserts = Holes(hole.insert(M3_HEATSET), at=[(-8 * mm, 0 * mm), (13.5 * mm, 0 * mm)]).through(
                self.plate.top)

    [c] = checks(build(Edge()), "insert wall")
    assert not c.passed and c.measured.value == 0
    assert c.message == ("insert wall 0mm < 1.6mm (M3_HEATSET's min wall) (in edge.inserts hole 1 at (13.5mm, 0mm)): "
                         "the hole breaks out of the material (facing +x): move it away from that side, or fill the "
                         "opening")


def test_a_panel_hole_too_near_an_edge_fails_though_its_sibling_measures():
    class Panel(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 40 * mm, 3 * mm)
            self.mount = Holes(hole.panel(PANEL_M8), at=[(-8 * mm, 0 * mm), (17 * mm, 0 * mm)]).through(
                self.plate.top)

    [c] = checks(build(Panel()), "panel")
    assert not c.passed and c.measured.value == 0
    assert c.message.startswith("panel 0mm < 2mm (PANEL_M8's panel, 2mm to 4mm) (in panel.mount hole 1 at (17mm, "
                                "0mm)): the hole is too near an edge or an opening (no wall 5.3mm from its centre)")


def side_insert(insert, chamfer=None):
    """An insert drilled sideways (a horizontal axis: a teardrop on FDM) into a solid 30mm block, its mouth
    optionally given a lead-in chamfer."""
    class Block(Part):
        process = "fdm"

        def build(self):
            self.block = Box(30 * mm, 30 * mm, 30 * mm)
            self.inserts = Holes(hole.insert(insert)).through(self.block.right)
            if chamfer is not None:
                self.lead_in = Chamfer(chamfer * mm, edges_between=(self.block.right, self.inserts.wall))

    return Block()


@pytest.mark.parametrize("chamfer", [0.5, 0.8, 1.0, 1.5])
def test_a_lead_in_chamfer_on_a_teardropped_insert_is_not_an_opening(chamfer):
    """The chamfer flares the mouth past the teardrop's outline at the shallowest slice; that is the hole's own
    mouth, not a breakout: the wall is the block's, 15 − 1.2·2.1 = 12.48mm toward the clip."""
    [c] = checks(build(side_insert(M3_HEATSET, chamfer)), "insert wall")
    assert c.passed and c.measured.value == pytest.approx(12.48, abs=1e-2)


@pytest.mark.parametrize("insert", [M3_HEATSET, M4_HEATSET])
@pytest.mark.parametrize("overhang", [45, 30, 25])
def test_a_teardrop_cut_for_a_stricter_overhang_is_read_to_its_own_outline(insert, overhang):
    """At 30deg the clip's corners reach about 1.285·r, past a 45deg teardrop's; the outline is the one cut."""
    [c] = checks(build(side_insert(insert), Profile(sections={"fdm": {"max_overhang": overhang * deg}})), "insert wall")
    r = (insert.hole_d.value + 0.2) / 2
    assert c.passed and c.measured.value == pytest.approx(15 - 1.2 * r, abs=1e-2)


def test_a_hole_that_opens_into_a_pocket_beside_it_still_fails():
    """A slot 2 to 4mm from the hole's axis, deeper than the hole: the rays toward it cross the hole and the slot
    and meet material beyond, past the hole's outline at every depth: an opening, not a 26mm wall."""
    class Slotted(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 10 * mm)
            self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.plate.top)
            self.slot = Extrude(Sketch.rect(2 * mm, 10 * mm).on(self.plate.top, offset=(3 * mm, 0 * mm)), 8 * mm,
                                cut=True)

    [c] = checks(build(Slotted()), "insert wall")
    assert not c.passed and c.measured.value == 0
    assert "the hole breaks out of the material (facing +x)" in c.message


def test_a_lead_in_chamfer_on_a_through_pilot_or_a_panel_hole_is_not_an_opening():
    """A through hole's depth and a panel's wall are read along its axis from a ring beside it; a 1mm lead-in
    chamfer puts the rings nearest the bore in the mouth's void, so the ring is read farther out."""
    class Plate(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 10 * mm)
            self.pilot = Holes(hole.pilot(M3, kind="forming"), at=[(-8 * mm, 0 * mm)]).through(self.plate.top)
            self.lead_in = Chamfer(1 * mm, edges_between=(self.plate.top, self.pilot.wall))

    [c] = checks(build(Plate()), "pilot wall")
    assert c.passed and 3 < c.location[2] < 10

    class Panel(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 40 * mm, 3 * mm)
            self.mount = Holes(hole.panel(PANEL_M12)).through(self.plate.top)
            self.lead_in = Chamfer(1.5 * mm, edges_between=(self.plate.top, self.mount.wall))

    [c] = checks(build(Panel()), "panel")
    assert c.passed and c.measured.value == pytest.approx(3, abs=2e-3)


@pytest.mark.parametrize("wall, chamfer", [(3, 1.0), (3, 1.2), (2, 0.6)])
def test_a_lead_in_chamfer_on_a_pilot_through_a_thin_wall_is_not_an_opening(wall, chamfer):
    """A through hole's slices scale with the wall, so a lead-in reaches two of them in a thin one; a slice where
    most rays land past the outline is the mouth's flare, not a void."""
    class Wall(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(20 * mm, 20 * mm, wall * mm)
            self.pilot = Holes(hole.pilot(M3, kind="forming")).through(self.plate.top)
            self.lead_in = Chamfer(chamfer * mm, edges_between=(self.plate.top, self.pilot.wall))

    [c] = checks(build(Wall()), "pilot wall")
    assert c.passed and c.measured.value == pytest.approx(10 - 1.2, abs=1e-2)


@pytest.mark.parametrize("depth", [0.8, 1.2])
def test_a_shallow_notch_opening_an_inserts_mouth_fails(depth):
    """A 2mm-wide notch from the axis outward, only `depth` deep (the shallowest slice): a few bearings land past
    the outline, a minority of the slice: they face a void, the hole breaks out there."""
    class Notched(Part):
        process = "fdm"

        def build(self):
            self.block = Box(30 * mm, 30 * mm, 30 * mm)
            self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.block.top)
            self.notch = Extrude(Sketch.rect(8 * mm, 2 * mm).on(self.block.top, offset=(4 * mm, 0 * mm)),
                                 depth * mm, cut=True)

    [c] = checks(build(Notched()), "insert wall")
    assert not c.passed and c.measured.value == 0
    assert "the hole breaks out of the material (facing +x)" in c.message

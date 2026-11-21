"""The `hole-edge` lint (`kernel.hole_edge`): a hole that breaks out of its body's edge warns on every process (a
bought-in part's model too); a made part's bore under 1·d of wall from the edge warns; nut traps are not read; an
allow on the feature silences it. And the case that brought it in: a board whose hole pattern was kept from a smaller
outline (the router's controller), and the Board's wells, narrowed so a maker's hole near the edge stays inside it."""
import pytest

from aicad import M3, M4, M5, Box, Holes, Part, build, hole, mm, thread
from aicad.kits.cnc import Board
from aicad.kits.cnc.boards import WELL, WELL_WALL, well_d
from aicad.kits.cnc.board_data import BOARDS, MKS_DLC32
from aicad.profile import Profile

PROFILES = {"cnc": Profile(process="cnc", material="aluminium_6061"), "fdm": Profile(process="fdm"),
            "sls": Profile(process="sls"), "none": Profile(process="none")}


class Plate(Part):
    """A 40 x 30 x 8 plate, one hole `x` off its middle along its 40mm side (its edge at 20)."""

    process = "cnc"
    material = "aluminium_6061"
    x = 0.0
    spec = None

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 8 * mm)
        self.holes = Holes(self.spec if self.spec is not None else 4 * mm, at=[(self.x * mm, 0 * mm)]
                           ).through(self.body.top)


def _found(x, process="cnc", spec=None, **more):
    P = type("P", (Plate,), {"x": x, "process": process, "spec": spec, **more})
    return [d for d in build(P(), PROFILES[process]).diagnostics if d.code == "hole-edge"]


@pytest.mark.parametrize("process", ["cnc", "fdm", "sls", "none"])
def test_a_hole_through_the_edge_breaks_out_on_every_process(process):
    found = _found(18.5, process)  # Ø4 at 18.5: its side 0.5mm past the edge
    assert [(d.level, d.measured) for d in found] == [("warning", "0.00mm")]
    assert "break" in found[0].message and "self.holes" in found[0].message


@pytest.mark.parametrize("process", ["cnc", "fdm", "sls", "none"])
def test_a_hole_tangent_to_the_edge_breaks_out(process):
    assert [d.measured for d in _found(18.0, process)] == ["0.00mm"]


@pytest.mark.parametrize("process", ["cnc", "fdm", "sls"])
def test_a_made_parts_fastener_hole_under_1_2_d_from_the_edge_is_an_info(process):
    spec = hole.clearance(M4)  # Ø4.5 under cnc (nominal), larger on FDM by its allowance
    d = spec.resolve(process, PROFILES[process]).segments[-1].d
    found = _found(20 - 1.2 * d + 0.3, process, spec)  # its centre 0.3mm short of 1.2·d in
    assert [(f.level, f.expected) for f in found] == [("info", f">= {1.2 * d:g}mm")], [f.message for f in found]
    assert float(found[0].measured.removesuffix("mm")) == pytest.approx(1.2 * d - 0.3, abs=0.01)
    assert "EN 1993-1-8" in found[0].message
    assert _found(20 - 1.2 * d - 0.05, process, spec) == []


def test_a_tapped_holes_edge_distance_is_read_by_its_screws_diameter():
    found = _found(20 - 5.5, "cnc", hole.tapped(M5))  # 5.5mm in: under 1.2 x 5 = 6, over 1.2 x its 4.2 drill
    assert [f.expected for f in found] == [">= 6mm"]


def test_a_plain_diameter_hole_near_the_edge_is_not_a_fastener():
    assert _found(17.0, "cnc") == []  # Ø4 at 1mm of wall: no break-out, no purpose to read an edge distance by


def test_a_bought_in_parts_hole_near_its_edge_is_the_makers():
    assert _found(17.0, "none", hole.clearance(M4)) == []  # 0.75mm of wall: only a break-out is read on "none"


def test_a_counterbores_seat_is_read_too():
    found = _found(16.5, spec=hole.clearance(M4, seat="counterbore"))  # Ø8 seat at 16.5: 0.5 past the edge
    seat = [d for d in found if d.measured == "0.00mm"]
    assert seat and "its seat" in seat[0].message


def test_a_hole_in_the_middle_reads_nothing():
    assert _found(0.0) == [] and _found(0.0, spec=hole.clearance(M3, seat="counterbore")) == []


def test_an_allow_on_the_feature_silences_it():
    class Allowed(Plate):
        x = 18.5

        def build(self):
            super().build()
            self.allow("hole-edge", on=self.holes, reason="a half hole, meant")

    found = [d for d in build(Allowed(), PROFILES["cnc"]).diagnostics if d.code == "hole-edge"]
    assert all(d.suppressed_reason for d in found) and found


def test_nut_traps_are_not_read():
    class Trap(Plate):
        def build(self):
            self.body = Box(40 * mm, 30 * mm, 8 * mm)
            self.holes = Holes(hole.nut_trap(M3), at=[(17 * mm, 0 * mm)]).through(self.body.top)

    assert [d for d in build(Trap(), PROFILES["fdm"]).diagnostics if d.code == "hole-edge"] == []


@pytest.mark.parametrize("name", sorted(BOARDS))
def test_every_catalogue_boards_wells_stay_inside_it(name):
    s = BOARDS[name]
    found = [d for d in build(Board(spec=s), PROFILES["none"]).diagnostics if d.code == "hole-edge"]
    assert found == [], [d.message for d in found]
    assert well_d(s).value <= WELL.value


def test_the_wells_narrow_only_where_a_hole_is_near_the_edge():
    assert well_d(MKS_DLC32).value == pytest.approx(2 * (4 - WELL_WALL.value))  # its holes 4mm in
    from dataclasses import replace
    roomy = replace(MKS_DLC32, length=120 * mm, width=100 * mm,
                    holes=tuple((x + 15 * mm, y + 15 * mm) for x, y in MKS_DLC32.holes))
    assert well_d(roomy) == WELL


def test_a_pattern_kept_from_a_smaller_outline_with_full_wells_breaks_out():
    """The router's first controller: a 100 x 75 board on the DLC32's 90 x 70 corner holes, its Ø8 wells 4mm in."""
    from dataclasses import replace

    class Wide(Board):
        def build(self):
            super().build()
            self.wells.r = WELL.value / 2  # the wells as they were cut before well_d

    s = replace(MKS_DLC32, name="CTRL_100x75", length=100 * mm, width=75 * mm)
    found = [d for d in build(Wide(spec=s), PROFILES["none"]).diagnostics if d.code == "hole-edge"]
    assert [d.measured for d in found] == ["0.00mm"] and "wells" in found[0].message


def test_a_modelled_thread_is_read_past_its_roots_not_as_a_break_out():
    """A printed M10 (its thread modelled on FDM): a ray through a seam between the thread's faces crosses it once,
    and the thread's roots past the tap drill are its side, not an opening (the slide's carriage read 0mm)."""
    class Nut(Part):
        process = "fdm"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 12 * mm)
            self.tapped = Holes(hole.tapped(thread.metric("M10"))).through(self.body.top)

    found = [d for d in build(Nut(), PROFILES["fdm"]).diagnostics if d.code == "hole-edge"]
    assert found == [], [d.message for d in found]


def _bossed(wall: float):
    """The hole-edge findings on a 1-1/8in tube (`wall` mm) with two Ø6.5 bottle-boss holes drilled 2mm deep radially
    through its wall into its bore (the bike's down tube): the holes' deeper slices lie in the bore."""
    from aicad import Assembly, Datum
    from aicad.kits import weld

    class Bossed(weld.Tube):
        def build(self):
            super().build()
            r = self.od.value / 2
            self.boss_at = Datum.frame(at=(r * mm, 0 * mm, 0.45 * self.length), normal="+x")
            self.bosses = Holes(6.5 * mm, depth=2 * mm, at=[(0 * mm, 0 * mm), (0 * mm, 64 * mm)]).through(self.boss_at)

    class Frame(Assembly):
        def build(self):
            self.down = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 600 * mm), od=28.575 * mm, wall=wall * mm,
                                  cls=Bossed)

    return [d for d in build(Frame(), Profile()).diagnostics if d.code == "hole-edge"]


@pytest.mark.parametrize("wall", [0.889, 1.245, 1.651])
def test_a_radial_hole_into_a_thin_tubes_bore_does_not_break_out(wall):
    """Review (loads from the model, D): the rays of a slice in the bore, along the tube, meet nothing; the line
    beside the hole that way left the wall above the slice, so the slice is past the material, not a break-out (it
    read "wall 0, breaks out" on the bike's .035in and .049in tubes)."""
    assert _bossed(wall) == [], [d.message for d in _bossed(wall)]


@pytest.mark.parametrize("z", [5.0, 3.0])
def test_a_channel_crossing_a_holes_side_still_breaks_out(z):
    """The other side of that fix: a Ø6 channel from the plate's side into a Ø20 bore (the router's motor plates' key
    channel into the pilot), at mid-depth (the line beside the bore that way meets the material again below it) or
    down to the plate's far face (it does not, but the bore's other sides run to its end: it does not end in a
    cavity, as a boss hole into a tube's bore does): the bore's slices there break out, as before."""
    from aicad import Datum

    class Channelled(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 10 * mm)
            self.bore = Holes(20 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.top)
            self.side = Datum.frame(at=(0 * mm, 20 * mm, z * mm), normal="+y")
            self.channel = Holes(6 * mm, 11 * mm, at=[(0 * mm, 0 * mm)]).through(self.side)

    found = [d for d in build(Channelled(), PROFILES["cnc"]).diagnostics if d.code == "hole-edge"]
    bore = [d for d in found if "self.bore" in d.message]
    assert [d.level for d in bore] == ["warning"] and bore[0].measured == "0.00mm", [d.message for d in found]


class Fitting(Part):
    """A turned Ø20 x 15 brass fitting about its z, an M12 tapped bore down its axis (the valve's body and bonnet: its
    centre 10mm from the round edge, under EN 1993-1-8's 1.2 x 12) and an M3 cross hole 2.5mm under its top face
    (under 1.2 x 3.4)."""

    process = "turn"
    material = "brass"

    def build(self):
        from aicad import M12, Cylinder, Datum

        self.body = Cylinder(10 * mm, 15 * mm)
        self.bore = Holes(hole.tapped(M12), depth=10 * mm).through(self.body.top)
        self.side_at = Datum.frame(at=(10 * mm, 0 * mm, 12.5 * mm), normal="+x")
        self.cross = Holes(hole.clearance(M3), depth=3 * mm).through(self.side_at)


def test_a_turned_parts_coaxial_bore_is_not_read_against_a_plates_edge_rule():
    """The valve's review: `hole-edge` read the G3/4 socket and the M36 bore against EN 1993-1-8's plate edge distance;
    `fluid.walls_ok` covers a turned fitting's wall. An off-axis hole on it is still read."""
    found = [d for d in build(Fitting(), Profile(process="turn", material="brass")).diagnostics
             if d.code == "hole-edge"]
    assert [d.path for d in found if "bore" in d.message] == []
    assert [(d.level, d.message.split(":")[0]) for d in found] == [("info", "fitting.cross")], [d.message for d in found]

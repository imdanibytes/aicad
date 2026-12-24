"""M2d Task 3: the four lints with measured thresholds (spec §4.2, M2d §2),
on parts written here. Oracles are closed forms and vector arithmetic
written in this file, never the lint's own helpers.

- `port-obstructed`: a face port whose face has material of its own part
  standing on it, sampled on a 25 x 25 grid over the face's original
  outline; fires at max(1mm², 1% of the outline).
- `load-on-brace`: a loaded face port whose face meets the load, θ from the
  face's inward normal, at 10deg < θ < 80deg or θ > 100deg.
- `load-across-layers` (fdm): a load within 45deg of the print direction,
  unless it presses toward the bed over a column under 90% of the face.
- `opening-too-small`: a `Tool` with an `approach`, swept out along it,
  overlaps a part other than its host."""
import math
import re
from pathlib import Path

import pytest

from aicad import USB_C, Assembly, Box, Cut, Datum, Extrude, Holes, Part, Sketch, build, joint, mm
from aicad.diagnostics import allowable
from aicad.kits.electronics import Plug
from aicad.lints import lints, processes_of
from aicad.kit import every_kit
from aicad.process import processes
from aicad.profile import Profile


def of(result, code):
    return [d for d in result.diagnostics if d.code == code]


def _level(diags, code):
    assert all(d.level == lints()[code].level for d in diags), [d.level for d in diags]


# --- port-obstructed ------------------------------------------------------------------------------

# The f6ab7e0 bracket's geometry: a 40 x 100 x 5mm arm (x -20..20, y -50..50, z 0..5), the upright 40 x 5mm
# on its back edge (y 45..50), and a 5mm gusset (x -2.5..2.5) whose foot runs 0.8 x 95 = 76mm forward
# from the upright (y -31..45). Covered: (40·5 + 5·76) / (40·100) = 14.5% of the arm's top.
COVERED = (40 * 5 + 5 * 76) / (40 * 100) * 100
# The grid decides whether it fires; the share it reports is measured from the material standing there.


class Bracket(Part):
    process = "sls"
    seat_on = "top"  # which face of the arm the seat port is on
    holes = False
    braced = True

    def build(self):
        self.shelf = Extrude(Sketch.rect(40 * mm, 100 * mm), 5 * mm)
        self.upright = Extrude(Sketch.rect(40 * mm, 5 * mm).on(self.shelf.end, offset=(0 * mm, 47.5 * mm)), 75 * mm)
        self.gusset_plane = Datum.frame(at=(-2.5 * mm, 0 * mm, 0 * mm), normal="+x")
        if self.braced:
            self.gusset = Extrude(Sketch.polygon(points=[
                (45 * mm, 5 * mm), (45 * mm, 65 * mm), (-31 * mm, 5 * mm)]).on(self.gusset_plane), 5 * mm)
        if self.holes:
            self.screws = Holes(4.5 * mm, at=[(-10 * mm, -25 * mm), (10 * mm, -25 * mm)]).through(self.shelf.end)
        self._seat = self.port("seat", self.shelf.end if self.seat_on == "top" else self.shelf.start)


def bracket(**attrs) -> Part:
    return type("Bracket", (Bracket,), attrs)()


def test_port_obstructed_fires_on_the_face_the_upright_and_gusset_stand_on():
    result = build(bracket())
    [d] = of(result, "port-obstructed")
    _level([d], "port-obstructed")
    assert d.path == "bracket.seat"
    assert d.message.startswith("bracket.seat is on shelf.end, but upright and gusset stand on ")
    pct = float(re.search(r"stand on (\d+(?:\.\d+)?)% of it", d.message).group(1))
    assert pct == pytest.approx(COVERED, abs=0.05), (pct, COVERED)
    assert "put the port on the face nothing stands on (shelf.start), or move what stands there to the other " \
           "side" in d.message
    part = result.built.part
    assert d.flags == frozenset({part.ports["seat"], part.upright, part.gusset})
    assert d.source == part.ports["seat"]._source


def test_port_obstructed_does_not_fire_on_the_underside_cut_by_holes_only():
    result = build(bracket(seat_on="bottom", holes=True))
    assert of(result, "port-obstructed") == []


def test_an_upright_along_the_faces_edge_alone_does_not_fire():
    # the upright covers the arm's back 5mm, edge to edge: a shelf butts against it; only the gusset, inside
    # the rest of the face, obstructs (the first test)
    assert of(build(bracket(braced=False)), "port-obstructed") == []


class Plate(Part):
    """A 100 x 100mm plate with a boss on its top against its +y edge (a boss inside the outline is an
    interior island, exempt when nothing is joined): 0.45% (5 x 9mm) is under the 1% threshold (100mm²),
    1.44% (12 x 12mm) over it. The grid's cells are 4 x 4mm, centred on multiples of 4mm: the small boss
    (x -2.5..2.5, y 41..50) holds 1 x 2 cell centres (32mm²), the large one (x -6..6, y 38..50) 3 x 3
    (144mm², 1.44%)."""

    boss = (5, 9, 45.5)  # (dx, dy, v offset) in mm

    def build(self):
        self.base = Box(100 * mm, 100 * mm, 5 * mm)
        dx, dy, v = self.boss
        self.knob = Box(dx * mm, dy * mm, 5 * mm).on(self.base.top, offset=(0 * mm, v * mm))
        self.port("top", self.base.top)


def test_port_obstructed_respects_its_threshold():
    small = type("Plate", (Plate,), {"boss": (5, 9, 45.5)})()
    assert 5 * 9 / (100 * 100) < 0.01  # 0.45%: under the threshold
    assert of(build(small), "port-obstructed") == []
    large = type("Plate", (Plate,), {"boss": (12, 12, 44)})()
    assert 12 * 12 / (100 * 100) > 0.01
    [d] = of(build(large), "port-obstructed")
    assert d.message.startswith("plate.top is on base.top, but knob stands on 1.4% of it")


class Based(Part):
    """A 40 x 40 x 5mm base whose top port has a 10 x 10 x 5mm boss on it (100 / 1600 = 6.25% covered)."""

    process = "fdm"

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 5 * mm)
        self.boss = Box(10 * mm, 10 * mm, 5 * mm).on(self.base.top)
        self.port("top", self.base.top)


class Cover(Part):
    """A 40 x 40 x 2mm cover, optionally with a 12 x 12mm hole the boss locates in."""

    process = "fdm"
    hole = False

    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 2 * mm)
        if self.hole:
            self.socket = Extrude(Sketch.rect(12 * mm, 12 * mm).on(self.plate.top), None, cut=True)
        self.port("bottom", self.plate.bottom)


def stack(hole: bool) -> Part:
    class Stack(Assembly):
        def build(self):
            self.base = Based()
            self.cover = type("Cover", (Cover,), {"hole": hole})()
            joint(self.base.top, self.cover.bottom)

    return Stack()


def test_a_joined_part_that_cuts_through_what_stands_there_fires():
    [d] = of(build(stack(hole=False)), "port-obstructed")
    assert d.message.startswith("stack.base.top is on base.top, but boss stands on ")
    assert "stack.cover, joined here, cuts through it" in d.message


def test_a_joined_part_that_clears_what_stands_there_does_not():
    # the boss (10 x 10mm) locates in the cover's 12 x 12mm hole: meant to stand there
    assert of(build(stack(hole=True)), "port-obstructed") == []


def test_port_obstructed_can_be_allowed_on_the_port():
    class Allowed(Bracket):
        def build(self):
            super().build()
            self.allow("port-obstructed", reason="a hanger, not a shelf", on=self._seat)

    [d] = of(build(Allowed()), "port-obstructed")
    assert d.suppressed_reason == "a hanger, not a shelf"


# --- load-on-brace ---------------------------------------------------------------------------------


class Arm(Part):
    """A 40 x 100 x 5mm arm; `face` is the port's face, `load` its load."""

    process = "sls"
    face = "top"
    load = "down"

    def build(self):
        self.base = Box(40 * mm, 100 * mm, 5 * mm)
        self.port("shelf", getattr(self.base, self.face), load=self.load)


def arm(**attrs) -> Part:
    return type("Arm", (Arm,), attrs)()


def _theta(normal, load) -> float:
    """The angle between `load` and the face's inward normal (-normal), in degrees."""
    n = math.sqrt(sum(c * c for c in normal))
    lo = math.sqrt(sum(c * c for c in load))
    cos = -sum(a * b for a, b in zip(normal, load)) / (n * lo)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def test_a_load_down_on_the_arms_top_face_does_not_fire():
    assert _theta((0, 0, 1), (0, 0, -1)) == 0.0
    assert of(build(arm()), "load-on-brace") == []


def test_a_load_down_on_the_underside_pulls_off_and_fires():
    assert _theta((0, 0, -1), (0, 0, -1)) == 180.0
    [d] = of(build(arm(face="bottom")), "load-on-brace")
    _level([d], "load-on-brace")
    assert d.path == "arm.shelf"
    assert d.message.startswith("arm.shelf's load (-z) pulls the mating part off its face (normal -z)")
    assert 'give the load in its own axes (load="+z")' in d.message


def test_an_upside_down_model_with_its_load_in_its_own_axes_does_not_fire():
    assert _theta((0, 0, -1), (0, 0, 1)) == 0.0
    assert of(build(arm(face="bottom", load="+z")), "load-on-brace") == []


class Slope(Part):
    """A 20 x 20 x 5mm pad on a frame tilted `tilt` degrees from +z about x; the port is its top."""

    process = "sls"
    tilt = 45.0

    def build(self):
        t = math.radians(self.tilt)
        self.plane = Datum.frame(normal=(0.0, -math.sin(t), math.cos(t)))
        self.pad = Box(20 * mm, 20 * mm, 5 * mm).on(self.plane)
        self.port("rest", self.pad.top, load="down")


@pytest.mark.parametrize("tilt, fires", [(45.0, True), (5.0, False), (30.0, True), (85.0, False)])
def test_a_sloped_face_fires_between_10_and_80deg(tilt, fires):
    t = math.radians(tilt)
    theta = _theta((0.0, -math.sin(t), math.cos(t)), (0, 0, -1))
    assert theta == pytest.approx(tilt)
    assert (10 < theta < 80) == fires
    found = of(build(type("Slope", (Slope,), {"tilt": tilt})()), "load-on-brace")
    assert bool(found) == fires
    if fires:
        assert f"bears on a face sloped {tilt:.0f}deg to it" in found[0].message


# --- load-across-layers ---------------------------------------------------------------------------


class StandingL(Part):
    """A 10 x 10 x 60mm post (z 0..60) with a 10 x 40 x 10mm arm at its top (y 0..40, z 45..55); the port is
    the arm's top (z = 55), loaded down. Printed standing (+z), only y 0..5 of the arm's 40mm has the post
    under it: 12.5% of the face, short of 90%."""

    process = "fdm"

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 60 * mm)
        self.arm_plane = Datum.frame(at=(0 * mm, 20 * mm, 45 * mm))
        self.arm = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.arm_plane), 10 * mm)
        self.port("lip", self.arm.end, load="down")


class FlatL(Part):
    """The standing L on its side: the post along x (x -30..30, z 0..10), the arm at x 45..55 reaching
    along y; up becomes +x, so the port is the arm's +x face, loaded along -x."""

    process = "fdm"

    def build(self):
        self.post = Box(60 * mm, 10 * mm, 10 * mm)
        self.arm_plane = Datum.frame(at=(20 * mm, 20 * mm, 0 * mm))
        self.arm = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.arm_plane), 10 * mm)
        self.port("lip", self.arm.side["+u"], load="-x")


class Pad(Part):
    """A 20 x 20 x 5mm foot pad, loaded straight down onto the bed: a column everywhere."""

    process = "fdm"

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("top", self.base.top, load="down")


def _angle(a, b) -> float:
    """The angle between the lines of `a` and `b` (0..90deg)."""
    cos = abs(sum(x * y for x, y in zip(a, b))) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return math.degrees(math.acos(min(1.0, cos)))


def test_an_l_printed_standing_fires():
    assert _angle((0, 0, -1), (0, 0, 1)) == 0.0
    assert 5 / 40 < 0.9  # the column under the arm's top
    [d] = of(build(StandingL()), "load-across-layers")
    _level([d], "load-across-layers")
    assert d.path == "standing_l.lip"
    assert d.message.startswith("standing_l.lip's load (-z) runs within 45deg of the print direction (+z): it "
                                "pulls the layers apart; print the part on its side: give class StandingL "
                                "print_direction = (0, 1, 0) (an axis across the load, in its own axes), or [fdm] "
                                "print_direction for every part")


def test_the_same_l_printed_on_its_side_does_not():
    assert _angle((-1, 0, 0), (0, 0, 1)) == 90.0
    assert of(build(FlatL()), "load-across-layers") == []


def test_a_foot_pad_pressing_on_a_column_does_not():
    assert of(build(Pad()), "load-across-layers") == []


def test_an_sls_part_never_gets_it():
    sls = type("StandingL", (StandingL,), {"process": "sls"})()
    assert of(build(sls), "load-across-layers") == []
    assert processes_of(lints()["load-across-layers"]) == ("fdm",)  # the extruded processes


def test_the_print_direction_changes_the_outcome():
    # standing L: -z is 90deg from +y; flat L: -x is 90deg from +y. Both clear under "+y".
    on_y = Profile(sections={"fdm": {"print_direction": (0, 1, 0)}})
    assert _angle((0, 0, -1), (0, 1, 0)) == 90.0
    assert of(build(StandingL(), on_y), "load-across-layers") == []
    # the flat L under "+x": its load -x lies along it and presses toward the bed (x falls), but under its
    # +x face (x 55) only the arm runs down to x 45, not to the part's lowest x (-30): no column.
    on_x = Profile(sections={"fdm": {"print_direction": (1, 0, 0)}})
    assert _angle((-1, 0, 0), (1, 0, 0)) == 0.0
    [d] = of(build(FlatL(), on_x), "load-across-layers")
    assert "print direction (+x)" in d.message


# --- opening-too-small -----------------------------------------------------------------------------


class Board(Part):
    """A 60 x 40 x 1.6mm board (x -30..30); the socket's mouth at its left end, 3mm up, n out (-x)."""

    process = "none"
    thick = 1.6

    def build(self):
        self.board = Box(60 * mm, 40 * mm, self.thick * mm)
        self.mouth = Datum.frame(at=(-30 * mm, 0 * mm, 3 * mm), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)


class Wall(Part):
    """A wall `t` thick along x, 60 x 20mm (local z 0..20), with an optional 10 x 5mm opening centred at
    local z 10."""

    process = "fdm"
    t = 2.0
    opening = True

    def build(self):
        self.body = Box(self.t * mm, 60 * mm, 20 * mm)
        if self.opening:
            self.hole = Extrude(Sketch.rect(10 * mm, 5 * mm).on(self.body.left), None, cut=True)


class Box_(Assembly):
    """The board, a wall whose inner face is `gap` mm out from the mouth (x = -30 - gap), and a USB-C plug
    in the socket. The plug's axis is at z 3; the wall's local z 10 is placed there."""

    t = 2.0
    gap = 7.5
    opening = True
    cut = False
    counterbore = 0.0

    def build(self):
        self.pcb = Board()
        x = -30 - self.gap - self.t / 2
        self.wall = type("Wall", (Wall,), {"t": self.t, "opening": self.opening})().at(x * mm, 0 * mm, -7 * mm)
        self.plug = Plug(counterbore=self.counterbore * mm)
        joint(self.pcb.usb, self.plug.tip)
        if self.cut:
            self.opening_cut = Cut(self.wall, by=self.plug)


def box(**attrs) -> Part:
    return type("Box", (Box_,), attrs)()


def test_a_plug_seated_inside_a_wall_fires_with_the_closed_form_range():
    # the wall spans 7.5 to 9.5mm out from the mouth; the 10 x 5mm opening passes the tip (8.85 x 3mm with
    # its clearance) but not the overmold (12.4 x 6.5mm), which starts 6.65mm out
    assert 8.25 + 0.6 < 10 and 2.4 + 0.6 < 5 and (12.4 > 10 or 6.5 > 5)
    result = build(box())
    [d] = of(result, "opening-too-small")
    _level([d], "opening-too-small")
    assert d.path == "box.plug"
    assert d.message.startswith("box.plug (USB_C plug) cannot reach its seat: moving out along -x it hits box.wall "
                                "from 7.50mm to 9.50mm out")
    assert "Cut(self.wall, by=self.plug)" in d.message
    assert "within 6.65mm of the outer face" in d.message
    assert d.flags == frozenset({result.built.part.plug})


def test_after_cutting_the_wall_with_the_plug_it_does_not_fire():
    assert of(build(box(gap=-1.0, opening=False, cut=True)), "opening-too-small") == []


def test_a_cut_that_did_not_go_through_a_deep_wall_fires():
    # the 30mm wall spans 0 to 30mm out; the plug's envelope ends 6.65 + 20 = 26.65mm out
    [d] = of(build(box(gap=0.0, t=30.0, opening=False, cut=True)), "opening-too-small")
    assert "from 26.65mm to 30.00mm out" in d.message


def test_the_host_board_is_never_counted():
    class Host(Assembly):
        def build(self):
            self.pcb = type("Board", (Board,), {"thick": 10.0})()  # the plug runs through the board itself
            self.plug = Plug()
            joint(self.pcb.usb, self.plug.tip)

    assert of(build(Host()), "opening-too-small") == []


# --- the registry ---------------------------------------------------------------------------------


def test_each_registered_lint_matches_its_implementation():
    from aicad.kernel.lint import body_lints, implemented

    every_kit()  # each kit's lints, not only the loaded ones'
    assert set(lints()) == set(implemented())
    assert {"port-obstructed", "load-on-brace", "load-across-layers", "opening-too-small", "thin-wall",
            "potential-overhang", "exceeds-build-volume", "unused-port", "load-unsupported",
            "load-unstated", "internal-void", "load-path",  # load-path: the mech kit's (D1 Task 7)
            # R2 Task 10: the CNC lints from features
            "cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry",
            # R2 Task 11: from the B-rep, and the rail datum
            "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-size", "cnc-stock",
            "cnc-acute-edge", "cnc-tall-wall", "turn-slender", "rail-datum",
            # a hole's wall to its body's edge, on every process
            "hole-edge", "parts-overlap", "thread-engagement", "rests-on-edge",
            # the vise example: the casting lints
            "cast-draft", "cast-undercut", "cast-thin-wall", "cast-inside-corner",
            # the forging lints
            "wire-path", "wire-corner", "wire-narrow", "wire-stock", "forge-draft", "forge-undercut", "forge-thin-wall", "forge-rib", "forge-inside-corner", "forge-outside-corner",
            # the tire example: the moulding lints
            "mould-draft", "mould-undercut", "mould-thin-wall", "mould-inside-corner", "cast-hole-tilt", "cast-look",
            # mould tooling: core pins, sink, ribs
            "mould-core-pin", "mould-sink", "mould-rib",
            # the vise's gaps: the turning lints
            "turn-stock", "turn-size", "turn-off-axis", "wound-cut",
            # plan rev 2 item 10: the gear-cutting lints
            "gear-runout", "gear-keyway", "gear-teeth",
            # the bicycle example: the welded tubes' stock
            "tube-stock", "tube-bend",

            # the PC case: the sheet lints, read off the flat pattern
            "sheet-unfold", "sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
            "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-blank",
            # sheet metal round two: corners, hems, forms, the bend order and the brake's force
            "sheet-corner", "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force",
            # the garden shed: the framing members' stock
            "timber-stock", "timber-length",
            # the table: the wood lints
            "wood-stock", "wood-blank", "wood-mixed", "wood-grain", "wood-cup",
            # the shed's sheet goods: the boards' stock and size
            "board-stock", "board-size",
            # plan rev 2 item 10: the profile-cutting lints
            "cut-profile", "cut-small-hole", "cut-thickness", "cut-stock",
            # plan rev 2 item 10: the sewn lints
            "sewn-stock", "sewn-width",
            # the resin kit's, over the body read layer by layer
            "sla-supports-inside", "sla-suction-cup", "sla-large-layer", "sla-first-layers", "sla-orientation",
            "sla-build-volume",
            # hardware spec §5: PEM clinch hardware in a sheet, a thread-forming screw's boss in a moulding
            "sheet-clinch", "mould-boss-sink"} == set(lints())
    for code, info in lints().items():
        assert info.code == code
        body = tuple(kind for kind, process in processes().items() if code in process.lints)
        if code in body_lints():
            assert processes_of(info) == body
        else:
            assert not body
        assert processes_of(info) == implemented()[code]
        # the core's own lints are "core" (load-path, the mech kit's, declared by the core); a process's are its kit's
        kit = next((k for k in every_kit() for p in k.processes if any(i.code == code for i in p.lint_infos)), None)
        assert info.origin == ("kits.mech" if code == "load-path" else "core" if kit is None
                               else kit.module.removeprefix("aicad."))
        assert info.measures and info.fix
    # every lint can be allowed; the other allowable codes are not lints
    assert set(lints()) <= set(allowable())
    from aicad.analysis.kits import analysis_codes, codes as kit_codes

    # a kit's codes are its own, an analysis kit's or a domain kit's (each kit registers them: no list here to edit
    # per kit)
    warned = {c for k in every_kit() for c in k.warnings}  # a kit's checks' warnings (`Kit.warnings`)
    assert set(allowable()) - set(lints()) - {c.code for c in kit_codes()} - warned == {"fragile-reference", "uncacheable-part", "draft-reduces",
                                           "cut-second-wall",  # through cuts: a cut's note, not a lint
                                           "blend-corner",  # freeform round two: a G2 fillet's corner note
                                           "fillet-sharp",  # W4: a healed fillet's edges left sharp, a note
                                           "printed-thread-small",  # G2a Task 4: an M5 thread's warning
                                           # the mech kit's belt, drive, lift and sag warnings (G2b, R1) are
                                           # its Kit(warnings=) since open core O6: in `warned`
                                           # E1: warnings from screw_fits(load=), holds and belt_ok's frame rule,
                                           # not lints (Tasks 6, 7, 8; Fix C1's screw-protrudes)
                                           "capacity-unknown", "fixity-decides", "needs-fea", "printed-near-heat",
                                           "screw-protrudes",
                                           # R1: feet_ok's warning (Task 10), not a lint
                                           "foot-load",
                                           # W1: cables_ok's warnings, not lints (spec §6; fix batch 2: unpinned)
                                           "cable-turn", "cable-unrated", "cable-clamp", "cable-current",
                                           "chain-separator", "chain-fill", "chain-narrow",
                                           # W3: electrics_ok's warnings, not lints (Task 7)
                                           "limit-no", "driver-current",
                                           # W5: wiring_ok's warning, not a lint (Task 3)
                                           "winding-reversed",
                                           # W2: cables_ok's clip and span warnings, not lints (spec §7)
                                           "clip-fit", "clip-face", "clip-adhesive", "clip-printed",
                                           "short-engagement", "cable-moving-span", "cable-unfixed", "cable-lead-in",
                                           "cable-bundle-ties",
                                           # sheaths: apart's warning for bundle mates drawn through each other
                                           "cable-apart",
                                           # crossings: a cable in over= never crossed
                                           "cable-over-unused",
                                           # a passing holds that carries nothing (probe FINDINGS quick fix 11)
                                           "holds-vacuous", "load-not-carried", "preload-exceeded",
                                           "stiffness-straddles", "limit-band", "play-exceeds", "low-first-mode", "decompresses",
                                           "slips",
                                           # F1: the fab pack's screw lengths, not a lint (Task 2)
                                           "fab-screw-length",
                                           # F1: a B-rep hole no feature lists, raised by the pack (Task 6)
                                           "unlisted-hole",
                                           # F1: a rail's end distance outside its maker's, raised by the pack (Task 7)
                                           "fab-rail-end",
                                           # hardware spec §6: a cut over its maker's longest piece, a cable core no
                                           # crimp contact takes, raised by the pack
                                           "fab-stock-length", "fab-contact-wire"}
    # analysis layer P3: thermal.temps_ok's verdicts on a solved band, thermal.network's heat stated twice
    assert {"too-hot", "temperature-band", "heat-stated-twice"} <= analysis_codes() <= set(allowable())


# --- fix round 1 (M2d Task 3 review) ---------------------------------------------------------------


class Housed(Part):
    """An 18 x 200 x 400mm side (x -9..9) with `count` dados 6mm into its inner face (+x), each 18mm wide and
    overshooting the side's front and back by 2mm; the port is on the dado floors. Each floor is a whole
    face with nothing standing on it, so nothing is covered whatever the floors' spread."""

    count = 1

    def build(self):
        self.panel = Extrude(Sketch.rect(18 * mm, 200 * mm), 400 * mm)
        inner = self.panel.side["+u"]  # n +x, u +y, v +z
        at = [(0 * mm, (i - (self.count - 1) / 2) * 120 * mm) for i in range(self.count)]
        self.dados = Extrude(Sketch.rect(204 * mm, 18 * mm).on(inner).at_each(at), 6 * mm, cut=True)
        self.port("housings", self.dados.end)


@pytest.mark.parametrize("count", [1, 2, 3])
def test_a_port_on_several_dado_floors_does_not_fire(count):
    # each dado floor is gridded on its own outline: the panel between two floors is not standing on either
    assert of(build(type("Housed", (Housed,), {"count": count})()), "port-obstructed") == []


def test_the_woodwork_guides_bookcase_does_not_fire(tmp_path):
    from aicad import build_file
    from tests.code_blocks import project_blocks

    path = Path(__file__).resolve().parents[2] / "docs" / "sources" / "design-guides" / "woodwork-casework.md"
    [(block, project)] = [(b, p) for b, p in project_blocks(path.read_text(), path=path) if "class Bookcase" in b.code]
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text(project)
    (tmp_path / "parts" / "bookcase.py").write_text(block.code)
    result = build_file("parts/bookcase.py", root=tmp_path)
    assert result.built is not None
    assert of(result, "port-obstructed") == []


class Seat(Part):
    """The 40 x 100 x 5mm arm (x -20..20, y -50..50, z 0..5) of the bracket, port on its top, with what
    `stands` lists on it: an upright along the back edge (y 45..50), an edge gusset whose foot runs the
    arm's full length (x 15..20), one on the other edge (x -20..-15), a block over the whole top, or a block
    over a little over half of it (y -2..50). The grid's cells are 1.6 x 4mm."""

    process = "sls"
    stands: tuple = ()

    def build(self):
        self.shelf = Extrude(Sketch.rect(40 * mm, 100 * mm), 5 * mm)
        if "upright" in self.stands:
            self.upright = Extrude(Sketch.rect(40 * mm, 5 * mm).on(self.shelf.end, offset=(0 * mm, 47.5 * mm)),
                                   75 * mm)
        if "edge" in self.stands:
            self.right_plane = Datum.frame(at=(15 * mm, 0 * mm, 0 * mm), normal="+x")
            self.right_rib = Extrude(Sketch.polygon(points=[
                (45 * mm, 5 * mm), (45 * mm, 65 * mm), (-50 * mm, 5 * mm)]).on(self.right_plane), 5 * mm)
        if "channel" in self.stands:
            for name, x in (("left", -20), ("right", 15)):
                setattr(self, f"{name}_wall", Extrude(Sketch.rect(5 * mm, 100 * mm).on(
                    self.shelf.end, offset=((x + 2.5) * mm, 0 * mm)), 20 * mm))
        if "block" in self.stands:
            self.block = Extrude(Sketch.rect(40 * mm, 100 * mm).on(self.shelf.end), 10 * mm)
        if "half" in self.stands:
            self.block = Extrude(Sketch.rect(40 * mm, 52 * mm).on(self.shelf.end, offset=(0 * mm, 24 * mm)), 10 * mm)
        self._seat = self.port("seat", self.shelf.end)


def seat(*stands) -> Part:
    return type("Seat", (Seat,), {"stands": stands})()


@pytest.mark.parametrize("stands", [("upright", "edge"), ("channel",), ("block",), ("half",)])
def test_one_edge_band_at_most_a_third_deep_is_exempt(stands):
    # at most one band, from one edge, at most 25 // 3 = 8 grid lines deep, is peeled: a second edge wall, or
    # what covers more than a third of the face, still obstructs it
    [d] = of(build(seat(*stands)), "port-obstructed")
    assert d.path == "seat.seat"


def test_an_upright_alone_along_the_edge_is_the_band():
    assert of(build(seat("upright")), "port-obstructed") == []


class ShelfBoard(Part):
    process = "sls"

    def build(self):
        self.board = Box(40 * mm, 100 * mm, 18 * mm)
        self.port("under", self.board.bottom)


class ShelfUnit(Assembly):
    """A shelf assembly: its board's underside forwarded as its own port."""

    def build(self):
        self.board = ShelfBoard()
        self.port("under", self.board.under)


class Washer(Part):
    process = "sls"

    def build(self):
        self.disc = Box(6 * mm, 6 * mm, 2 * mm)
        self.port("bottom", self.disc.bottom)


def mounted(what: str) -> Part:
    class Mounted(Assembly):
        def build(self):
            self.bracket = bracket()
            if what == "shelf":
                self.shelf = ShelfUnit()
                joint(self.bracket.seat, self.shelf.under)
            else:  # a washer off-centre, clear of the upright and the gusset (x 9..15, y -33..-27)
                self.washer = Washer()
                joint(self.bracket.seat, self.washer.bottom, offset=(12 * mm, -30 * mm, 0 * mm))

    return Mounted()


def test_a_shelf_assembly_jointed_on_the_seat_still_fires():
    [d] = of(build(mounted("shelf")), "port-obstructed")
    assert d.path == "mounted.bracket.seat"
    assert "mounted.shelf, joined here, cuts through them" in d.message


def test_a_small_washer_jointed_off_centre_does_not_silence_the_gusset():
    [d] = of(build(mounted("washer")), "port-obstructed")
    assert d.path == "mounted.bracket.seat"


def test_the_examples_lid_standalone_does_not_fire():
    # its lip stands inside the plate's outline, surrounded by bare face: an interior island
    from aicad import build_file

    root = Path(__file__).resolve().parents[2] / "examples" / "enclosure"
    result = build_file("parts/enclosure.py:Lid", root=root)
    assert result.built is not None
    assert of(result, "port-obstructed") == []


def test_the_bracket_standalone_still_fires_with_its_gusset_inside():
    # the gusset runs from the upright, so what stands there touches the face's edge: not an island
    assert len(of(build(bracket()), "port-obstructed")) == 1


def test_measured_is_the_area_the_decision_counted():
    # the large boss of the plate: 3 x 3 cells of 4 x 4mm, none exempt
    [d] = of(build(type("Plate", (Plate,), {"boss": (12, 12, 44)})()), "port-obstructed")
    assert d.measured.value == pytest.approx(9 * 16)
    assert d.expected.value.value == pytest.approx(0.01 * 100 * 100)


class Flipped(Assembly):
    """The arm placed upside down (its +z along the world's -z): its top's port forwarded with a load
    "down" given in the assembly's axes, which pulls the shelf off the arm's top."""

    def build(self):
        self.under = Datum.frame(normal="-z")
        self.arm = arm(load=None).on(self.under)
        self.port("shelf", self.arm.shelf, load="down")


def test_a_forwarded_ports_load_is_turned_into_the_childs_axes():
    # world -z is the child's +z: theta from its top's inward normal (-z in its axes) is 180deg
    assert _theta((0, 0, 1), (0, 0, 1)) == 180.0
    [d] = of(build(Flipped()), "load-on-brace")
    assert d.path == "flipped.shelf"
    assert "pulls the mating part off its face" in d.message


def test_a_tuple_load_reads_as_rounded_components():
    [d] = of(build(arm(face="bottom", load=(0, 0.2, -1))), "load-on-brace")
    assert d.message.startswith("arm.shelf's load (0, 0.2, -0.98) pulls")


class Stepped(Part):
    """A port on four faces facing four ways: an extrusion's sides."""

    process = "sls"

    def build(self):
        self.base = Extrude(Sketch.rect(40 * mm, 40 * mm), 5 * mm)
        self.port("rest", self.base.side, load="down")


def test_a_loaded_port_whose_faces_disagree_warns():
    [d] = of(build(Stepped()), "load-on-brace")
    assert "faces face different ways" in d.message


def test_a_socket_too_deep_in_a_wall_cut_by_the_plug_warns():
    # the reviewer's case: the socket 9.5mm inside the outer face of a 2mm wall cut by the plug; the tip is
    # 6.65mm long, so 2.85mm of the overmold must enter the wall, whose opening is cut for this plug's
    # overmold (12.4 x 6.5mm plus 0.3mm each side) while overmolds run about 11 to 13 x 6 to 8mm (typical)
    assert 9.5 - 6.65 == pytest.approx(2.85)
    [d] = of(build(box(gap=7.5, opening=False, cut=True)), "opening-too-small")
    assert d.path == "box.plug"
    assert "9.50mm inside box.wall's outer face" in d.message
    assert "the overmold must enter the wall 2.85mm" in d.message
    assert "13.00 x 7.10mm" in d.message
    assert "11 to 13 x 6 to 8mm" in d.message
    assert d.measured.value == pytest.approx(2.85)


def test_the_plugs_overmold_grows_by_its_clearance():
    # cut by the plug, the opening clears the overmold by the clearance too: nothing hits when the socket is
    # within the tip's length of the outer face (1mm inside)
    assert of(build(box(gap=-1.0, opening=False, cut=True)), "opening-too-small") == []


class Mounted(Assembly):
    """The arm (load "down" declared in its own axes, on its top) placed turned about x by `angle`, its
    shelf forwarded with the same load "down" given in the assembly's axes."""

    angle = 0

    def build(self):
        self.under = Datum.frame(normal={0: "+z", 180: "-z", 90: "+y"}[self.angle])
        self.arm = arm().on(self.under)
        self.port("shelf", self.arm.shelf, load="down")


def _mounted(angle):
    return of(build(type("Mounted", (Mounted,), {"angle": angle})()), "load-on-brace")


def test_a_forwarded_load_equal_to_the_childs_is_still_checked_when_the_child_is_flipped():
    [d] = _mounted(180)
    assert d.path == "mounted.shelf"
    assert "pulls the mating part off its face" in d.message
    assert "mounted.arm is mounted so its declared load (-z) is not mounted's" in d.message
    assert "(+z) in mounted.arm's axes, 180deg from it" in d.message


def test_the_same_forward_with_the_child_upright_stays_silent():
    assert _mounted(0) == []


def test_a_forward_with_the_child_turned_90deg_is_square_to_neither_threshold():
    # world down lies along the child's top face (theta 90deg: not in 10..80 or over 100), so the
    # spec's thresholds leave it silent; it is not the pull-off the flipped case is
    assert _mounted(90) == []


# --- port-obstructed on a pocket's floor (M2d Task 5 fix round 1) ------------------------------------
# A pocket's floor is gridded on its own outline (the circle, the hexagon, the slot), never on its tool's
# square box: the base round the pocket stands on the box's corners, not on the floor.


class PocketBlock(Part):
    """A 40 x 40 x 12mm block with a 7mm deep pocket cut in its top, the port on the pocket's floor; `pin`
    stands a 5mm tall pin of radius `pin[1]` at `pin[0]` along u on the floor."""

    process = "fdm"
    shape = "round"
    pin = None

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 12 * mm)
        profile = {"round": Sketch.circle(10.95 * mm),  # a 608's 22mm less a 0.1mm press
                   "hex": Sketch.polygon(6, across_flats=20 * mm),
                   "slot": Sketch.slot(24 * mm, 10 * mm)}[self.shape]
        self.pocket = Extrude(profile.on(self.base.top), 7 * mm, cut=True)
        if self.pin is not None:
            at, r = self.pin
            self.peg = Extrude(Sketch.circle(r * mm).on(self.pocket.end, offset=(at * mm, 0 * mm)), 5 * mm)
        self.port("seat", self.pocket.end, load="down")


class Ring(Part):
    """A 608 as a 22mm ring, 7mm wide, with its 8mm bore."""

    process = "none"
    material = "steel"

    def build(self):
        self.ring = Extrude(Sketch.circle(11 * mm), 7 * mm)
        self.bore = Holes(8 * mm).through(self.ring.end)
        self.port("face", self.ring.start)


def pocket_block(**attrs) -> Part:
    return type("PocketBlock", (PocketBlock,), attrs)()


class Seated(Assembly):
    block_attrs: dict = {}

    def build(self):
        self.block = pocket_block(**self.block_attrs)
        self.bearing = Ring()
        joint(self.block.seat, self.bearing.face)


@pytest.mark.parametrize("shape", ["round", "hex", "slot"])
def test_a_pockets_floor_is_its_own_outline_not_its_tools_box(shape):
    assert of(build(pocket_block(shape=shape)), "port-obstructed") == []


@pytest.mark.parametrize("shape", ["round", "hex", "slot"])
def test_a_pockets_floor_with_its_mate_jointed_is_silent(shape):
    seated = type("Seated", (Seated,), {"block_attrs": {"shape": shape}})()
    assert of(build(seated), "port-obstructed") == []


def test_a_pin_inside_a_round_pocket_under_the_bearing_fires():
    # a 2mm pin 6mm off centre stands under the ring (4..11mm from the axis): the bearing would cut it. Its
    # share is measured on the circle: pi·2² / (pi·10.95²) = 3.3%, not on the box round it (2.6%).
    seated = type("Seated", (Seated,), {"block_attrs": {"pin": (6, 2)}})()
    [d] = of(build(seated), "port-obstructed")
    assert d.message.startswith("seated.block.seat is on pocket.end, but peg stands on ")
    pct = float(re.search(r"stands on (\d+(?:\.\d+)?)% of it", d.message).group(1))
    assert pct == pytest.approx(100 * 2 ** 2 / 10.95 ** 2, abs=0.1)


def test_a_pin_merged_with_the_pockets_wall_fires_with_nothing_jointed():
    # a 3mm pin 9mm off centre runs into the wall (9 + 3 > 10.95): not an island, not an edge band
    [d] = of(build(pocket_block(pin=(9, 3))), "port-obstructed")
    assert d.message.startswith("pocket_block.seat is on pocket.end, but peg stands on ")


# --- opening-too-small: the socket's mouth within about 1mm of the outside (M2d Task 5 fix round 1) -------------
# The wall's inner face is `gap` mm out from the mouth (negative: behind it), so the mouth sits gap + t inside
# the outer face. The limit is the connector's max_recess (USB_C: 1mm, typical), or the printer's min_wall where
# that is larger: a web thinned in front of the socket is as close as a printed wall comes.


def test_a_mouth_deeper_than_its_connectors_max_recess_fires():
    # 0.5mm out, a 2mm wall: the mouth 2.5mm inside; the tip (6.65mm) enters only 6.65 - 2.5 = 4.15mm when a
    # cable's overmold stops on the wall
    [d] = of(build(box(gap=0.5, opening=False, cut=True)), "opening-too-small")
    _level([d], "opening-too-small")
    assert d.path == "box.plug"
    assert d.message.startswith("box.plug (USB_C plug) seats 2.50mm inside box.wall's outer face: the plug's tip "
                                "enters only 4.15mm of its 6.65mm")
    assert "the mouth must be within about 1.00mm of the outside (USB_C's max_recess, typical)" in d.message
    assert "counterbore=USB_C.tip_length" in d.message
    assert d.measured.value == pytest.approx(2.5)
    assert d.expected.value.value == pytest.approx(1.0)


def test_a_mouth_within_its_max_recess_does_not_fire():
    assert of(build(box(gap=-1.0, opening=False, cut=True)), "opening-too-small") == []  # 1mm inside


@pytest.mark.parametrize(("gap", "fires"), [(-0.8, False), (-0.7, True)])
def test_a_web_at_the_printers_min_wall_is_close_enough(gap, fires):
    # min_wall 1.2mm: a mouth 1.2mm inside passes (the web left in front of it prints), 1.3mm does not
    profile = Profile(sections={"fdm": {"min_wall": 1.2 * mm}})
    diags = of(build(box(gap=gap, opening=False, cut=True), profile), "opening-too-small")
    if not fires:
        assert diags == []
        return
    [d] = diags
    assert d.message.startswith("box.plug (USB_C plug) seats 1.30mm inside box.wall's outer face")
    assert "within about 1.20mm of the outside (box.wall's min_wall, the thinnest wall it prints)" in d.message


@pytest.mark.parametrize(("gap", "fires"), [(-0.8, False), (-0.7, True)])
def test_a_resin_walls_recess_reads_its_own_printers_min_wall(gap, fires, monkeypatch):
    monkeypatch.setattr(Wall, "process", "sla")
    profile = Profile(process="sla", sections={"sla": {"min_wall": 1.2 * mm}, "fdm": {"min_wall": 3 * mm}})
    diags = of(build(box(gap=gap, opening=False, cut=True), profile), "opening-too-small")
    assert [("within about 1.20mm" in d.message) for d in diags] == ([True] if fires else [])


def test_a_counterbored_plug_seats_a_mouth_deep_in_the_wall():
    # the mouth 2.5mm inside a 2mm wall, as a board flush with its edge sits 0.5mm from the inner wall: the
    # counterbore cuts the overmold's outline in to the mouth, so nothing is left in front of the socket
    result = build(box(gap=0.5, opening=False, cut=True, counterbore=6.65))
    assert result.ok, str(result)
    assert of(result, "opening-too-small") == []
    assert of(result, "thin-wall") == []


# --- a French cleat, ported as mounting-and-bracing says (M2d Task 6, round 1 revisions) ---------------------
# Drawn on a plane square to y (u +x out of the wall, v +z up). The wall strip is low at the wall and high at
# the front: its top a 45deg bevel rising its thickness, facing up and toward the wall. The cabinet strip
# hooks over it, its bevel facing down and away from the wall; its front face is glued to the cabinet's back.

T, H, W = 18.0, 80.0, 300.0  # mm: thickness, the wall strip's front height, length


class WallStrip(Part):
    process = "none"
    material = "pine"
    bevel_load = None  # a load on the bevel: the mistake the skill warns against
    allowed = False

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, W / 2 * mm, 0 * mm), normal="-y")
        self.strip = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((T * mm, 0 * mm), key="foot")
            .line_to((T * mm, H * mm), key="front")
            .line_to((0 * mm, (H - T) * mm), key="bevel")
            .close(key="wall")
            .on(self.plane), W * mm)
        self.port("wall", self.strip.side["wall"], load="up")  # the wall holds it up, through the screws
        if self.bevel_load is not None:
            bevel = self.port("bevel", self.strip.side["bevel"], load=self.bevel_load)
            if self.allowed:
                self.allow("load-on-brace", on=bevel, reason="the cleat's bevel bears the cabinet by design")


class CabinetStrip(Part):
    process = "none"
    material = "pine"

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, W / 2 * mm, 0 * mm), normal="-y")
        self.strip = Extrude(
            Sketch.path(start=(0 * mm, (H - T) * mm))
            .line_to((T * mm, H * mm), key="bevel")
            .line_to((T * mm, (H + 40) * mm), key="cabinet")
            .line_to((0 * mm, (H + 40) * mm), key="top")
            .close(key="back")
            .on(self.plane), W * mm)
        self.port("cabinet", self.strip.side["cabinet"], load="down")  # the cabinet hangs from it


class Cleat(Assembly):
    wall = WallStrip

    def build(self):
        self.wall_strip = self.wall()
        self.cabinet_strip = CabinetStrip()


def cleat(**attrs) -> Part:
    return type("Cleat", (Cleat,), {"wall": type("WallStrip", (WallStrip,), attrs)})()


def test_a_cleat_ported_on_its_wall_and_cabinet_faces_is_clean():
    result = build(cleat())
    assert result.ok, str(result)
    assert of(result, "load-on-brace") == []
    assert of(result, "unused-port") == []  # both ports carry a load: interfaces to the world by intent


def test_a_cleats_bevel_ported_with_a_load_fires_and_can_be_allowed():
    [d] = of(build(cleat(bevel_load="down")), "load-on-brace")
    assert d.path == "cleat.wall_strip.bevel"
    assert "sloped 45deg" in d.message
    [d] = of(build(cleat(bevel_load="down", allowed=True)), "load-on-brace")
    assert d.suppressed_reason == "the cleat's bevel bears the cabinet by design"

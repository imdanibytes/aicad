"""Nut traps (D1 Task 4, spec §2, §9 criteria 1 and 2): the pocket is ISO 4032's across-flats + [fits] nut (M3:
5.5 + 0.3), the nut's thickness + 0.5mm deep, the screw's clearance bore through; a drop-in slot; the one-layer
bridge where the pocket's floor is a ceiling in the print; flats-up across a horizontal FDM axis; screw_fits
through the nut, either way round."""
import math

import pytest

from aicad import (M3, M3_HEATSET, M4, Assembly, Box, Cylinder, Datum, Holes, Part, Shell, build, hole, mm, screw_fits, xyz)
from aicad.hole import HoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, volume
from aicad.profile import Profile, load_profile

FDM, NONE = Profile(process="fdm"), Profile()


def _extent(faces) -> tuple:
    """The box round a face set's faces (x0, y0, z0, x1, y1, z1), to 1e-3mm."""
    boxes = [bounds(key.face) for key in faces.keys]
    return tuple(round(min(b[i] for b in boxes) if i < 3 else max(b[i] for b in boxes), 3)
                 for i in range(6))


def sizes(spec, profile):
    return [(s.shape, round(s.d, 6), None if s.length is None else round(s.length, 6), s.role)
            for s in spec.resolve(profile.process, profile).segments]


def test_the_m3_pocket_is_5_5_plus_0_3():
    """Spec §9.1: the M3 nut trap pocket: 5.5 + 0.3; 2.4 + 0.5 deep; the clearance bore through."""
    spec = hole.nut_trap(M3)
    assert spec.purpose == "nut_trap" and spec.item is M3 and spec.roof == "bridge" and spec.slot is None
    assert sizes(spec, FDM) == [("hex", 5.8, 2.9, "pocket"), ("circle", 3.6, None, "wall")]
    assert sizes(spec, NONE) == [("hex", 5.8, 2.9, "pocket"), ("circle", 3.4, None, "wall")]  # [fits] nut: any process
    assert str(spec) == "hole.nut_trap(M3)" and spec.depth is None


def test_depth_slot_inset_and_the_profiles_allowance():
    spec = hole.nut_trap(M4, depth=4 * mm, slot="+v", inset=6 * mm)
    assert sizes(spec, FDM) == [("circle", 4.7, 6.0, "wall"), ("hex", 7.3, 4.0, "pocket"),
                                ("circle", 4.7, None, "wall")]
    assert spec.slot == "+v" and spec.inset == 6 * mm
    loose = Profile(process="fdm", nut_allowance=0.4 * mm)
    assert sizes(hole.nut_trap(M3), loose)[0] == ("hex", 5.9, 2.9, "pocket")
    text = hole.nut_trap(M3).explain(process="fdm", profile=FDM)
    assert "[fits] nut" in text and "= 5.8mm" in text and "ISO 4032" in text and "bridge" in text


def test_fits_nut_reads_from_project_toml(tmp_path):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n[fits]\nnut = "0.4mm"\n')
    assert load_profile(tmp_path / "project.toml").nut_allowance == 0.4 * mm
    (tmp_path / "project.toml").write_text('[fits]\nnut = "-0.1mm"\n')
    from aicad.settings import ProfileError

    with pytest.raises(ProfileError) as exc:
        load_profile(tmp_path / "project.toml")
    assert "fits.nut" in str(exc.value)


@pytest.mark.parametrize("call, words", [
    (lambda: hole.nut_trap(M3, depth=2 * mm), "shallower than the nut"),
    (lambda: hole.nut_trap(M3, slot="up"), "slot is '+u', '-u', '+v' or '-v'"),
    (lambda: hole.nut_trap(M3, slot="+v"), "give inset="),
    (lambda: hole.nut_trap(M3, inset=3 * mm), "inset= is for a slotted trap"),
    (lambda: hole.nut_trap(M3, roof="sacrificial"), "roof is 'bridge' or None"),
])
def test_the_refusals_are_bad_hole(call, words):
    with pytest.raises(HoleError) as exc:
        call()
    assert exc.value.code == "bad-hole" and words in exc.value.message, exc.value.message


class Plate(Part):
    """A 40 x 40 x 6mm plate, z -6..0, an M3 nut trap at its centre drilled from `face` ("top" or "bottom")."""

    process = "fdm"
    face = "top"
    roof = "bridge"

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
        self.trap = Holes(hole.nut_trap(M3, roof=self.roof)).through(getattr(self.slab, self.face))


def test_the_pocket_is_a_hex_flats_on_v_from_the_top():
    p = Plate()
    built = evaluate(p)
    x0, y0, z0, x1, y1, z1 = _extent(built.faces(p.trap.pocket))
    assert (y0, y1) == (-2.9, 2.9)  # across flats 5.8, a flat facing +v
    assert (x0, x1) == (-3.349, 3.349)  # across corners 5.8 / cos 30deg
    assert (z0, z1) == (-2.9, 0.0)


def test_the_bridge_where_the_floor_is_a_ceiling():
    """Spec §2: roof="bridge" leaves a one-layer bridge over the screw hole when the pocket's floor prints as a
    ceiling (drilled up from the bed face); from the top it adds nothing; roof=None never."""
    up = {roof: volume(evaluate(type("P", (Plate,), {"face": "bottom", "roof": roof})()).body.shape)
          for roof in ("bridge", None)}
    assert up["bridge"] - up[None] == pytest.approx(math.pi * 1.8 ** 2 * 0.2, rel=1e-6)  # Ø3.6, one 0.2mm layer
    down = {roof: volume(evaluate(type("P", (Plate,), {"roof": roof})()).body.shape) for roof in ("bridge", None)}
    assert down["bridge"] == pytest.approx(down[None], rel=1e-9)


class Wall(Part):
    """A 30mm-tall upright wall (its face square to y) with an M3 nut trap through it, axis horizontal on FDM."""

    process = "fdm"

    def build(self):
        self.wall = Box(30 * mm, 8 * mm, 30 * mm)
        self.trap = Holes(hole.nut_trap(M3), at=[xyz(x=0 * mm, z=15 * mm)]).through(self.wall.front)


def test_flats_up_across_a_horizontal_axis_prints_with_no_overhang_warning():
    result = build(Wall(), FDM)
    assert result.ok and not [d for d in result.diagnostics if d.code == "potential-overhang"], \
        [(d.code, d.message) for d in result.diagnostics]
    p = Wall()
    built = evaluate(p)
    x0, _, z0, x1, _, z1 = _extent(built.faces(p.trap.pocket))
    assert (z0, z1) == (12.1, 17.9)  # a flat on top: 5.8 across, centred on z = 15
    assert (x0, x1) == (-3.349, 3.349)


class Captive(Part):
    """A 20mm block, an M3 trap from its left face, the pocket inset 6mm, its slot dropping in from +v."""

    process = "fdm"

    def build(self):
        self.block = Box(20 * mm, 20 * mm, 20 * mm)
        self.trap = Holes(hole.nut_trap(M3, slot="+v", inset=6 * mm), at=[xyz(y=0 * mm, z=10 * mm)]).through(
            self.block.left)


def test_a_slotted_trap_is_buried_and_opens_to_the_side():
    p = Captive()
    built = evaluate(p)
    assert built.faces(p.trap.slot).keys and built.faces(p.trap.pocket).keys
    x0, *_ = _extent(built.faces(p.trap.pocket))
    assert x0 == -4.0  # the pocket starts 6mm in from the left face (x = -10)
    # +v of the left face is +z: the slot runs from the pocket's centre (z = 10) out through the block's top
    assert _extent(built.faces(p.trap.slot)) == (-4.0, -2.9, 10.0, -1.1, 2.9, 20.0)


class Cover(Part):
    """An open box, 60mm square, a screw column in one corner; its nut slides in from inside the box (#282)."""

    process, until = "sla", None

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 40 * mm)
        self.cavity = Shell(self.body.bottom, 3 * mm)
        self.foot = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.up = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.column = Cylinder(6 * mm, 16 * mm).on(self.up, offset=xyz(x=-22 * mm, y=-22 * mm))
        self.nut = Holes(hole.nut_trap(M3, slot="-u", inset=5 * mm), at=[xyz(x=-22 * mm, y=-22 * mm)],
                         until=self.until).through(self.foot)


def test_a_slot_stops_where_it_first_comes_out():
    p = Cover()
    result = build(p)
    x0, _, _, x1, _, _ = _extent(result.built.faces(p.nut.slot))
    assert x1 == pytest.approx(-16.0, abs=0.01) and x0 == -22.0  # the column's side: the far wall, at x 27 to 30, is whole
    [note] = [d for d in result.diagnostics if d.code == "hole-stops-at-wall" and "'s slot stops" in d.message]
    assert note.level == "info" and "6mm from the screw's axis" in note.message and "43mm further" in note.message, note.message
    through = type("Through", (Cover,), {"until": "all"})()
    result = build(through)
    assert _extent(result.built.faces(through.nut.slot))[3] == 30.0
    assert not [d for d in result.diagnostics if "'s slot stops" in d.message]


# --- screw_fits into a nut (spec §2, §9.2) --------------------------------------------------------------------------


def stack(length, face="top", through=None, screw=M3, base=None):
    """A 6mm wing over the 6mm plate (or `base`), its hole `through` (default M3's clearance) over the trap."""

    class Wing(Part):
        process = "fdm"

        def build(self):
            self.slab = Box(40 * mm, 40 * mm, 6 * mm)
            self.screw = Holes(through if through is not None else hole.clearance(M3)).through(self.slab.top)

    class Joint(Assembly):
        def build(self):
            self.base = base() if base is not None else type("B", (Plate,), {"face": face})()
            self.wing = Wing()

        def checks(self):
            yield screw_fits(screw, length * mm, through=self.wing.screw, into=self.base.trap)

    [check] = [c for c in build(Joint()).checks if c.name.startswith("screw_fits")]
    return check


def test_a_screw_through_the_nut_passes_and_one_short_fails():
    """Spec §9.2: a nut-trap screw passes and fails screw_fits. The wing is 6mm, the nut 2.4mm under it: an
    M3x10 reaches 1.6mm past the nut, an M3x8 does not reach past it."""
    ok = stack(10)
    assert ok.status == "pass" and "M3x10 reaches 1.6mm past the nut" in ok.message, ok.message
    short = stack(8)
    assert short.status == "fail" and "M3x8 reaches only -0.4mm past the nut" in short.message
    assert "M3x10" in short.message


def test_a_trap_drilled_from_the_far_side_holds_the_nut_at_its_floor():
    """The trap opens on the plate's underside: the nut bears on the pocket's floor, 3.1mm into the plate."""
    ok = stack(12, face="bottom")
    assert ok.status == "pass" and "M3x12 reaches 0.5mm past the nut" in ok.message, ok.message
    assert ok.measured == 0.5 * mm
    far = stack(10, face="bottom")
    assert far.status == "fail" and "M3x12" in far.message, far.message
    # the nut's far face: 6mm of wing + 3.1mm to the pocket's floor + the 2.4mm nut
    assert "reaches only -1.5mm past the nut" in far.message and "11.5mm from the head" in far.message, far.message


def test_the_heads_seat_counts_as_on_every_screw_fits():
    """A counterbored head bears 3.2mm down the wing: an M3x6 reaches 6 - (6 - 3.2 + 2.4) = 0.8mm past the nut. A
    flat head on a plain clearance hole sits a head (1.86mm) above it: an M3_FLAT x8 ends 2.3mm short of the nut's
    far face, an x12 reaches 1.7mm past it."""
    from aicad import M3_FLAT

    bored = stack(6, through=hole.clearance(M3, seat="counterbore"))
    assert bored.status == "pass" and "M3x6 reaches 0.8mm past the nut" in bored.message, bored.message
    flat = stack(8, through=hole.clearance(M3_FLAT), screw=M3_FLAT)
    assert flat.status == "fail" and "M3x8 reaches only -2.3mm past the nut" in flat.message, flat.message
    assert "M3x12 reaches 1.7mm past it" in flat.message


class Blind(Part):
    """A 20mm block, a blind M3 trap 8mm deep from `face`."""

    process = "fdm"
    face = "top"

    def build(self):
        self.block = Box(40 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.trap = Holes(hole.nut_trap(M3), depth=8 * mm).through(getattr(self.block, self.face))


def test_a_screw_past_a_blind_traps_floor_fails():
    """Spec §2: the screw must not hit the pocket's floor. Under the 6mm wing the nut's far face is 8.4mm down and
    the bore ends 14mm down: 5.6mm of room, which an M3x16 (7.6mm past the nut) overruns by 2mm."""
    assert stack(12, base=Blind).status == "pass"
    deep = stack(16, base=Blind)
    assert deep.status == "fail" and "M3x16 runs 2.0mm into the blind trap's floor" in deep.message, deep.message
    assert "M3x10 reaches 1.6mm past it" in deep.message


def test_a_blind_trap_from_the_far_side_that_never_reaches_the_screw_fails():
    far = stack(30, base=type("B", (Blind,), {"face": "bottom"}))
    assert far.status == "fail" and "drilled from the far side" in far.message, far.message
    assert "stops 12.0mm short" in far.message and "leave depth= out" in far.message


def test_a_pattern_of_uneven_screws_names_the_worst_pair():
    """Two traps, one in the plate's top (under 6mm of wing) and one on a 3mm boss (under 3mm): the deeper nut is the
    worst pair, and the message names it."""

    class Stepped(Part):
        process = "fdm"

        def build(self):
            self.slab = Box(40 * mm, 20 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
            self.boss = Box(10 * mm, 10 * mm, 3 * mm).at(10 * mm, 0 * mm, 0 * mm)
            self.trap = Holes(hole.nut_trap(M3)).through([self.slab.top, self.boss.top])

    class Wing(Part):
        process = "fdm"

        def build(self):
            self.slab = Box(40 * mm, 20 * mm, 3 * mm)
            self.screw = Holes(hole.clearance(M3), at=[(0 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.slab.top)

    for length, status in ((12, "pass"), (8, "fail")):
        class Joint(Assembly):
            def build(self):
                self.base = Stepped()
                self.wing = Wing().at(0 * mm, 0 * mm, 3 * mm)

            def checks(self):
                yield screw_fits(M3, length * mm, through=self.wing.screw, into=self.base.trap)

        [check] = build(Joint()).checks
        assert check.status == status and "(worst: joint.wing.screw hole 0 at (0mm, 0mm) into joint.base.trap[0])" \
            in check.message, check.message


def test_screw_fits_refuses_a_trap_for_another_screw():
    from aicad.core.graph import ModelError

    class P(Part):
        def build(self):
            self.slab = Box(20 * mm, 20 * mm, 6 * mm)
            self.trap = Holes(hole.nut_trap(M4)).through(self.slab.top)

    with pytest.raises(ModelError) as exc:
        screw_fits(M3, 10 * mm, through=Holes(hole.clearance(M3)), into=P().record().trap)
    assert exc.value.code == "bad-check-args"


# --- beyond the brief: the bridge layer's faces, the lints, the cache key, the help, readable refusals -------------


def test_the_bridge_layer_is_pocket_and_no_lint_fires_on_it():
    """The layer's top is the trap's `pocket` (not an opening's `start`); the floor under it prints as a short bridge
    (keyed CLIP) and the layer is one layer on purpose: no thin-wall, no potential-overhang. Open (roof=None), the
    floor round the bore is a real overhang, which the lint still flags."""
    up = type("P", (Plate,), {"face": "bottom"})
    p = up()
    built = evaluate(p)
    assert _extent(built.faces(p.trap.pocket))[2:6:3] == (-6.0, -2.9)  # the layer's top at z = -2.9
    result = build(up(), FDM)
    assert not [d for d in result.diagnostics if d.code in ("thin-wall", "potential-overhang")], \
        [(d.code, d.message) for d in result.diagnostics]
    open_ = build(type("P", (Plate,), {"face": "bottom", "roof": None})(), FDM)
    assert [d for d in open_.diagnostics if d.code == "potential-overhang"]
    from aicad import min_wall

    checked = type("P", (up,), {"checks": lambda self: [min_wall()]})
    [check] = [c for c in build(checked(), FDM).checks if c.name.startswith("min_wall")]
    assert check.passed, check.message  # not the 0.2mm layer


def test_a_bridge_is_for_prints_only():
    class Machined(Plate):
        process = "cnc"
        face = "bottom"

    bridged = volume(evaluate(Machined()).body.shape)
    assert bridged == pytest.approx(volume(evaluate(type("P", (Machined,), {"roof": None})()).body.shape), rel=1e-9)
    assert "FDM only" in hole.nut_trap(M3).explain(process="cnc", profile=NONE)


def test_a_trap_keys_its_profile_reads():
    from aicad.cache import key_material

    assert {"nut_allowance", "fdm.layer_height"} <= {k for k, _ in key_material(Plate(), Profile())["profile"]}


def test_help_holes_names_the_nut_trap():
    text = hole.holes_text()
    assert "hole.nut_trap(M3)" in text and "[fits] nut" in text and 'slot="+v", inset=6*mm' in text
    assert "it stops where it first comes out" in text
    assert "the slot stops where it first comes out" in " ".join(hole.nut_trap.__doc__.split())


def test_a_screw_fits_refusal_names_the_holes_not_a_repr():
    """D1 Task 2's minor: a wrong into= (a diameter hole, a port) is named by its path and what it is."""
    from aicad.core.graph import ModelError

    class P(Part):
        def build(self):
            self.slab = Box(20 * mm, 20 * mm, 6 * mm)
            self.vents = Holes(3 * mm).through(self.slab.top)
            self.port("vent", self.vents)

    p = P().record()
    for into, words in ((p.vents, "p.vents (Holes(3mm), no hole spec)"), (p.vent, "self.p.vents")):
        with pytest.raises(ModelError) as exc:
            screw_fits(M3, 10 * mm, through=Holes(hole.clearance(M3)), into=into)
        assert exc.value.code == "bad-check-args" and words in exc.value.message, exc.value.message
        assert "object at 0x" not in exc.value.message and "Port(" not in exc.value.message


def test_only_a_trap_lists_pocket_and_only_a_slotted_one_slot():
    from aicad.core.graph import role_listing

    assert role_listing(Plate().record().trap) == "wall, bottom, start, pocket"
    assert role_listing(Captive().record().trap) == "wall, bottom, start, pocket, slot"

    class Bare(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 6 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.top)

    assert role_listing(Bare().record().h) == "wall, bottom, start"


@pytest.mark.parametrize("face, slot", [("left", "+u"), ("top", "+u"), ("left", "+v")])
def test_a_slots_ceiling_prints_as_a_short_bridge(face, slot):
    """A slot running sideways prints its ceiling as a bridge the slot's width (5.8mm, keyed CLIP like a teardrop's
    clip): no potential-overhang, a buried trap drilled down from the top or across a wall alike."""

    class Buried(Part):
        process = "fdm"

        def build(self):
            self.block = Box(20 * mm, 20 * mm, 20 * mm)
            at = [xyz(y=0 * mm, z=10 * mm)] if face == "left" else None
            self.trap = Holes(hole.nut_trap(M3, slot=slot, inset=6 * mm), at=at).through(getattr(self.block, face))

    result = build(Buried(), FDM)
    assert result.ok and not [d for d in result.diagnostics if d.code == "potential-overhang"], \
        [(d.code, d.message) for d in result.diagnostics]


def test_a_buried_pocket_drilled_down_gets_its_layer_over_the_bore():
    """Drilled down the print direction, a buried pocket's top is the ceiling: the bore to it stops one layer short
    (roof="bridge"), so the layer bridges the pocket and is drilled out after printing."""

    class Buried(Part):
        process = "fdm"
        roof = "bridge"

        def build(self):
            self.block = Box(20 * mm, 20 * mm, 20 * mm)
            self.trap = Holes(hole.nut_trap(M3, slot="+u", inset=6 * mm, roof=self.roof)).through(self.block.top)

    vol = {roof: volume(evaluate(type("B", (Buried,), {"roof": roof})()).body.shape) for roof in ("bridge", None)}
    assert vol["bridge"] - vol[None] == pytest.approx(math.pi * 1.8 ** 2 * 0.2, rel=1e-6)
    result = build(Buried(), FDM)
    assert not [d for d in result.diagnostics if d.code in ("thin-wall", "potential-overhang")], \
        [(d.code, d.message) for d in result.diagnostics]


def test_a_trap_for_a_non_screw_and_a_bad_inset_are_refused():
    from aicad.catalog import CatalogError

    with pytest.raises(CatalogError) as exc:
        hole.nut_trap(M3_HEATSET)
    assert exc.value.code == "unknown-hardware" and "expected a screw like M3" in exc.value.message
    with pytest.raises(HoleError) as exc:
        hole.nut_trap(M3, slot="+v", inset=0 * mm)
    assert exc.value.code == "bad-hole" and "inset must be positive" in exc.value.message


def test_an_inch_screws_nut_is_not_iso_4032():
    from aicad.catalog.data import UNC1_4_20

    text = hole.nut_trap(UNC1_4_20).explain(process="fdm", profile=FDM)
    assert "ISO 4032" not in text and "nut, 11.1125mm across flats" in text, text
    assert "ISO 4032" in hole.nut_trap(M3).explain(process="fdm", profile=FDM)


def test_explain_names_the_slot_before_the_print_direction():
    text = hole.nut_trap(M3, slot="+u", inset=4 * mm).explain(process="fdm", profile=FDM)
    assert "hex: two flats along the slot (+u), whatever the print direction" in text, text
    assert "hex: a flat toward the print direction across a horizontal FDM axis" in hole.nut_trap(M3).explain(
        process="fdm", profile=FDM)


def test_a_blind_trap_deeper_than_its_pocket_only():
    with pytest.raises(HoleError) as exc:
        Holes(hole.nut_trap(M3), depth=2.9 * mm)
    assert "no deeper than hole.nut_trap(M3)'s pocket (2.9mm from the face)" in exc.value.message


def test_explain_gives_the_pockets_width_across_corners_and_help_says_when_to_give_depth():
    """D1 after-probe P3: the wall beside a pocket clears its corners (M4: 7.3mm across flats, 8.43mm across
    corners), and a trap whose bore runs on into another cut needs depth=."""
    from aicad.hole.help import holes_text

    assert "= 7.3mm across flats, 8.43mm across corners" in hole.nut_trap(M4).explain(process="fdm", profile=FDM)
    assert "hole-through-everything" in holes_text() and "give depth=" in holes_text()


# --- E1 Fix C1: a tip standing out of a through trap's far face; a fit at its limit -----------------------------


def test_a_tip_standing_out_of_a_through_traps_far_face_warns():
    """The 6mm wing on the 6mm plate: an M3x16 reaches past the nut and stands 4mm out of the plate's underside,
    whichever way the trap was drilled; it passes, warning `screw-protrudes`, naming the length that ends inside."""
    top = stack(16)
    assert top.status == "pass" and top.warns == "screw-protrudes", top.message
    assert "its tip stands 4.0mm out of" in top.message and "M3x10 reaches 1.6mm past the nut and ends inside" \
        in top.message
    assert "allow('screw-protrudes'" in top.message
    bottom = stack(16, face="bottom")
    assert bottom.warns == "screw-protrudes" and "its tip stands 4.0mm out of" in bottom.message
    assert "M3x12 reaches 0.5mm past the nut and ends inside" in bottom.message
    assert stack(10).warns is None and stack(12, face="bottom").warns is None  # inside, and flush


def test_a_screw_exactly_one_pitch_past_the_nut_passes_saying_it_has_no_margin():
    # a fit at its limit to within float noise passes (FIT_TOL: numeric, not a print allowance), and says so
    ok = stack(12, face="bottom")
    assert ok.status == "pass" and "(needs one pitch, 0.5mm: exactly that, no margin)" in ok.message, ok.message


# --- a tip standing out of a nut trap's part: into another part, and a deeper pocket ----------------------------


def half_lap(length, floor_at=None):
    """The E1 Task 9 seam: a 5mm upper ply (z 0..5), its M3 socket head in a counterbore, over a 5mm lower ply
    (z -5..0) with an M3 nut trap drilled from its underside; with `floor_at`, a 5mm floor whose top is there."""

    class Upper(Part):
        process = "fdm"

        def build(self):
            self.slab = Box(40 * mm, 40 * mm, 5 * mm)
            self.screw = Holes(hole.clearance(M3, seat="counterbore")).through(self.slab.top)

    class Lower(Part):
        process = "fdm"

        def build(self):
            self.slab = Box(40 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, -5 * mm)
            self.trap = Holes(hole.nut_trap(M3)).through(self.slab.bottom)

    class Floor(Part):
        process = "fdm"

        def build(self):
            self.slab = Box(40 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, floor_at - 5 * mm)

    class Seam(Assembly):
        def build(self):
            self.lower = Lower()
            self.upper = Upper()
            if floor_at is not None:
                self.floor = Floor()

        def checks(self):
            yield screw_fits(M3, length * mm, through=self.upper.screw, into=self.lower.trap)

    [check] = [c for c in build(Seam()).checks if c.name.startswith("screw_fits")]
    return check


def test_a_tip_standing_out_into_another_part_fails():
    """A tip standing out of the trap's part's face warns where nothing meets that face, and fails, naming the part
    it runs into, where something does: the M3x10 stands 3.2mm out of the lower ply's underside."""
    clear = half_lap(10, floor_at=-8.5 * mm)  # the floor 3.5mm below the underside: the tip stops 0.3mm short
    assert clear.status == "pass" and clear.warns == "screw-protrudes", clear.message
    hit = half_lap(10, floor_at=-5 * mm)  # the floor under the underside
    assert hit.status == "fail" and hit.warns is None, hit.message
    assert "its tip stands 3.2mm out of seam.lower's far face, 3.2mm into seam.floor" in hit.message, hit.message
    assert "allow(" not in hit.message
    deep = half_lap(10, floor_at=-7 * mm)  # 2mm below: the tip runs 1.2mm into it
    assert deep.status == "fail" and "1.2mm into seam.floor" in deep.message, deep.message


def test_a_far_side_trap_names_a_deeper_pocket_when_no_stock_length_ends_inside():
    """E1 Task 9's seam: the nut's far face 6.3mm from the head's seat leaves 0.5mm to the underside, so no stock
    length reaches a pitch past it and ends inside; a pocket 0.8mm deeper takes an M3x6, not a slotted trap's
    inset= (the trap opens on the underside)."""
    check = half_lap(10)
    assert check.status == "pass" and check.warns == "screw-protrudes", check.message
    assert "its tip stands 3.2mm out of seam.lower's far face" in check.message, check.message
    assert ("a deeper pocket, hole.nut_trap(M3, depth=3.7mm), takes an M3x6 0.5mm past the nut, ending 0.8mm "
            "inside and leaving a 1.3mm wall over the nut") in check.message, check.message
    assert "inset=" not in check.message

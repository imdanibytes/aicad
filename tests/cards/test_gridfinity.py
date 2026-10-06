"""The `gridfinity` card (M2e Task 10): Gridfinity bins and baseplates. A bin or a baseplate made with the card's
helpers passes every rule; one that breaks one rule fails that rule alone, citing its source; the helpers give the
research note's values (docs/superpowers/research/cards/gridfinity.md); `aicad card gridfinity` shows them."""
import json

import pytest

from aicad import Assembly, Datum, Extrude, Holes, Loft, Part, Sketch, build, deg, mm
from aicad.cards import CardError, get_card, gridfinity, spec_call
from aicad.cli import main
from tests.cards._helpers import assert_fails_alone, failed, rules_of

BIN_RULES = ["grid", "feet", "height"]
PLATE_RULES = ["grid", "sockets"]


def rounded(w, d, r):
    u, v = w / 2, d / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class Bin(Part):
    """A bin made from the card: the feet (one ruled loft per unit), the body on them up to the spec's total height,
    a pocket down to 7mm above the feet's bottom and the stacking lip cut round its top. `drawn` is the spec the model
    is drawn from (by default the one it follows); `square` draws the feet's sections square-cornered; `one_foot`
    draws one foot under the whole bin; `outline_size` replaces the body's outline; `extra` stands the body that much
    taller; `magnets` adds the magnets' pockets; `on_top` binds the pocket's floor as the footprint; `trim` takes that
    much off the lip's top (a filleted lip's height); `lip_cut=False` leaves the lip uncut, the body solid above the
    wall; `walls` cuts the pocket from the very top instead, that far inside the outline, with no lip; `divider` stands
    a 1.2mm wall across the bin at its middle (along v), from the pocket's floor up to that height above the feet."""

    spec = gridfinity.bin(1, 1, 3)
    drawn = None
    square = False
    one_foot = False
    outline_size = None
    extra = 0 * mm
    magnets = False
    on_top = False
    trim = 0 * mm
    lip_cut = True
    walls = None
    divider = None

    def sections(self, spec):
        """The feet's sections: the card's, or drawn square-cornered, or one foot as wide as the bin."""
        profile = spec.foot_profile()
        if not (self.square or self.one_foot):
            return profile
        g = spec.grid - spec.gap
        grow_x = (spec.units_x - 1) * spec.grid if self.one_foot else 0 * mm
        grow_y = (spec.units_y - 1) * spec.grid if self.one_foot else 0 * mm
        out = []
        for (h, _), inset, r in zip(profile, (2.95, 2.15, 2.15, 0), (0.8, 1.6, 1.6, 3.75)):
            w, d = g - 2 * inset * mm + grow_x, g - 2 * inset * mm + grow_y
            out.append((h, Sketch.rect(w, d) if self.square else rounded(w, d, r * mm)))
        return out

    def build(self):
        spec = self.drawn or self.spec
        profile = self.sections(spec)
        self.levels = Datum.offsets(self.origin, [h for h, _ in profile] + [spec.height + self.extra])
        outline = spec.outline() if self.outline_size is None else rounded(*self.outline_size, spec.corner)
        self.body = Extrude(outline.on(self.levels[3]), spec.total - spec.foot_h + self.extra - self.trim)
        centres = [(0 * mm, 0 * mm)] if self.one_foot else spec.unit_centres()
        for k, c in enumerate(centres):
            setattr(self, f"foot_{k}", Loft([s.on(self.levels[i], offset=c) for i, (_, s) in enumerate(profile)],
                                            ruled=True))
        if self.walls is not None:  # straight walls to the top, no lip
            self.top = Datum.offset(self.origin, spec.total)
            self.pocket = Extrude(rounded(spec.width - 2 * self.walls, spec.depth - 2 * self.walls,
                                          spec.corner - self.walls).on(self.top), spec.total - 7 * mm, cut=True)
            self.follows(self.spec, footprint=self.foot_0.start)
            return
        inner = 2 * spec.lip_inset
        self.pocket = Extrude(rounded(spec.width - inner, spec.depth - inner, spec.corner - spec.lip_inset)
                              .on(self.levels[4]), spec.height - 7 * mm + self.extra, cut=True)  # down to 7mm
        if spec.lip and self.lip_cut:
            lip = spec.lip_profile()
            self.lip_levels = Datum.offsets(self.origin, [h + self.extra for h, _ in lip])
            self.lip = Loft([s.on(self.lip_levels[i]) for i, (_, s) in enumerate(lip)], ruled=True, cut=True)
        if self.divider is not None:
            self.floor = Datum.offset(self.origin, 7 * mm)
            self.wall = Extrude(Sketch.rect(1.2 * mm, spec.depth - 2 * mm).on(self.floor), self.divider - 7 * mm)
        if self.magnets:
            self.pockets = Holes(spec.magnet_hole, spec.magnet_depth, at=spec.magnet_points()).through(
                self.foot_0.start)
        self.follows(self.spec, footprint=self.pocket.end if self.on_top else self.foot_0.start)


def made(cls=Bin, **attrs):
    return build(type("B", (cls,), attrs)())


class Plate(Part):
    """A baseplate made from the card: its outline `floor` + the sockets' depth thick, one ruled loft cut per unit.
    `square` cuts square-cornered sockets; `size` replaces the outline; `seatless` draws the plate without the 0.35mm
    seat (the profile's 4.65mm alone: the floor, or the underside, that much higher); `deeper` carries the sockets
    straight on down into the floor."""

    spec = gridfinity.baseplate(2, 2)
    floor = 0 * mm
    square = False
    size = None
    seatless = False
    deeper = 0 * mm
    magnets = False
    centres = None  # the sockets' places, by default the spec's unit_centres()

    def build(self):
        spec = self.spec
        outline = spec.outline() if self.size is None else rounded(*self.size, spec.corner)
        self.plate = Extrude(outline, (spec.socket_h if self.seatless else spec.socket_depth) + self.floor)
        profile = spec.socket_profile(self.floor)
        if self.square:
            profile = [(h, Sketch.rect(spec.grid - 2 * i * mm, spec.grid - 2 * i * mm))
                       for (h, _), i in zip(profile, [2.85, 2.85, 2.15, 2.15, -0.5])]
        if self.seatless:  # the 4.65mm profile alone: every section the seat lower, the seat's own dropped on a floor
            profile = [(h - spec.seat, s) for h, s in (profile[1:] if self.floor > 0 * mm else profile)]
        if self.deeper > 0 * mm:  # the socket carried on straight down below its depth, into the floor
            profile = [(profile[0][0] - self.deeper, profile[0][1])] + profile
        self.levels = Datum.offsets(self.origin, [h for h, _ in profile])
        for k, c in enumerate(self.centres or spec.unit_centres()):
            setattr(self, f"socket_{k}", Loft([s.on(self.levels[i], offset=c) for i, (_, s) in enumerate(profile)],
                                              ruled=True, cut=True))
        if self.magnets:
            self.pockets = Holes(spec.magnet_hole, spec.magnet_depth, at=spec.magnet_points()).through(
                self.plate.end)
        self.follows(spec, footprint=self.plate.start)


# --- parts that follow the card -------------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", [gridfinity.bin(1, 1, 3), gridfinity.bin(2, 1, 6), gridfinity.bin(2, 2, 3, lip=False),
                                  gridfinity.bin(1, 3, 2)], ids=str)
def test_a_bin_made_from_the_card_passes_every_rule(spec):
    result = made(spec=spec)
    checks = rules_of(result)
    assert list(checks) == BIN_RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert checks["grid"].measured == f"{max(spec.width, spec.depth)} x {min(spec.width, spec.depth)}"
    assert checks["height"].measured == spec.total
    n = spec.units_x * spec.units_y
    assert checks["feet"].measured == f"{n} {'foot' if n == 1 else 'feet'}, each on its profile"


@pytest.mark.parametrize("spec, floor", [(gridfinity.baseplate(1, 1), 0 * mm), (gridfinity.baseplate(3, 2), 0 * mm),
                                         (gridfinity.baseplate(2, 2), 2.4 * mm)], ids=str)
def test_a_baseplate_made_from_the_card_passes_every_rule(spec, floor):
    result = made(Plate, spec=spec, floor=floor)
    checks = rules_of(result)
    assert list(checks) == PLATE_RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert checks["grid"].measured == f"{max(spec.width, spec.depth)} x {min(spec.width, spec.depth)}"
    below = "open below 5mm" if floor == 0 * mm else "on a floor 2.4mm thick"
    assert checks["sockets"].measured == f"{spec.units_x * spec.units_y} sockets, each on its profile, {below}"


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = gridfinity.bin(2, 1, 3, lip=False)
            profile = spec.foot_profile()
            self.levels = Datum.offsets(self.origin, [h for h, _ in profile])
            self.body = Extrude(spec.outline().on(self.levels[-1]), spec.total - spec.foot_h)
            for k, c in enumerate(spec.unit_centres()):
                setattr(self, f"foot_{k}", Loft([s.on(self.levels[i], offset=c) for i, (_, s) in enumerate(profile)],
                                                ruled=True))
            self.follows(spec, footprint=self.foot_0.start)

    assert "self.follows(spec, footprint=self.foot_0.start)" in gridfinity.__doc__
    assert "spec = gridfinity.bin(2, 1, 3, lip=False)" in gridfinity.__doc__
    result = build(Example())
    assert list(rules_of(result)) == BIN_RULES and failed(result) == []


def test_magnet_pockets_in_the_feet_and_the_floor_pass():
    assert failed(made(spec=gridfinity.bin(2, 1, 3), magnets=True)) == []
    assert failed(made(Plate, floor=2.4 * mm, magnets=True)) == []


def test_a_bin_and_a_baseplate_turned_in_an_assembly_pass():
    class Drawer(Assembly):
        def build(self):
            self.plate = Plate().at(10 * mm, 20 * mm, 0 * mm, turn=30 * deg)
            self.box = type("B", (Bin,), {"spec": gridfinity.bin(2, 1, 3)})().at(-60 * mm, 5 * mm, 3 * mm,
                                                                                 turn=-75 * deg)

    result = build(Drawer())
    checks = [c for c in result.checks if c.name.startswith("gridfinity ")]
    assert len(checks) == 5 and all(c.passed for c in checks), [c.message for c in checks if not c.passed]


# --- padded baseplates (a drawer insert) ---------------------------------------------------------------------------

PADDED = gridfinity.baseplate(2, 2, pad=(10 * mm, 0 * mm, 5 * mm, 3 * mm))


@pytest.mark.parametrize("spec, floor", [
    (PADDED, 0 * mm), (PADDED, 2.4 * mm), (gridfinity.baseplate(3, 2, pad=6.5 * mm), 0 * mm),
    (gridfinity.baseplate(1, 1, pad=(0 * mm, 12 * mm, 0 * mm, 0 * mm)), 0 * mm),
], ids=str)
def test_a_padded_baseplate_passes_every_rule(spec, floor):
    # the drawer insert gridfinity-rebuilt's "fit to drawer" makes: the grid with solid padding cast into its edges
    result = made(Plate, spec=spec, floor=floor)
    checks = rules_of(result)
    assert list(checks) == PLATE_RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    assert checks["grid"].measured == f"{max(spec.width, spec.depth)} x {min(spec.width, spec.depth)}"


def test_a_padded_baseplate_turned_in_an_assembly_passes():
    square = gridfinity.baseplate(2, 1, pad=(0 * mm, 0 * mm, 0 * mm, 42 * mm))  # 84mm square: any quarter turn

    class Drawer(Assembly):
        def build(self):
            self.a = type("P", (Plate,), {"spec": PADDED})().at(0 * mm, 0 * mm, 0 * mm, turn=180 * deg)
            self.b = type("P", (Plate,), {"spec": PADDED})().at(200 * mm, 0 * mm, 0 * mm, turn=33 * deg)
            self.c = type("P", (Plate,), {"spec": square})().at(400 * mm, 0 * mm, 0 * mm, turn=90 * deg)
            self.d = type("P", (Plate,), {"spec": square})().at(600 * mm, 0 * mm, 0 * mm, turn=-90 * deg)

    result = build(Drawer())
    checks = [c for c in result.checks if c.name.startswith("gridfinity ")]
    assert len(checks) == 8 and all(c.passed for c in checks), [c.message for c in checks if not c.passed]


def test_a_padded_plate_with_its_sockets_centred_on_the_plate_fails_sockets():
    # the sockets on the plate's middle, not where the padding puts the grid: 5mm off along u, 1mm along v
    unpadded = gridfinity.baseplate(2, 2).unit_centres()
    check = assert_fails_alone(made(Plate, spec=PADDED, centres=unpadded), "sockets", spec=PADDED)
    assert check.measured == ("the sockets are centred on the plate, not on the grid its padding places (left 10mm, "
                              "right 0mm, front 5mm, back 3mm): draw them at spec.unit_centres()")


def test_a_padded_plate_with_one_socket_off_the_grid_fails_sockets():
    centres = PADDED.unit_centres()
    centres[3] = (centres[3][0] + 1 * mm, centres[3][1])
    check = assert_fails_alone(made(Plate, spec=PADDED, centres=centres), "sockets", spec=PADDED)
    assert check.measured.startswith("unit (2, 2) at ")


def test_a_padded_plate_following_the_unpadded_spec_fails_grid_and_says_so():
    class Unstated(Plate):  # drawn padded, following baseplate(2, 2)
        spec = PADDED

        def follows(self, spec, **roles):
            return super().follows(gridfinity.baseplate(2, 2), **roles)

    result = build(Unstated())  # the sockets fail too: unpadded, the grid is read on the plate's middle
    assert failed(result) == ["grid", "sockets"]
    check = rules_of(result)["grid"]
    assert check.measured == ("94mm x 92mm: 10mm x 8mm over the units: padded? state it, baseplate(2, 2, pad=(left, "
                              "right, front, back))")


def test_the_padding_values_and_helpers():
    assert (PADDED.width, PADDED.depth) == (94 * mm, 92 * mm)
    assert (PADDED.pad_left, PADDED.pad_right, PADDED.pad_front, PADDED.pad_back) == (10 * mm, 0 * mm, 5 * mm, 3 * mm)
    assert PADDED.pad_left.source is gridfinity.REBUILT_PAD and PADDED.pad_left.source.kind == "maker"
    # the grid's middle is (10 - 0) / 2 along u and (5 - 3) / 2 along v from the plate's
    assert [(x.value, y.value) for x, y in PADDED.unit_centres()] == [(-16, -20), (-16, 22), (26, -20), (26, 22)]
    assert (PADDED.magnet_points()[0][0].value, PADDED.magnet_points()[0][1].value) == (-29, -33)
    assert str(PADDED) == "gridfinity baseplate 2 x 2, padding 10, 0, 5, 3mm (left, right, front, back)"
    assert str(gridfinity.baseplate(3, 2, pad=6.5 * mm)) == "gridfinity baseplate 3 x 2, padding 6.5mm"
    assert gridfinity.baseplate(2, 2, pad=0 * mm) == gridfinity.baseplate(2, 2)
    assert str(gridfinity.baseplate(2, 2, pad=[0 * mm] * 4)) == "gridfinity baseplate 2 x 2"


@pytest.mark.parametrize("pad", [-1 * mm, (1 * mm, 2 * mm), 5, (1 * mm, 1 * mm, 1 * mm, 1 * deg), "5mm"])
def test_a_padding_the_card_cannot_take_is_refused(pad):
    with pytest.raises(CardError) as info:
        gridfinity.baseplate(2, 2, pad=pad)
    assert info.value.code == "unknown-spec" and "pad=(left, right, front, back)" in info.value.message


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_bin_on_the_full_grid_fails_grid_naming_the_missing_gap():
    spec = gridfinity.bin(2, 1, 3)
    check = assert_fails_alone(made(spec=spec, outline_size=(84 * mm, 42 * mm)), "grid")
    assert check.measured == "84mm x 42mm: the grid's full 84mm x 42mm, with no gap"
    assert check.expected == "83.5mm x 41.5mm (2 x 1 units of 42mm, less 0.5mm), within 0.1mm"


def test_square_cornered_feet_fail_feet():
    check = assert_fails_alone(made(square=True), "feet")
    assert "corner" in check.measured and "sharper than the profile's R1.2" in check.measured


def test_one_foot_under_two_units_fails_feet():
    check = assert_fails_alone(made(spec=gridfinity.bin(2, 1, 3), one_foot=True), "feet")
    # unit (1, 1) is the first along the footprint's axes, whose signs are the face's own: its world centre says where
    assert check.measured.startswith("unit (1, 1) at (21.0, 0.0, 0.0)mm, its +u side")
    assert "material just outside the profile" in check.measured


def test_a_footprint_that_is_not_the_bins_bottom_fails_feet():
    check = assert_fails_alone(made(on_top=True), "feet")
    assert check.measured == "the footprint is not the bin's bottom: the body reaches 18.4mm below it (bind a foot's " \
                             "bottom)"


def test_a_bin_without_its_lip_fails_height_naming_it():
    check = assert_fails_alone(made(drawn=gridfinity.bin(1, 1, 3, lip=False)), "height")
    assert check.measured == "21mm: no stacking lip (follow bin(..., lip=False))"
    assert check.expected == "24.55mm to 25.4mm (3 x 7mm and a 3.55 to 4.4mm lip), within 0.1mm"


def test_a_rebuilt_style_lip_passes_height():
    # gridfinity-rebuilt fillets the lip's tip 0.6mm: its top stands 3.55mm above the wall, 0.85mm under the sharp one
    result = made(trim=0.85 * mm)
    assert failed(result) == [] and rules_of(result)["height"].measured == 24.55 * mm


@pytest.mark.parametrize("attrs, fault", [
    ({"lip_cut": False}, "material 2mm inside the outline, 1.6mm above the wall, in the lip's opening, on its +u side"),
    ({"walls": 1.2 * mm}, "no material 2.15mm inside the outline, 0.35mm above the wall, where the lip's foot "
                          "stands, on its +u side"),
    ({"walls": 2.2 * mm}, "material 2mm inside the outline, 1.6mm above the wall, in the lip's opening, on its +u "
                          "side"),
], ids=["solid-top", "thin-walls", "thick-walls"])
def test_a_bin_drawn_to_full_height_with_no_lip_fails_height(attrs, fault):
    # its height is the lip's, so only the lip's profile, probed in the body, tells it has none
    check = assert_fails_alone(made(**attrs), "height")
    assert check.measured == f"25.4mm, but no stacking lip: {fault} (cut spec.lip_profile())"


@pytest.mark.parametrize("height", [23 * mm, 25.4 * mm], ids=["2mm-above-the-wall", "to-the-top"])
def test_a_centre_divider_above_the_wall_leaves_the_lip_found(height):
    # a 2x1 bin's middle is a unit boundary, where a divider goes: the lip is probed away from it (M2e final re-review)
    spec = gridfinity.bin(2, 1, 3)
    result = made(spec=spec, divider=height)
    assert failed(result) == [], {k: c.message for k, c in rules_of(result).items()}


def test_both_lip_styles_pass_the_lip_probes_turned_in_an_assembly():
    class Shelf(Assembly):
        def build(self):
            self.sharp = type("B", (Bin,), {})().at(10 * mm, 20 * mm, 5 * mm, turn=30 * deg)
            self.filleted = type("B", (Bin,), {"trim": 0.85 * mm})().at(-60 * mm, 0 * mm, 0 * mm, turn=-75 * deg)

    result = build(Shelf())
    checks = [c for c in result.checks if c.name.startswith("gridfinity ")]
    assert len(checks) == 6 and all(c.passed for c in checks), [c.message for c in checks if not c.passed]


def test_feet_added_under_the_units_fail_height():
    check = assert_fails_alone(made(spec=gridfinity.bin(1, 1, 3, lip=False), extra=4.75 * mm), "height")
    assert check.measured == "25.75mm: the feet added under 3 units (the units count from the feet's bottom)"


def test_a_baseplate_the_size_of_a_bin_fails_grid():
    check = assert_fails_alone(made(Plate, size=(83.5 * mm, 83.5 * mm)), "grid")
    assert check.measured == "83.5mm x 83.5mm"
    assert check.expected == "84mm x 84mm (2 x 2 units of 42mm), within 0.1mm"


def test_square_cornered_sockets_fail_sockets():
    check = assert_fails_alone(made(Plate, square=True), "sockets")
    assert "corner" in check.measured and "sharper than the profile's R" in check.measured


def test_a_rebuilt_style_5mm_open_plate_passes_and_a_4_65mm_plate_fails():
    result = made(Plate, spec=gridfinity.baseplate(1, 1))  # gridfinity-rebuilt's BASEPLATE_HEIGHT, 5mm, open below
    assert failed(result) == []
    assert rules_of(result)["sockets"].measured == "1 sockets, each on its profile, open below 5mm"
    check = assert_fails_alone(made(Plate, spec=gridfinity.baseplate(1, 1), seatless=True), "sockets")
    assert check.measured == ("4.65mm thick: thinner than a foot's 5mm down (the 4.65mm profile and the 0.35mm seat): "
                              "the feet stand out below it")


def test_a_floor_at_the_profiles_depth_fails_sockets_and_a_deeper_one_passes():
    check = assert_fails_alone(made(Plate, floor=2 * mm, seatless=True), "sockets")
    assert check.measured == ("unit (1, 1) at (21.0, -21.0, 0.0)mm: its floor stands above 5mm down, holding the bins "
                              "up (a floor at the profile's 4.65mm leaves no seat)")
    result = made(Plate, floor=2 * mm, deeper=0.6 * mm)
    assert failed(result) == [] and rules_of(result)["sockets"].measured.endswith("open below 5mm")


def test_a_baseplate_thinner_than_its_sockets_fails_sockets():
    class Thin(Plate):
        def build(self):
            self.plate = Extrude(self.spec.outline(), 4 * mm)
            self.follows(self.spec, footprint=self.plate.start)

    check = assert_fails_alone(build(Thin()), "sockets")
    assert check.measured.startswith("4mm thick: thinner than a foot's 5mm down")


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_values():
    b = gridfinity.bin(2, 1, 6)
    assert (b.grid, b.gap, b.width, b.depth, b.height_unit, b.height, b.lip_h, b.total) == (
        42 * mm, 0.5 * mm, 83.5 * mm, 41.5 * mm, 7 * mm, 42 * mm, 4.4 * mm, 46.4 * mm)
    assert (b.foot_low, b.foot_mid, b.foot_top, b.foot_h, b.foot_inset) == (0.8 * mm, 1.8 * mm, 2.15 * mm, 4.75 * mm,
                                                                            2.95 * mm)
    assert (b.corner, b.corner_mid, b.corner_low) == (3.75 * mm, 1.6 * mm, 0.8 * mm)
    # one radius, inset with the profile
    assert (b.corner - b.foot_inset).value == pytest.approx(b.corner_low.value)
    assert (b.corner - b.foot_top).value == pytest.approx(b.corner_mid.value)
    assert (b.lip_top, b.lip_mid, b.lip_low, b.lip_inset) == (1.9 * mm, 1.8 * mm, 0.7 * mm, 2.6 * mm)
    assert (b.lip_top + b.lip_mid + b.lip_low).value == pytest.approx(b.lip_h.value)
    assert (b.magnet_hole, b.magnet_depth, b.magnet_square) == (6.5 * mm, 2.4 * mm, 26 * mm)
    assert gridfinity.bin(1, 1, 3).total == 25.4 * mm and gridfinity.bin(1, 1, 3, lip=False).total == 21 * mm
    p = gridfinity.baseplate(3, 2)
    assert (p.seat, p.socket_depth, b.lip_min) == (0.35 * mm, 5 * mm, 3.55 * mm)
    assert p.seat.source.kind == "maker" and b.lip_min.source.kind == "maker"
    assert (p.width, p.depth, p.corner, p.socket_h, p.socket_inset) == (126 * mm, 84 * mm, 4 * mm, 4.65 * mm,
                                                                         2.85 * mm)
    assert (p.socket_top, p.socket_mid, p.socket_low, p.corner_mid, p.corner_low, p.screw_hole) == (
        2.15 * mm, 1.8 * mm, 0.7 * mm, 1.85 * mm, 1.15 * mm, 3.5 * mm)
    assert (p.corner - p.socket_top).value == pytest.approx(p.corner_mid.value)
    assert (p.corner - p.socket_inset).value == pytest.approx(p.corner_low.value)
    assert str(b) == "gridfinity bin 2 x 1 x 6u" and str(p) == "gridfinity baseplate 3 x 2"
    assert str(gridfinity.bin(2, 2, 3, lip=False)) == "gridfinity bin 2 x 2 x 3u, no lip"
    assert b.grid_tol.typical and b.grid.source.kind == "maker"


def test_the_helpers():
    b = gridfinity.bin(2, 1, 3)
    assert [(x.value, y.value) for x, y in b.unit_centres()] == [(-21, 0), (21, 0)]
    assert [h.value for h, _ in b.foot_profile()] == [0, 0.8, 2.6, 4.75]
    assert [h.value for h, _ in b.lip_profile()] == pytest.approx([21, 21.7, 23.5, 25.9])
    assert len(b.magnet_points()) == 8 and (b.magnet_points()[0][0].value, b.magnet_points()[0][1].value) == (-34, -13)
    p = gridfinity.baseplate(1, 1)
    assert [h.value for h, _ in p.socket_profile()] == pytest.approx([-0.5, 0.35, 1.05, 2.85, 5.5])
    assert [h.value for h, _ in p.socket_profile(2 * mm)] == pytest.approx([2, 2.35, 3.05, 4.85, 7.5])


def test_the_rule_and_convention_text_is_the_specs_values():
    for spec in gridfinity.EXAMPLES:
        text = {r.id: r.text for r in type(spec).rules}
        assert f"its units of {spec.grid}" in text["grid"] and f"within {spec.grid_tol}" in text["grid"]
        if isinstance(spec, gridfinity.GridfinityBin):
            assert f"less {spec.gap} each way" in text["grid"]
            assert (f"{spec.foot_low} at 45deg, {spec.foot_mid} upright and {spec.foot_top} at 45deg ({spec.foot_h} "
                    f"tall), its corners rounded {spec.corner_low} at the bottom, {spec.corner_mid} on the upright "
                    f"and {spec.corner} at the top") in text["feet"]
            assert f"its units of {spec.height_unit}" in text["height"]
            assert f"{spec.lip_min.value:g} to {spec.lip_h} above that" in text["height"]
            lip = next(c.text for c in spec.conventions if c.id == "stacking-lip")
            assert f"{spec.lip_top} at 45deg, {spec.lip_mid} upright and {spec.lip_low} at 45deg ({spec.lip_h} tall, " \
                   f"{spec.lip_inset} in)" in lip
        else:
            assert "plus its padding" in text["grid"] and "where its padding places it" in text["sockets"]
            assert (f"{spec.socket_top} at 45deg, {spec.socket_mid} upright and {spec.socket_low} at 45deg "
                    f"({spec.socket_h}), then straight down {spec.seat} more, so a foot bottoms {spec.socket_depth} "
                    f"down; its corners rounded {spec.corner} at the top, {spec.corner_mid} on the upright and "
                    f"{spec.corner_low} at the bottom") in text["sockets"]
        magnets = next(c.text for c in spec.conventions if c.id == "magnets")
        assert f"pockets {spec.magnet_hole}" in magnets and f"{spec.magnet_square} square" in magnets


@pytest.mark.parametrize("call", [lambda: gridfinity.bin(0, 1, 3), lambda: gridfinity.bin(1.5, 1, 3),
                                  lambda: gridfinity.bin(1, 1, "3"), lambda: gridfinity.bin(1, 1, 3, lip="yes"),
                                  lambda: gridfinity.bin(True, 1, 3), lambda: gridfinity.baseplate(2, 0),
                                  lambda: gridfinity.baseplate(42 * mm, 1)])
def test_a_size_the_card_lacks_is_refused(call):
    with pytest.raises(CardError) as info:
        call()
    assert info.value.code == "unknown-spec"


def test_an_integral_float_count_is_its_int():
    assert gridfinity.bin(2.0, 1, 3.0) == gridfinity.bin(2, 1, 3)
    assert str(gridfinity.baseplate(3.0, 2.0)) == "gridfinity baseplate 3 x 2"


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_gridfinity_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "gridfinity"]) == 0
    out = capsys.readouterr().out
    for line in ("spec bin(units_x: int = 1, units_y: int = 1, units_z: int = 3, lip: bool = True) -> GridfinityBin",
                 "spec baseplate(units_x: int = 1, units_y: int = 1, pad: tuple | Quantity | None = None) -> "
                 "GridfinityBaseplate",
                 "  follow: self.follows(gridfinity.bin(...), footprint=<face>)",
                 "  follow: self.follows(gridfinity.baseplate(...), footprint=<face>)",
                 "  example gridfinity bin 1 x 1 x 3u", "  example gridfinity baseplate 3 x 2",
                 "    total = 46.4mm  (Stu142, Gridfinity Documentation (the specification of Zack Freedman's original "
                 "models, 2023-11-10), drawing Bin Total Height: 7 x units + 4.4 stacking lip)"):
        assert line in out.splitlines(), line
    for item in BIN_RULES + ["sockets", "stacking-lip", "magnets", "print"]:
        assert f"    {item}: " in out, item
    assert main(["card", "gridfinity", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [s["name"] for s in card["specs"]] == ["bin", "baseplate"]
    assert [r["id"] for r in card["specs"][0]["rules"]] == BIN_RULES
    assert [r["id"] for r in card["specs"][1]["rules"]] == PLATE_RULES


def test_the_card_is_found_by_its_keywords(capsys):
    from aicad.cards import find_cards

    for query in ("gridfinity", "baseplate", "stacking lip"):
        assert get_card("gridfinity") in find_cards(query), query
    assert main(["catalog", "gridfinity"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: gridfinity (aicad card gridfinity)"
    assert spec_call(get_card("gridfinity")) == "gridfinity.bin(...)"


PART = '''"""A 2 x 1 Gridfinity bin for screwdriver bits."""
from aicad import Box, Part, mm


class Bits(Part):
    def build(self):
        self.box = Box(83.5 * mm, 41.5 * mm, 21 * mm)
'''


def test_a_part_naming_gridfinity_gets_the_hint_and_a_bare_baseplate_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "bits.py").write_text(PART)
    assert main(["build", str(root / "parts" / "bits.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    assert hint["message"] == ("parts/bits.py:1 names Gridfinity bin: aicad has the card 'gridfinity' (aicad card "
                               "gridfinity); follow it with self.follows(gridfinity.bin(...), ...) so the build checks "
                               "it")
    (root / "parts" / "bits.py").write_text(PART.replace("2 x 1 Gridfinity bin", "baseplate"))
    assert main(["build", str(root / "parts" / "bits.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == []

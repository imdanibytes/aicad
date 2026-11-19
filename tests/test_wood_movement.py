"""Solid wood's movement, round two (spec 2026-10-28 wood and timber round two, B): a board's cup
(`aicad.processes.wood.wood_rules.cup`, the `wood-stock` info and the `wood-cup` warning, held flat by a `wood.movement_ok`), a glued
tenon's movement across its glue line (`wood-tenon-width`), and `wood.movement_ok` in the board's thickness, against
holders that move too. Oracles are closed forms written here from the Wood Handbook's ΔD = D·C·ΔMC."""
import math

import pytest

from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, build, mm
from aicad.processes.wood import wood_rules as rules
from aicad.errors import AicadError
from aicad.kits import wood
from aicad.profile import Profile

OAK = Profile(process="wood", material="white_oak")
SEASON = rules.season(OAK)
WHITE_OAK = rules.species("white_oak")


# --- cup ------------------------------------------------------------------------------------------------------------


def test_a_flatsawn_board_cups_as_width_squared_over_thickness():
    de = rules.PITH_FACE * (WHITE_OAK.tangential - WHITE_OAK.radial) * SEASON.swing
    assert rules.cup(WHITE_OAK, "flat", 180, 25, SEASON.swing) == pytest.approx(180 ** 2 * de / (8 * 25))
    assert rules.cup("white_oak", "flat", 180, 25, SEASON.swing) == pytest.approx(0.854, abs=1e-3)
    assert rules.cup(WHITE_OAK, "quarter", 180, 25, 6) == 0 == rules.cup(WHITE_OAK, "rift", 180, 25, 6)
    assert rules.cup("plywood", "flat", 600, 18, 6) == 0
    for bad in (("steel", "flat", 100, 20, 6), (WHITE_OAK, "sliced", 100, 20, 6), (WHITE_OAK, "flat", 0, 20, 6),
                (WHITE_OAK, "flat", 100, -1, 6)):
        with pytest.raises(AicadError):
            rules.cup(*bad)


class Slab(Part):
    grain = "x"
    thickness: Length = 22 * mm
    width: Length = 400 * mm

    def build(self):
        self.board = Box(600 * mm, self.width, self.thickness)


class GluedSlab(Slab):
    boards = 2


class QuarterSlab(GluedSlab):
    sawn = "quarter"


def _wood(result):
    return {d.code: d for d in result.diagnostics if d.code.startswith("wood-")}


def test_wood_stock_gives_the_thickness_and_each_boards_cup():
    stock = _wood(build(GluedSlab(), OAK))["wood-stock"].message
    t = 22 * WHITE_OAK.radial * SEASON.swing  # a flatsawn board's thickness moves radially
    assert f"its 22mm thickness {t:.2g}mm" in stock, stock
    each = rules.cup(WHITE_OAK, "flat", 200, 22, SEASON.swing)
    assert f"each of its 2 boards (200mm) cups {each:.2g}mm" in stock, stock
    assert "no cup (quartersawn)" in _wood(build(QuarterSlab(), OAK))["wood-stock"].message


def test_a_wide_flatsawn_board_cups_and_warns():
    found = _wood(build(GluedSlab(), OAK))
    cup = rules.cup(WHITE_OAK, "flat", 200, 22, SEASON.swing)
    assert cup > rules.CUP_LIMIT
    msg = found["wood-cup"].message
    need = math.ceil(2 * math.sqrt(cup / rules.CUP_LIMIT))  # boards narrow enough to cup under the limit
    assert f"boards = {need}" in msg and "quarter" in msg and "wood.movement_ok(" in msg, msg
    assert rules.cup(WHITE_OAK, "flat", 400 / need, 22, SEASON.swing) <= rules.CUP_LIMIT
    assert "wood-cup" not in _wood(build(QuarterSlab(), OAK))
    assert "wood-cup" not in _wood(build(GluedSlab(width=300 * mm), OAK))  # 150mm boards cup 0.67mm


class Batten(Part):
    """A steel batten the slab rests on: it holds its size."""

    process, material = "none", "steel"

    def build(self):
        self.bar = Box(40 * mm, 400 * mm, 20 * mm)


class HeldFlat(Assembly):
    hold = True

    def build(self):
        self.slab = GluedSlab().at(0 * mm, 0 * mm, 20 * mm)
        self.batten = Batten()

    def checks(self):
        if self.hold:
            yield wood.movement_ok(self.slab, held_by=[self.batten])


def test_a_board_wood_movement_names_is_held_flat():
    held = build(HeldFlat(), OAK)
    assert [c.passed for c in held.checks] == [True], [c.message for c in held.checks]
    assert "wood-cup" not in _wood(held)

    class Loose(HeldFlat):
        hold = False

    assert "wood-cup" in _wood(build(Loose(), OAK))


# --- a glued tenon's width ------------------------------------------------------------------------------------------


class Post(Part):
    grain = "z"

    def build(self):
        self.stock = Box(68 * mm, 68 * mm, 300 * mm)


class Rail(Part):
    """A rail along +x from its shoulder at x = 0; a tenon 8mm thick, `tenon_w` wide and `tenon_l` long on its -x
    end."""

    grain = "x"
    tenon_w: Length = 75 * mm
    tenon_l: Length = 40 * mm

    def build(self):
        self.board = Box(200 * mm, 22 * mm, 100 * mm).at(100 * mm, 0 * mm, 0 * mm)
        self.tenon = Box(self.tenon_l, 8 * mm, self.tenon_w).at(-self.tenon_l / 2, 0 * mm, (100 * mm - self.tenon_w) / 2)


class QuarterRail(Rail):
    sawn = "quarter"


def _tenon(rail: Part):
    class Joined(Assembly):
        def build(self):
            self.leg = Post()
            self.rail = rail.at(34 * mm, 0 * mm, 100 * mm)
            self.j = wood.mortise_tenon(self.leg, self.rail)

        def checks(self):
            yield from wood.checks(self)

    result = build(Joined(), OAK)
    [c] = result.checks
    assert c.passed, c.message
    return c, [d.code for d in result.diagnostics if d.level == "warning"]


def test_a_glued_tenon_reports_its_movement_across_its_width():
    c, warns = _tenon(QuarterRail())
    moves = 75 * WHITE_OAK.radial * SEASON.swing  # quartersawn: its width moves radially
    assert f"its tenon moves {moves:.2g}mm across its 75mm glued width over the year (under 1mm)" in c.message
    assert c.warns is None and not warns
    c, warns = _tenon(Rail())  # flatsawn: tangentially, 1.6mm
    assert c.warns == "wood-tenon-width" and warns == ["wood-tenon-width"]
    twin = 75 * rules.GLUE_MOVE / (75 * WHITE_OAK.tangential * SEASON.swing)
    assert f"twin tenons (each under {twin:.3g}mm wide)" in c.message, c.message


def test_a_short_wide_tenon_warns_once_and_says_both():
    c, warns = _tenon(Rail(tenon_l=30 * mm))
    assert c.warns == "wood-tenon" and warns == ["wood-tenon"]
    assert "also wood-tenon-width: allow('wood-tenon', ...)" in c.message, c.message


# --- movement in the thickness, against holders that move --------------------------------------------------------


class Panel(Part):
    """A quartersawn panel, 300mm wide (y), 20mm thick (z), its grain along x."""

    grain, sawn = "x", "quarter"

    def build(self):
        self.board = Box(200 * mm, 300 * mm, 20 * mm)


class Groove(Part):
    """A rail along x, 30 x 40mm, a groove `gap` wider than the panel's 20mm, 15mm deep, in its -y face, centred."""

    grain, sawn = "x", "quarter"
    gap: Length = 0 * mm

    def build(self):
        self.block = Box(200 * mm, 30 * mm, 40 * mm)
        self.face = Datum.frame(at=(0 * mm, -15 * mm, 20 * mm), normal="-y")
        self.groove = Extrude(Sketch.rect(200 * mm, 20 * mm + self.gap).on(self.face), 15 * mm, cut=True)


class SteelGroove(Groove):
    process, material = "none", "steel"


def _panel(groove: Part):
    class Framed(Assembly):
        def build(self):
            self.panel = Panel().at(0 * mm, 0 * mm, -10 * mm)  # z from -10 to 10, its +y edge at 150
            self.rail = groove.at(0 * mm, 155 * mm, -20 * mm)  # y from 140 to 170: the panel 10mm in its groove

        def checks(self):
            yield wood.movement_ok(self.panel, held_by=[self.rail])

    [c] = build(Framed(), OAK).checks
    return c


def test_a_panel_moves_in_its_thickness():
    c = _panel(SteelGroove(gap=1 * mm))
    t = 20 * WHITE_OAK.tangential * SEASON.swing  # quartersawn: its thickness moves tangentially
    assert c.passed and f"20mm thick along z, it moves {t:.2g}mm in its thickness, about its middle" in c.message, \
        c.message
    c = _panel(SteelGroove())  # snug: it swells into the groove's walls
    swell = 10 * WHITE_OAK.tangential * (SEASON.dampest - SEASON.made)
    assert not c.passed and "runs into rail along z (in panel's thickness) as they swell" in c.message, c.message
    assert f"{swell:.2g}mm between them" in c.message, c.message


def test_a_solid_wood_holder_moves_too():
    # 0.1mm a side: past a steel rail's walls (the panel's faces move 0.15mm), within an oak rail's, whose walls move
    # apart with it about its middle
    e_p = WHITE_OAK.tangential * (SEASON.dampest - SEASON.made)
    e_r = WHITE_OAK.radial * (SEASON.dampest - SEASON.made)  # the rail's z is its width: quartersawn, radial
    assert 10 * e_p > 0.1 > 10 * e_p - 10.1 * e_r
    steel = _panel(SteelGroove(gap=0.2 * mm))
    assert not steel.passed and "in panel's thickness" in steel.message, steel.message
    oak = _panel(Groove(gap=0.2 * mm))
    assert oak.passed and "its solid-wood holders move too, each across its grain about its middle (rail)" in \
        oak.message, oak.message
    assert not _panel(Groove()).passed  # snug, the oak's walls move less than the panel's faces

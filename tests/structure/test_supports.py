"""holds() on the help's worked tower (E1 final fixes): a footed tower's tab bent by the moment that tips it (R-I1);
a part off the path held per screw group, its screws rated from its reaction (R-I2); a mechanism said with what the
model found (the after-probe's stuck point 3); a rod in a slide bore joining the path (stuck point 2, A1)."""
import sys
import types

import pytest

from aicad import M3, Assembly, Box, Datum, Holes, Insert, N, Part, build, hole, mm, xyz
from aicad.kits.mech import Rod
from aicad.profile import Profile
from aicad.kits.structure import Load, Support, holds_ok
from aicad.kits.structure.structure_help import STRUCTURE_EXAMPLE

PETG = Profile(process="fdm", material="petg")
HOLDS = '''        yield holds_ok(self.tower, self.base, loads=Load(self.tower.top, (-10 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.base.end, "fixed"), deflection=3 * mm)'''
LEVER = 80.0  # mm: the tower's top port over the joint's plane
C, SUM = 50.0, 10.0 ** 2 + 50.0 ** 2  # the far screw from the foot's toe (u -30), and the screws' Σc² about it
E, W, T = 10.0, 20.0, 6.0  # the tab: the far screw 10mm out from the column's face, the foot 20 wide, 6 thick


def _stand(name: str, src: str):
    module = types.ModuleType(name)
    exec(compile(src, f"{name}.py", "exec"), module.__dict__)
    sys.modules[name] = module
    try:
        result = build(module.Stand(), PETG)
    finally:
        del sys.modules[name]
    [held] = [c for c in result.checks if c.name.startswith("holds")]
    return held


def _pushed(push: float, printed=(0, 1, 0), holds_line=None):
    src = STRUCTURE_EXAMPLE.replace("print_direction = (0, 1, 0)", f"print_direction = {printed}")
    line = holds_line or HOLDS.replace(", deflection=3 * mm", "")
    return src.replace(HOLDS, line.replace("(-10 * N,", f"(-{push:g} * N,"))


def _figure(c, name):
    [value] = [i.value.value for i in c.inputs if i.name == name]
    return value


# --- R-I1: a tab bent by the moment that tips its tower --------------------------------------------------------------


def test_the_screws_and_the_tab_read_one_pull():
    # the screws are rated on what crosses the whole joint (its screws and its patch's bearing): the bolt group's
    # prying about the toe, not the tie's share of a least-squares split plus prying again
    # (157N at 60N). Across its layers at 60N the tab reads 7.69MPa, under PETG's short 9.4MPa: it holds (test_tabs
    # fails a tab past it)
    c = _stand("tab_screws", _pushed(60, (1, 0, 0)))
    pull = 60 * LEVER * C / SUM
    lines = [i.value for i in c.inputs if i.name == "tower–base (2 M3) (the short loads, rigid)"]
    assert any(line.startswith(f"pull-out {pull:.3g}N against") for line in lines), lines
    for bound in ("rigid", "pinned"):
        assert _figure(c, f"tower–base (2 M3) tab (the short loads, {bound})") == pytest.approx(
            6 * pull * E / (W * T ** 2), rel=0.02)
    assert c.passed, c.message


# --- R-I2: Support(<a part off the path>) --------------------------------------------------------------------------


def _on_base(kind=None, push=10):
    support = "Support(self.base)" if kind is None else f"Support(self.base, {kind!r})"
    line = (f'        yield holds_ok(self.tower, loads=Load(self.tower.top, (-10 * N, 0 * N, 0 * N), kind="short"), '
            f"supports={support})")
    return _pushed(push, holds_line=line)


def test_a_part_held_by_its_support_is_held_per_screw_group():
    # two screws in a row along x hinge only about x, which the push along x does not turn
    c = _stand("on_base", _on_base())
    assert c.passed and c.warns is None, c.message
    assert "1 parts, 0 joints, 1 support screw groups" in c.message
    # each screw's share of what holds the tower there: 10N x 80mm about the foot's toe, M·c/Σc² on the far screw
    pull = 10 * LEVER * C / SUM
    lines = [i.value for i in c.inputs if i.name == "tower–base (2 M3) support (the short loads, rigid)"]
    assert any(line.startswith(f"pull-out {pull:.3g}N against 1.17kN") for line in lines), lines
    assert any(line.startswith(f"head bearing {pull:.3g}N") for line in lines), lines


def test_a_pinned_support_is_no_mechanism_where_its_screws_hold():
    c = _stand("on_base_pinned", _on_base("pinned"))
    assert c.passed and c.code != "structure-unsolved", c.message


def test_a_support_screw_group_over_its_capacity_fails():
    # 400N at 80mm: 615N on the far screw (M·c/Σc² about the foot's toe), over the head's bearing (401N short),
    # with 200N of shear on each past friction: pull and shear together govern
    c = _stand("on_base_hard", _on_base(push=400))
    assert not c.passed
    assert "its support tower–base (2 M3) (the short loads, rigid joints): pull and shear x" in c.message, c.message
    lines = [i.value for i in c.inputs if i.name == "tower–base (2 M3) support (the short loads, rigid)"]
    assert any(line.startswith(f"head bearing {400 * LEVER * C / SUM:.3g}N") for line in lines), lines


M3_TNUT = Insert(name="M3_TNUT", bolt=M3, hole_d=5 * mm, depth=5.5 * mm)
TOES = [(x, y) for x in (-30, 30) for y in (-20, 20)]


class Toed(Part):
    """A 20mm square PETG column 60mm tall on a 70 x 50 x 6mm foot, four M3 down through its toes."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.foot = Box(70 * mm, 50 * mm, 6 * mm)
        self.column = Box(20 * mm, 20 * mm, 60 * mm).at(0 * mm, 0 * mm, 6 * mm)
        self.foot_top = Datum.offset(self.origin, 6 * mm)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x * mm, y=y * mm) for x, y in TOES]).through(self.foot_top)
        self.top_frame = Datum.frame(at=(10 * mm, 0 * mm, 66 * mm), normal="+x")
        self.port("top", self.top_frame)


class Plywood(Part):
    """A bought plywood board under z 0, a tee nut under each toe's screw."""

    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(200 * mm, 100 * mm, 8 * mm).at(0 * mm, 0 * mm, -8 * mm)
        self.top_face = Datum.offset(self.origin, 0 * mm)
        self.nuts = Holes(hole.insert(M3_TNUT), at=[xyz(x=x * mm, y=y * mm) for x, y in TOES]).through(self.top_face)


class OnBoard(Assembly):
    """The after-probe's towers: four spread screws down through the toes into tee nuts in a plywood board."""

    def build(self):
        self.board = Plywood()
        self.tower = Toed()

    def checks(self):
        yield holds_ok(self.tower, loads=Load(self.tower.top, (-20 * N, 5 * N, 0 * N), kind="short"),
                    supports=Support(self.board))


def test_four_spread_screws_into_a_board_hold_the_tower_and_say_what_is_not_rated():
    result = build(OnBoard(), PETG)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert c.passed and c.warns is None, c.message
    lines = [i.value for i in c.inputs if i.name == "tower–board (4 M3) support (the short loads, rigid)"]
    assert any("board is plywood, which has no strength data: its pull-out not rated" in x for x in lines), lines
    assert any(x.startswith("head bearing") for x in lines), lines


# --- the after-probe's stuck point 3: a mechanism said with what the model found ------------------------------------


class Bar(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)
        self.root_frame = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.tip_frame = Datum.frame(at=(50 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


class Loose(Assembly):
    """Two bars end to end, only touching: the second held by nothing across."""

    def build(self):
        self.a = Bar()
        self.b = Bar().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield holds_ok(self.a, self.b, loads=Load(self.b.tip, (0 * N, 5 * N, 0 * N), kind="short"),
                    supports=Support(self.a.root, "fixed"))


def test_a_mechanism_says_what_the_model_found_and_the_fix():
    result = build(Loose(), PETG)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert not c.passed and c.code == "structure-unsolved"
    for words in ("b is free to move along y", "the path's members: a (along x), b (along x)",
                  "joints: none", "contacts: a–b", "supports: Support(loose.a.root, 'fixed') on a",
                  "screw b to a (holes that line up: screw_fits(..., load=) rates them), or a joint()"):
        assert words in c.message, (words, c.message)


class Swung(Assembly):
    """A bar held at one end by a ball (a pinned port), pushed across at its tip: it turns about its root."""

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 5 * N, 0 * N), kind="short"),
                    supports=Support(self.bar.root, "pinned"))


def test_a_free_turn_is_said_as_a_turn():
    result = build(Swung(), PETG)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert not c.passed and "bar is free to turn about z" in c.message, c.message


# --- a rod in a slide bore joins the path (the after-probe's stuck point 2; A1: a sliding joint) ---------------------


class Block(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 30 * mm)
        self.side = Datum.frame(at=(-15 * mm, 0 * mm, 15 * mm), normal="-x")
        self.bore = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=0 * mm, z=15 * mm)]).through(self.side)


class Slid(Assembly):
    def build(self):
        self.block = Block()
        self.rod = Rod(8 * mm, length=100 * mm).at(-40 * mm, 0 * mm, 15 * mm, axis="+x")

    def checks(self):
        yield holds_ok(self.block, self.rod)


def test_a_rod_in_a_slide_bore_joins_the_path():
    # A1 (spec §5): the sliding fit is a sliding joint, so the path is connected; nothing holding it is said instead
    result = build(Slid(), PETG)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert not c.passed and c.code == "bad-load"
    assert "not connected" not in c.message and "nothing holds this path against the weight" in c.message, c.message


# --- a long screw down through a tower's own body: a joint (the after-probe's bed bridge, there M3x50) ---------------


class Column(Part):
    """A 20 x 40 x 27.5mm PETG block, two M3 counterbored from its top down through it all."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 40 * mm, 27.5 * mm)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=0 * mm, y=y * mm) for y in (-12, 12)]
                            ).through(self.body.top)
        self.top_frame = Datum.frame(at=(10 * mm, 0 * mm, 27.5 * mm), normal="+x")
        self.port("top", self.top_frame)


class Plinth(Part):
    """A PETG plate under z 0, an insert under each of the column's screws; held at its side."""

    process = "fdm"
    material = "petg"

    def build(self):
        from aicad import M3_HEATSET

        self.plate = Box(80 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.ins = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=y * mm) for y in (-12, 12)]).through(
            self.plate.top)
        self.side_frame = Datum.frame(at=(-40 * mm, 0 * mm, -5 * mm), normal="-x")
        self.port("side", self.side_frame)


class Through(Assembly):
    def build(self):
        self.column = Column()
        self.plinth = Plinth()

    def checks(self):
        from aicad import screw_fits

        yield screw_fits(M3, 30 * mm, through=self.column.screws, into=self.plinth.ins)
        yield holds_ok(self.column, self.plinth, loads=Load(self.column.top, (-5 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.plinth.side, "fixed"))


def test_a_screw_counterbored_down_a_tall_part_is_a_joint():
    # 27.5mm of column and an insert's 4.7mm of thread are past the longest stock screw (ISO 4762 lists M3 to 30mm)
    # from its top, but its head bears on the counterbore's floor: the M3x30 that screw_fits passes is a joint
    result = build(Through(), PETG)
    fits, held = (next(c for c in result.checks if c.name.startswith(k)) for k in ("screw_fits", "holds"))
    assert fits.passed, fits.message
    assert held.passed and "2 parts, 1 joints" in held.message, held.message

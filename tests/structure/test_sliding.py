"""The sliding joint in holds (A1 spec §5, §9.2): a carriage on two rods, in slide bores or on LM8UU, carries its
weight through the rods to the end blocks and the base; a sliding joint holds force and moment across its rod and
nothing along it; an LM8UU is rated against its catalogue load, a printed bore by its bearing."""
from functools import cache

import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, N, Part, Pose, build, hole, mm, xyz
from aicad.kits.structure import Load
from aicad.kits.mech import LinearBearing, Rod
from aicad.profile import Profile
from aicad.kits.structure import Support, holds_ok

PETG = Profile(process="fdm", material="petg")


class Base(Part):
    def build(self):
        self.plate = Box(240 * mm, 60 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -6 * mm), normal="-z")
        self.port("sole", self.under)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=[xyz(x=x, y=y) for x in (-105 * mm, 105 * mm) for y in (-20 * mm, 20 * mm)]
                            ).through(self.under)


class End(Part):
    fit = "press"

    def build(self):
        self.block = Box(16 * mm, 60 * mm, 40 * mm)
        self.side = Datum.frame(at=(-8 * mm, 0 * mm, 0 * mm), normal="-x")
        self.front = Holes(hole.bore(8 * mm, fit=self.fit), at=[xyz(y=-15 * mm, z=25 * mm)]).through(self.side)
        self.back = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=15 * mm, z=25 * mm)]).through(self.side)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, y=y) for y in (-20 * mm, 20 * mm)]
                             ).through(self.block.bottom)


class Floating(End):
    fit = "slide"


class SlidCarriage(Part):
    def build(self):
        self.body = Box(40 * mm, 50 * mm, 20 * mm).at(0 * mm, 0 * mm, 15 * mm)
        self.side = Datum.frame(at=(-20 * mm, 0 * mm, 0 * mm), normal="-x")
        self.bores = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=y, z=25 * mm) for y in (-15 * mm, 15 * mm)]
                           ).through(self.side)
        self.top_block = Box(40 * mm, 50 * mm, 30 * mm).at(0 * mm, 0 * mm, 35 * mm)  # a heavy top
        self.port("top", self.top_block.top)


class BearingCarriage(Part):
    fit = "press"

    def build(self):
        self.body = Box(40 * mm, 50 * mm, 24 * mm).at(0 * mm, 0 * mm, 13 * mm)
        self.side = Datum.frame(at=(-20 * mm, 0 * mm, 0 * mm), normal="-x")
        self.pockets = Holes(hole.bore(15 * mm, fit=self.fit), at=[xyz(y=y, z=25 * mm) for y in (-15 * mm, 15 * mm)]
                             ).through(self.side)
        self.top_block = Box(40 * mm, 50 * mm, 30 * mm).at(0 * mm, 0 * mm, 37 * mm)
        self.port("top", self.top_block.top)


class SnugCarriage(BearingCarriage):  # its LM8UU in snug pockets (+0.25mm): held in them, as pressed
    fit = "snug"


class TwoWalls(Part):
    """Two 6mm walls 40mm apart, each bored for both rods (a printed carriage's two bosses a rod), a top over them,
    and a pen's port 18mm off centre."""

    def build(self):
        self.top_block = Box(46 * mm, 50 * mm, 30 * mm).at(0 * mm, 0 * mm, 35 * mm)
        self.wall_l = Box(6 * mm, 50 * mm, 20 * mm).at(-20 * mm, 0 * mm, 15 * mm)
        self.wall_r = Box(6 * mm, 50 * mm, 20 * mm).at(20 * mm, 0 * mm, 15 * mm)
        for name, x in (("l", -23 * mm), ("r", 17 * mm)):
            side = Datum.frame(at=(x, 0 * mm, 0 * mm), normal="-x")
            setattr(self, f"side_{name}", side)
            setattr(self, f"bores_{name}", Holes(hole.bore(8 * mm, fit="slide"), at=[
                xyz(y=y, z=25 * mm) for y in (-15 * mm, 15 * mm)]).through(side))
        self.pen_at = Datum.frame(at=(18 * mm, 0 * mm, 50 * mm), normal="+z")
        self.port("pen", self.pen_at)
        self.port("top", self.top_block.top)


class Axis(Assembly):
    """A carriage on two 8mm rods between two end blocks screwed to a base: the front rod pressed in the left block,
    the rest in slide bores (the guide-rods rule); the carriage in slide bores of its own, or (`bearings_too`) on two
    LM8UU pressed in it, one on each rod; its weight held where the base is."""

    bearings_too = False
    load = None  # a short push down on the carriage's top, N
    push = None  # a short push (x, y, z) on the carriage's `at` port, N
    at = "top"
    spec = "LM8UU"
    carriage_cls = None  # another carriage
    route = ("carriage", "rods", "left", "right", "base")  # the holds path
    held = True  # held at the base's sole; False: the default supports

    def build(self):
        self.base = Base()
        self.left = End().at(-105 * mm, 0 * mm, 0 * mm)
        self.right = Floating().at(105 * mm, 0 * mm, 0 * mm)
        self.rods = Rod(8 * mm, length=226 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-113 * mm, y, 25 * mm) for y in (-15 * mm, 15 * mm)])
        if self.bearings_too:
            self.carriage = (self.carriage_cls or BearingCarriage)()
            self.bearings = LinearBearing(self.spec).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(-12 * mm, y, 25 * mm) for y in (-15 * mm, 15 * mm)])
        else:
            self.carriage = (self.carriage_cls or SlidCarriage)()

    def checks(self):
        push = self.push if self.push is not None else None if self.load is None else (0, 0, -self.load)
        loads = "weight" if push is None else Load(getattr(self.carriage, self.at), tuple(v * N for v in push),
                                                   kind="short")
        yield holds_ok(*(getattr(self, p) for p in self.route), loads=loads,
                    supports=Support(self.base.sole, "fixed") if self.held else None)


class Bearings(Axis):
    bearings_too = True


def _holds(cls, **attrs):
    return _built(cls, tuple(sorted(attrs.items())))


@cache  # one build a variant for the whole module (the Task 8 review's minor 8)
def _built(cls, attrs):
    [c] = [c for c in build(type(cls.__name__, (cls,), dict(attrs))(), PETG).checks if c.name.startswith("holds")]
    return c


@pytest.mark.parametrize("cls, rides", [(Axis, "carriage–rods[0] sliding (the weight, rigid)"),
                                        (Bearings, "carriage–rods[0] sliding on bearings[0] (the weight, rigid)")])
def test_the_carriages_weight_reaches_the_end_blocks_and_the_base(cls, rides):
    c = _holds(cls)
    assert c.passed and "5 sliding joints" in c.message, c.message
    assert "not connected" not in c.message
    names = [i.name for i in c.inputs]
    assert rides in names, names
    for block in ("left", "right"):  # each end block's two screws into the base carry part of it
        assert any(n.startswith(f"base–{block} (2 M3) (the weight, rigid)") for n in names), names


def test_an_lm8uu_is_rated_against_its_catalogue_load():
    ok = _holds(Bearings)
    [line] = [i for i in ok.inputs if i.name == "carriage–rods[0] sliding on bearings[0] (the weight, rigid)"]
    assert "against an LM8UU's dynamic load rating 265N (THK" in line.source
    over = _holds(Bearings, load=1200)
    assert not over.passed and "over an LM8UU's dynamic load rating 265N (THK linear bushing catalogue 388E" in over.message, over.message


def test_a_printed_bore_is_rated_by_its_bearing():
    ok = _holds(Axis)
    [line] = [i for i in ok.inputs if i.name == "carriage–rods[0] sliding (the weight, rigid)"]
    assert "against its bore's bearing" in line.source and "on 8 x 40mm, / SF 4" in line.source, line.source


# --- the A1 batch's F2 (the Task 8 review's I1, I2 and minors) --------------------------------------------------------


@pytest.mark.parametrize("cls", [Axis, Bearings])
@pytest.mark.parametrize("route", [("carriage", "rods"), ("carriage", "rods", "left", "right")])
def test_a_push_along_the_rods_is_not_held_by_the_default_supports(cls, route):
    """I1: with no supports given, the parts off the path that join it hold it: an LM8UU riding a path rod is the
    sliding joint itself, not a support, and an end block's slide bore holds its rod across it only."""
    c = _holds(cls, push=(10, 0, 0), route=route, held=False)
    assert not c.passed and c.code == "structure-unsolved", c.message
    assert "carriage is free to move along x" in c.message, c.message


@pytest.mark.parametrize("cls", [Axis, Bearings])
def test_a_push_across_the_rods_is_held(cls):
    held = _holds(cls, push=(0, 10, 0))
    by_default = _holds(cls, push=(0, 10, 0), route=("carriage", "rods", "left", "right"), held=False)  # by the base
    for c in (held, by_default):
        assert c.passed and "free to move" not in c.message, c.message


@pytest.mark.parametrize("cls", [Axis, Bearings])
def test_a_push_along_the_rods_names_the_drive_not_a_screw(cls):
    """Minor 2: a carriage free along its rods is the axis' motion: the fix is its drive, not screwing it to them."""
    c = _holds(cls, push=(10, 0, 0))
    assert not c.passed and c.code == "structure-unsolved", c.message
    assert "carriage slides along x on its sliding joints" in c.message, c.message
    assert "screw carriage to" not in c.message and "Support(self.bearings" not in c.message, c.message
    assert "joints: none;" in c.message or "joints: base–left (2 M3), base–right (2 M3);" in c.message, c.message


def test_each_bore_on_a_rod_is_a_sliding_joint_of_its_own():
    """I2: two walls bored for each rod are two sliding joints a rod (a couple), each rated on its own wall."""
    c = _holds(Axis, carriage_cls=TwoWalls, push=(0, 0, -20), at="pen")
    assert "7 sliding joints" in c.message, c.message
    assert "free to turn about y" not in c.message, c.message
    bores = [i.source for i in c.inputs if i.name.startswith("carriage–rods[0] sliding")]
    assert bores and all("on 8 x 6mm" in b for b in bores), bores


def test_the_moment_across_a_sliding_joint_is_rated():
    """Minor 1: a load off the carriage's middle is carried across its bores as a moment too, rated as their edge
    pressure (6M/L on the bore's length, a linear pressure along it)."""
    c = _holds(Axis, push=(0, 0, -100), at="top")
    [line] = [i for i in c.inputs if i.name == "carriage–rods[0] sliding (the short loads, rigid)"]
    assert "|F| + 6|M|/L" in line.source, line.source
    lm = _holds(Bearings, push=(0, 0, -100))
    [line] = [i for i in lm.inputs if i.name == "carriage–rods[0] sliding on bearings[0] (the short loads, rigid)"]
    assert "|F| + 6|M|/L" in line.source and "LM8UU's dynamic load rating 265N (THK" in line.source, line.source


def test_an_overloaded_bearing_fails_once():
    """Minor 10: one line a bearing, at its worse bound, not one a bound."""
    over = _holds(Bearings, load=1200)
    assert over.message.count("over an LM8UU's dynamic load rating") == 2, over.message


def test_an_lm8uu_in_a_snug_pocket_is_held_by_it():
    """Minor 5: a snug pocket (+0.25mm) is a sliding fit to the solver, but it holds its bearing as a press does."""
    c = _holds(Bearings, carriage_cls=SnugCarriage)
    assert c.passed and "5 sliding joints" in c.message and "not connected" not in c.message, c.message


def test_another_bearing_carries_its_load_with_its_capacity_unknown():
    """Minor 7: a linear bearing aicad has no rating for (an LM8LUU) is said, not rated."""
    c = _holds(Bearings, spec="LM8LUU")
    assert c.passed, c.message
    assert "by bearings[0], a LM8LUU" in c.message and "capacity unknown" in c.message, c.message


def test_a_pressed_rod_touches_and_a_floating_one_slides():
    """Minor 7: the press fit and the slide fit told apart by their radial gap (TOUCH 0.1mm, SLIDE 0.5mm)."""
    from aicad.kernel.connections import graph
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.units import view

    from aicad.profile import using

    with using(PETG):  # printed: the fits' FDM allowances
        g = graph(view(evaluate(Axis().record())))
    pressed, floating, back = g.link("left", "rods[0]"), g.link("right", "rods[0]"), g.link("left", "rods[1]")
    assert pressed.touch is not None and not pressed.slides
    assert floating.touch is None and [s.d for s in floating.slides] == [pytest.approx(8.0)]
    assert back.touch is None and len(back.slides) == 1


def test_a_bearings_joint_is_kept_where_its_holder_already_joins_the_rod():
    """Minor 6: a carriage that touches its rod some other way (a stray contact, a slide bore of its own) keeps its
    bearing's sliding joint too."""
    from types import SimpleNamespace

    from aicad.kernel.connections import Link, Slid
    from aicad.kits.structure.kernel.structure_measured import _through_bearings
    from aicad.kits.mech import LinearBearing

    ride = Slid("bearing", "rod", (0, 0, 0), (1, 0, 0), 24.0, 8.0, "bearing", "LM8UU")
    bore = Slid("carriage", "rod", (30, 0, 0), (1, 0, 0), 10.0, 8.0)
    links = {("bearing", "carriage"): Link([], [], SimpleNamespace(point=(0, 0, 0)), None),
             ("bearing", "rod"): Link([], [], None, None, [ride]),
             ("carriage", "rod"): Link([], [], None, None, [bore])}
    g = SimpleNamespace(kids={"bearing": SimpleNamespace(part=LinearBearing.__new__(LinearBearing)),
                              "carriage": SimpleNamespace(part=None), "rod": SimpleNamespace(part=None)},
                        link=lambda a, b: links.get(tuple(sorted((a, b))), Link([], [], None, None)))
    path = ["carriage", "rod"]
    got = _through_bearings(g, path, {("carriage", "rod"): links[("carriage", "rod")]})
    assert [s.bearing for s in got[("carriage", "rod")].slides] == ["", "bearing"]
    assert links[("carriage", "rod")].slides == [bore]  # the graph's own link is left as it was

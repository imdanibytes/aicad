"""The sliding joint in holds (A1 spec §5, §9.2): a carriage on two rods, in slide bores or on LM8UU, carries its
weight through the rods to the end blocks and the base; a sliding joint holds force and moment across its rod and
nothing along it; an LM8UU is rated against its catalogue load, a printed bore by its bearing."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, Load, N, Part, Pose, build, hole, mm, xyz
from aicad.parts import LinearBearing, Rod
from aicad.profile import Profile
from aicad.structure import Support, holds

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
    def build(self):
        self.body = Box(40 * mm, 50 * mm, 24 * mm).at(0 * mm, 0 * mm, 13 * mm)
        self.side = Datum.frame(at=(-20 * mm, 0 * mm, 0 * mm), normal="-x")
        self.pockets = Holes(hole.bore(15 * mm, fit="press"), at=[xyz(y=y, z=25 * mm) for y in (-15 * mm, 15 * mm)]
                             ).through(self.side)
        self.top_block = Box(40 * mm, 50 * mm, 30 * mm).at(0 * mm, 0 * mm, 37 * mm)
        self.port("top", self.top_block.top)


class Axis(Assembly):
    """A carriage on two 8mm rods between two end blocks screwed to a base: the front rod pressed in the left block,
    the rest in slide bores (the guide-rods rule); the carriage in slide bores of its own, or (`bearings_too`) on two
    LM8UU pressed in it, one on each rod; its weight held where the base is."""

    bearings_too = False
    load = None  # a short push down on the carriage's top, N

    def build(self):
        self.base = Base()
        self.left = End().at(-105 * mm, 0 * mm, 0 * mm)
        self.right = Floating().at(105 * mm, 0 * mm, 0 * mm)
        self.rods = Rod(8 * mm, length=226 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
            [Pose(-113 * mm, y, 25 * mm) for y in (-15 * mm, 15 * mm)])
        if self.bearings_too:
            self.carriage = BearingCarriage()
            self.bearings = LinearBearing("LM8UU").at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(-12 * mm, y, 25 * mm) for y in (-15 * mm, 15 * mm)])
        else:
            self.carriage = SlidCarriage()

    def checks(self):
        loads = "weight" if self.load is None else Load(self.carriage.top, (0 * N, 0 * N, -self.load * N),
                                                         kind="short")
        yield holds(self.carriage, self.rods, self.left, self.right, self.base, loads=loads,
                    supports=Support(self.base.sole, "fixed"))


class Bearings(Axis):
    bearings_too = True


def _holds(cls, **attrs):
    [c] = [c for c in build(type(cls.__name__, (cls,), attrs)(), PETG).checks if c.name.startswith("holds")]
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
    assert not over.passed and "over an LM8UU's dynamic load rating 265N (THK)" in over.message, over.message


def test_a_printed_bore_is_rated_by_its_bearing():
    ok = _holds(Axis)
    [line] = [i for i in ok.inputs if i.name == "carriage–rods[0] sliding (the weight, rigid)"]
    assert "against its bore's bearing" in line.source and "on 8 x 40mm, / SF 4" in line.source, line.source

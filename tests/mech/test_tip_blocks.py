"""R2 fix D2 (fix-D-rereview m2): `tip_ok`'s block rule reads a part's mean slab with its bores filled (`kernel.tip.
_stubby`, `_bored`): a bore is no thinness, so a stubby nut block with a Ø20 bore (the spec's "nut's boss" kind of
block) stays a rigid block on the loop and is never sliced across its bore; a drilled plate's holes leave it its
thickness, a plate still."""
from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, N, Part, build, hole, mm, xyz
from aicad.structure.kernel import stiffness_measured as tip
from aicad.structure.kernel import stiffness_loops
from aicad.kits import cnc, mech
from aicad.profile import Profile

CORNERS = [xyz(x=x, y=y) for x in (-11 * mm, 11 * mm) for y in (-11 * mm, 11 * mm)]


class NutBlock(Part):
    """30 x 30 x 40, a Ø20 bore down its 40 (a lead screw's nut block), four inserts in its foot, a pen's port on
    top. Hollow, its mean slab is 19.5mm: under half its 40."""

    bore_d = 20

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 40 * mm)
        if self.bore_d:
            self.bore = Holes(hole.bore(self.bore_d * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]
                              ).through(self.block.top)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=CORNERS).through(self.block.bottom)
        self.pen_at = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal="+z")
        self.port("pen", self.pen_at)


class Solid(NutBlock):
    bore_d = 0


class Drilled(Part):
    """A 150 x 160 x 12 plate drilled with 24 Ø10 holes: a plate."""

    def build(self):
        self.plate = Box(150 * mm, 160 * mm, 12 * mm)
        self.holes = Holes(hole.bore(10 * mm, fit="slide"), at=[xyz(x=x * mm, y=y * mm) for x in (-60, -20, 20, 60)
                                                                  for y in (-65, -39, -13, 13, 39, 65)]
                           ).through(self.plate.top)


class Base(Part):
    def build(self):
        self.plate = Box(80 * mm, 60 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -6 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M3, seat="counterbore"), at=CORNERS).through(self.under)


class OnBase(Assembly):
    block_cls = NutBlock

    def build(self):
        self.base = Base()
        self.nut = self.block_cls()

    def checks(self):
        yield cnc.tip_ok(self.nut.pen, self.base, load=30 * N, within=0.1 * mm)


class Parts(Assembly):
    def build(self):
        self.bored = NutBlock().at(0 * mm, 0 * mm, 0 * mm)
        self.solid = Solid().at(100 * mm, 0 * mm, 0 * mm)
        self.drilled = Drilled().at(300 * mm, 0 * mm, 0 * mm)


PROFILE = Profile(process="fdm", material="petg")


def test_a_bored_nut_block_is_a_block_and_a_drilled_plate_a_plate():
    kids = build(Parts(), PROFILE).built.children
    assert stiffness_loops._bored(kids["bored"].local_body.shape) > 0.99 * 3.14159 * 10 ** 2 * 40
    assert stiffness_loops._stubby(kids["bored"]) and stiffness_loops._stubby(kids["solid"])
    assert not stiffness_loops._stubby(kids["drilled"])


def test_a_bored_nut_block_on_the_loop_stays_a_rigid_block():
    """Sliced, its slices across the bore were holed rings; as a block its give is not priced, and the record says
    so."""
    [c] = [c for c in build(OnBase(), PROFILE).checks if c.name.startswith("tip_ok")]
    rigid = next(i.value for i in c.inputs if i.name == "rigid")
    assert "nut (a block, its give not priced)" in rigid, (rigid, c.message)
    assert "nut: " not in str([i.name for i in c.inputs if i.name.startswith("along x: ")]), c.message

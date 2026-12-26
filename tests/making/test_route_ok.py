"""`making.route_ok` on small parts: a route that works, and routes each wrong in one known way."""
import pytest

from aicad import M5, Assembly, Box, Cylinder, Datum, Draft, Extrude, Fillet, Holes, N, Part, Revolve, Sketch, W, build, deg, hole, kN, mm
from aicad.kits import making, thermal
from aicad.kits.making.kernel.carried_out import Run
from aicad.kits.making.kernel.piece import Workpiece
from aicad.profile import Profile

HOLDER = ((40 * mm, 60 * mm),)
SLIM = ((14 * mm, 60 * mm),)
FACE = making.mill("30mm face mill", d=30 * mm, flute=8 * mm, out=50 * mm, holder=HOLDER, force=200 * N)
END = making.mill("8mm end mill", d=8 * mm, flute=20 * mm, out=30 * mm, holder=HOLDER, force=100 * N)
DRILL = making.twist_drill("4.2mm drill", d=4.2 * mm, flute=30 * mm, out=40 * mm, holder=SLIM, force=200 * N)
TAP = making.tap("M5 tap", d=5 * mm, flute=15 * mm, out=40 * mm, holder=SLIM, force=50 * N)


class Tray(Part):
    """A 60 x 40 x 20mm plate with a bore 22mm across and 14mm deep and a tapped hole beside it."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.bore = Holes(22 * mm, 14 * mm, at=[(-10 * mm, 0 * mm)]).through(self.body.top)
        self.screw = Holes(hole.tapped(M5, thread_length=8 * mm), 11 * mm, at=[(20 * mm, 0 * mm)]).through(self.body.top)


def vise(p, **kw):
    given = dict(rest=p.body.bottom, width=50 * mm, grip=8 * mm, height=40 * mm, force=5 * kN, friction=0.2)
    return making.vise(p.body.front, p.body.back, **(given | kw))


def checked(part, *setups, blank=None, fine=1 * mm, level="medium"):
    """The route checks of `part`: `{name: its result}`."""
    class Routed(part):
        def checks(self):
            yield from making.route_ok(self, making.route(blank or making.block(above=2 * mm),
                                                          *(s(self) for s in setups), fine=fine))

    return {c.name: c for c in build(Routed(), level=level).checks}


def op(tools=(FACE, END, DRILL, TAP), up="+z", hold=vise, name="op10", **kw):
    return lambda p: making.setup(name, up=up, tools=tools, hold=hold(p), **kw)


def test_a_route_that_works():
    got = checked(Tray, op())
    assert [c.status for c in got.values()] == ["pass", "pass"], got


SHORT = making.mill("8mm end mill", d=8 * mm, flute=9 * mm, out=9 * mm, holder=HOLDER, force=100 * N)
FAT = making.mill("25mm end mill", d=25 * mm, flute=20 * mm, out=30 * mm, holder=HOLDER, force=100 * N)
STUBBY = making.twist_drill("4.2mm drill", d=4.2 * mm, flute=8 * mm, out=40 * mm, holder=SLIM, force=200 * N)
CLOSE = making.twist_drill("4.2mm drill", d=4.2 * mm, flute=12 * mm, out=12 * mm, holder=HOLDER, force=200 * N)
OTHER = making.twist_drill("5mm drill", d=5 * mm, flute=30 * mm, out=40 * mm, holder=SLIM, force=200 * N)


@pytest.mark.parametrize("tools, says", [
    ((FACE, SHORT, DRILL, TAP), "holder meets the part"),
    ((FACE, FAT, DRILL, TAP), "doesn't fit there"),
    ((END, STUBBY, TAP), "8mm of flutes for a hole 11mm deep"),
    ((END, OTHER, TAP), "no setup has a Ø4.2mm drill along its axis"),
    ((END, DRILL), "no setup has a Ø5mm tap along its axis"),
    ((END, TAP, DRILL), "before its hole is drilled"),
])
def test_a_tool_that_cannot_make_it(tools, says):
    c = checked(Tray, op(tools))["every face is made"]
    assert (c.status, c.code) == ("fail", "route-not-made") and says in c.message, c.message


def test_a_jaw_in_the_way_of_the_cutter():
    c = checked(Tray, op(hold=lambda p: vise(p, grip=21 * mm)))["every face is made"]
    assert c.status == "fail" and "body.top" in c.message, c.message


def test_a_face_only_another_setup_can_see():
    c = checked(Tray, op(), blank=making.block(above=2 * mm, below=2 * mm))["every face is made"]
    assert c.status == "fail" and "body.bottom" in c.message, c.message


def test_a_face_no_setup_is_there_to_make():
    got = checked(Tray, lambda p: making.setup("op10", up="+z", tools=(FACE, END, DRILL, TAP), hold=vise(p),
                                               makes=(p.body.top, p.bore)))["every face is made"]
    assert got.status == "fail" and "screw isn't drilled" in got.message and "bore" not in got.message, got.message


def test_a_clamp_that_slips():
    c = checked(Tray, op(hold=lambda p: vise(p, force=0.2 * kN)))["op10 holds the part"]
    assert (c.status, c.code) == ("fail", "route-not-held") and "x the clamp force" in c.message, c.message


@pytest.mark.parametrize("lean, wide, friction, says", [
    (3, "top", 0.2, None),  # a casting's draft: the jaws close on it
    (3, "top", 0.02, "can't balance this push at any force"),  # wider at the top and hardly any friction: the jaws squeeze it up and out
    (3, "bottom", 0.02, "x the clamp force"),  # narrower at the top, it is pressed down, but the cut still slides it along
    (9, "bottom", 0.2, "doesn't stand upright"),
])
def test_jaws_on_a_castings_drafted_sides(lean, wide, friction, says):
    class Drafted(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(60 * mm, 40 * mm, 20 * mm)
            self.taper = Draft([self.body.front, self.body.back], (-lean if wide == "top" else lean) * deg,
                               neutral=self.body.bottom)

    c = checked(Drafted, op(tools=FACE, hold=lambda p: vise(p, friction=friction)))["op10 holds the part"]
    assert c.status == ("fail" if says else "pass") and (says or "") in c.message, c.message


def test_jaws_on_faces_that_are_not_opposite():
    held = checked(Tray, op(hold=lambda p: making.vise(
        p.body.front, p.body.left, rest=p.body.bottom, width=30 * mm, grip=8 * mm, force=5 * kN, friction=0.2)))
    c = held["op10 holds the part"]
    assert c.status == "fail" and "parallel" in c.message, c.message


class Fin(Part):
    """A wall 30mm tall standing on a plate."""

    process = "cnc"
    material = "aluminium_6061"
    thick = 1.5

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 10 * mm)
        self.fin = Box(60 * mm, self.thick * mm, 30 * mm).on(self.body.top)


class ThickFin(Fin):
    thick = 12.0


@pytest.mark.parametrize("part, status", [(Fin, "fail"), (ThickFin, "pass")])
def test_a_thin_wall_gives_under_the_cut(part, status):
    long = making.mill("16mm end mill", d=16 * mm, flute=40 * mm, out=45 * mm, holder=HOLDER, force=200 * N)
    c = checked(part, op((FACE, long), gives=0.05 * mm), level="heavy")["op10 is stiff enough"]
    assert c.status == status, c.message
    if status == "fail":
        assert c.code == "route-gives" and "leave more stock behind it" in c.message, c.message


class PlasticFin(ThickFin):
    material = "abs"  # a metal's modulus is the same hot or cold in aicad's data; a plastic's falls


def test_a_part_is_cut_cold_however_hot_it_runs():
    """The design works out that the fin runs hot; its setup reads it at the shop's temperature."""
    long = making.mill("16mm end mill", d=16 * mm, flute=40 * mm, out=45 * mm, holder=HOLDER, force=200 * N)
    ways = {}
    for watts in (0.1, 20):
        class Machine(Assembly):
            def build(self):
                self.fin = PlasticFin()

            def checks(self):
                yield thermal.source(self.fin, watts * W)
                yield thermal.network(ambient=20)
                yield from making.route_ok(self.fin, making.route(making.block(above=2 * mm), op(
                    (FACE, long), gives=0.5 * mm)(self.fin), fine=1 * mm))

        ways[watts] = {c.name: c for c in build(Machine(), level="heavy").checks}["op10 is stiff enough"]
    assert ways[20].status == "pass" and ways[20].message == ways[0.1].message, ways


class Cover(Part):
    """A cast plate with its top machined."""

    process = "cast"
    material = "aluminium_a356"

    stock = {"allowance": 3 * mm, "varies": 1 * mm}

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.machined(self.body.top, **self.stock)


def test_a_casting_is_cut_from_what_its_part_says_stands_on_it():
    got = checked(Cover, op((FACE,)), blank=making.as_formed())["every face is made"]
    assert got.status == "pass", got.message


@pytest.mark.parametrize("stock", [{}, {"allowance": 3 * mm}])
def test_a_casting_that_does_not_say_how_far_out_its_faces_may_be(stock):
    got = checked(type("Cover", (Cover,), {"stock": stock}), op((FACE,)), blank=making.as_formed())["every face is made"]
    assert got.status == "fail" and "body.top before it is cut isn't said" in got.message, got.message


class Shelf(Part):
    """A casting whose two heights are cut, one of them twice."""

    process = "cast"
    material = "aluminium_a356"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.rib = Box(20 * mm, 40 * mm, 10 * mm).at(20 * mm, 0 * mm, 20 * mm)
        self.machined(self.body.top, allowance=1 * mm, varies=0.5 * mm)
        self.machined(self.rib.top, step="roughed", allowance=5 * mm, varies=2 * mm)
        self.machined(self.rib.top, step="finished", allowance=1 * mm)


def ran(part, *setups) -> Run:
    """The route's run on `part` as formed."""
    node = build(part(), checks=False).built
    return Run(Workpiece(node, Profile()), making.route(making.as_formed(), *(s(node.part) for s in setups), fine=1 * mm),
               Profile())


def test_each_face_stands_proud_by_its_own_steps_stock():
    run = ran(Shelf, op((FACE,)))
    assert {run.piece.name(i): mm for i, mm in run.stock.proud.items()} == {"body.top": 1.5, "rib.top": 8.0}
    assert run.box[1][2] == pytest.approx(38)  # 30 + 5 + 1, and 2 more where the foundry leaves it high


class Cored(Part):
    """Three holes in a casting: one drilled, one left as its core made it, one cored under size and bored."""

    process = "cast"
    material = "aluminium_a356"

    def build(self):
        self.body = Box(90 * mm, 40 * mm, 20 * mm)
        self.drilled, self.core, self.bored = (Holes(16 * mm, at=[(x * mm, 0 * mm)]).through(self.body.top) for x in (-30, 0, 30))
        self.cored(self.core, self.bored)
        self.machined(self.bored, allowance=3 * mm, varies=1 * mm)


def test_a_core_leaves_its_hole_open():
    run = ran(Cored, op((END,)))
    names = {run.piece.name(i).split(".")[0] for i in run.needed}
    assert names == {"drilled", "bored"} and {b.name.split("[")[0] for b in run.bores} == {"drilled"}
    solid = [run.within(run.raw, (x, 0, 10)) for x in (-30, 0, 30)]
    assert solid == [True, False, False] and run.within(run.raw, (30 + 6, 0, 10)) and not run.within(run.raw, (30 + 2, 0, 10))


def test_a_route_does_not_answer_for_a_step_on_another_machine():
    class Turned(Cover):
        def build(self):
            super().build()
            self.boss = Cylinder(8 * mm, 10 * mm).on(self.body.top)
            self.machined(self.boss.side, by="turn", allowance=2 * mm)

    [c] = [c for c in checked(Turned, op((FACE,)), blank=making.as_formed()).values() if c.status != "pass"]
    assert c.code == "bad-route" and "'turn' is done by turn" in c.message, c.message


class Slot(Part):
    """A slot as wide as the cutter that makes it."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.slot = Extrude(Sketch.rect(60 * mm, 8 * mm).on(self.body.top), 6 * mm, cut=True)


def test_a_slot_of_the_cutters_own_width_is_not_decided():
    """It can be cut, and the maps can't tell: said so, never passed in silence."""
    c = checked(Slot, op((FACE, END)))["every face is made"]
    assert c.status == "fail" and "too close to tell" in c.message, c.message


class Pocketed(Part):
    """A pocket 36 x 24 x 12mm with its upright corners rounded."""

    process = "cnc"
    material = "aluminium_6061"
    r = 0.0

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.pocket = Extrude(Sketch.rect(36 * mm, 24 * mm).on(self.body.top), 12 * mm, cut=True)
        side = self.pocket.side
        for i, (u, v) in enumerate([("+u", "+v"), ("+v", "-u"), ("-u", "-v"), ("-v", "+u")] if self.r else ()):
            setattr(self, f"round{i}", Fillet(self.r * mm, edges_between=(side[u], side[v])))


BULL = making.mill("8mm bull nose", d=8 * mm, flute=20 * mm, out=30 * mm, holder=HOLDER, force=100 * N, corner=2 * mm)


@pytest.mark.parametrize("r, tool, says", [
    (0.0, END, "leaves r4mm there, and no turning cutter leaves it sharp"),
    (3.0, END, "leaves r4mm there, so a cutter that leaves r3mm or less"),
    (4.0, END, None),
    (5.0, END, None),
    (5.0, BULL, "leaves r2mm there, so a cutter that leaves r0mm or less"),
])
def test_the_corners_a_cutter_rounds_are_read_exactly(r, tool, says):
    """At a spacing far too coarse to see a corner's radius in the maps."""
    part = type("Pocketed", (Pocketed,), {"r": r})
    c = checked(part, op((FACE, tool)), fine=(0.5 if tool is BULL else 1) * mm)["every face is made"]
    assert c.status == ("fail" if says else "pass"), c.message
    assert says is None or says in c.message, c.message


def test_a_lighter_tool_listed_later_does_not_excuse_the_one_that_cut_the_face():
    heavy = making.mill("16mm end mill", d=16 * mm, flute=40 * mm, out=45 * mm, holder=HOLDER, force=200 * N)
    light = making.mill("12mm end mill", d=12 * mm, flute=40 * mm, out=45 * mm, holder=HOLDER, force=5 * N)
    c = checked(Fin, op((heavy, light), gives=0.05 * mm), level="heavy")["op10 is stiff enough"]
    assert c.status == "fail" and "16mm end mill" in c.message, c.message


@pytest.mark.parametrize("ask, words", [
    ({"angle": 180 * deg}, "10 to 170deg"),
    ({"tip": 10 * mm}, "less than its d="),
    ({"out": 2 * mm}, "2"),
])
def test_a_chamfer_mill_that_is_none(ask, words):
    from aicad.core.graph import ModelError
    with pytest.raises(ModelError, match=words):
        making.chamfer_mill("bad", **({"d": 10 * mm, "out": 30 * mm, "holder": SLIM, "force": 100 * N} | ask))


class Domed(Part):
    """A dome 8mm high on a 50 x 40 x 12mm block, its foot and two edges rounded."""

    process = "cnc"
    material = "aluminium_6061"
    out = 30 * mm

    def build(self):
        self.body = Box(50 * mm, 40 * mm, 12 * mm)
        self.up = Datum.axial("+z")
        self.dome = Revolve(Sketch.path(start=(0 * mm, 0 * mm)).line_to((12 * mm, 12 * mm)).arc_to(
            (0 * mm, 288 ** 0.5 * mm), center=(0 * mm, 0 * mm), ccw=True).close().on(self.up), angle=360 * deg)
        self.foot = Fillet(4 * mm, edges_between=(self.body.top, self.dome.side))
        self.edge = Fillet(3 * mm, edges_between=(self.body.top, self.body.left))

    def checks(self):
        b = self.body
        end, ball = (making.mill(f"{name} mill", d=d * mm, corner=c * mm, flute=2 * mm, out=self.out, holder=((60 * mm, 60 * mm),),
                                 force=100 * N) for name, d, c in (("8mm end", 8, 0), ("6mm ball", 6, 3)))
        yield from making.route_ok(self, making.route(
            making.block(3 * mm, above=4 * mm, below=0 * mm, front=0 * mm, back=0 * mm), making.setup(
                "op10", up="+z", tools=(end, ball), hold=making.vise(b.front, b.back, rest=b.bottom, width=36 * mm, grip=5 * mm,
                                                                     height=40 * mm, force=5 * kN, friction=0.2)), fine=1 * mm))


def test_a_curved_top_can_be_made():
    """No face of it is level but one, and that one runs smoothly into the foot."""
    got = {c.name: c for c in build(Domed(), level="heavy").checks}
    assert got["every face is made"].passed, got["every face is made"].message


def test_a_curved_top_a_holder_stands_off():
    class Short(Domed):
        out = 3 * mm

    got = {c.name: c for c in build(Short(), level="heavy").checks}
    assert not got["every face is made"].passed


def test_a_bare_side_of_a_domed_block_is_no_cut():
    """OpenCascade's own box of a dome is loose, and no side of the block lay on it."""
    lo, hi = Workpiece(build(Domed()).built, Profile()).ends()
    assert lo == pytest.approx([-25, -20, 0], abs=1e-9) and hi == pytest.approx([25, 20, 288 ** 0.5], abs=0.01)

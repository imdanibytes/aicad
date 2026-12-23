"""What names a thing, checked where it is given: exports and their fields (#86, #101), the faces a feature or a mark
takes (#87, #88), part ports in allows and mass (#94), member names (#98) and rides (#100)."""
import pytest

from aicad import (
    Assembly, Box, Chamfer, Fillet, Holes, Length, Part, Shell, build, centre_of_mass, check, deg, drill, hole, mass, mm,
)
from aicad.catalog import M3
from aicad.core.part import PartPattern, Port, as_port, export_target
from aicad.errors import AicadError


def made(build_, base=Part, **members):
    """A recorded part whose `build()` is `build_`."""
    return type("Made", (base,), {"build": build_, **members})().record()


def refused(build_, base=Part, **members) -> AicadError:
    with pytest.raises(AicadError) as err:
        made(build_, base, **members)
    return err.value


class Block(Part):
    def build(self):
        self.b = Box(10 * mm, 10 * mm, 10 * mm)


class Held(Assembly):
    def build(self):
        self.inner = Block()
        self.port("item", self.inner)


# --- exports ------------------------------------------------------------------------------------------------------


class Bank(Assembly):
    def build(self):
        self.items = Block().at_each([(i * 20 * mm, 0 * mm, 0 * mm) for i in range(3)])
        self.port("posts", self.items)


def test_a_slice_of_an_exported_pattern_is_its_instances():
    def build(self):
        self.bank = Bank()
        self.got = self.bank.posts[0:2]

    top = made(build, Assembly)
    assert [str(p) for p in top.got] == [f"{top.path}.bank.posts[0]", f"{top.path}.bank.posts[1]"]
    assert [export_target(p) for p in top.got] == top.bank.items.instances[:2]
    assert isinstance(export_target(top.bank.posts), PartPattern)


class Clashing(Part):
    load: Length = 10 * mm

    def build(self):
        self.b = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("face", self.b.top)


def read_as_a_kit(port):
    """What code outside aicad's package reads of a port."""
    return port.name, port.kind, port.load, port.face


def test_a_port_reads_the_same_from_any_file():
    def build(self):
        self.p = Clashing()
        self.port("plate", self.p)

    top = made(build, Assembly)
    assert read_as_a_kit(top.ports["plate"]) == ("plate", "part", None, None)
    assert read_as_a_kit(as_port(top.plate)) == ("plate", "part", None, None)
    assert top.plate.load == 10 * mm and top.plate.face is top.p.face  # the part's own members, through its export
    assert isinstance(top.plate, Port) and top.plate is top.plate


# --- faces --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("make", [
    lambda b: Fillet(1 * mm, edges_between=123),
    lambda b: Chamfer(1 * mm, edges_between=(b.top,)),
    lambda b: Fillet(1 * mm, edges_between=(b.top, "bad")),
    lambda b: Fillet(1 * mm, edges_of="bad"),
    lambda b: Fillet(1 * mm, edges_of=b.top).between("bad", b.front),
    lambda b: Shell("bad", 2 * mm),
    lambda b: Shell(b.top, 2 * mm).inner("bad"),
])
def test_what_is_not_a_face_is_refused_where_it_is_given(make):
    def build(self):
        self.b = Box(20 * mm, 20 * mm, 10 * mm)
        self.made = make(self.b)

    err = refused(build)
    assert err.code == "bad-feature-args"
    assert err.source.startswith(__file__)


@pytest.mark.parametrize("mark, code", [
    (lambda p, t: p.fit(t, "H7"), "bad-fit"),
    (lambda p, t: p.machined(t), "bad-allow"),
    (lambda p, t: p.cored(t), "bad-allow"),
    (lambda p, t: p.mould_slide(t, toward="+x"), "bad-allow"),
    (lambda p, t: p.mould_lifter(t, toward="+x"), "bad-allow"),
])
def test_a_manufacturing_mark_takes_the_parts_own_faces_only(mark, code):
    def port(self):
        self.b = Box(10 * mm, 10 * mm, 10 * mm)
        mark(self, self.port("face_p", self.b.top))

    err = refused(port)
    assert err.code == code and "a port's face is" in err.message

    def child(self):
        self.a = Block()
        mark(self, self.a)

    assert refused(child, Assembly).code == code

    def own(self):
        self.b = Box(10 * mm, 10 * mm, 10 * mm)
        mark(self, self.b.top)

    made(own)


def test_an_assembly_marks_what_is_machined_once_its_parts_are_joined():  # #309
    class Welded(Assembly):
        def build(self):
            self.a = Block()
            self.machined(self.a.b.top)

    whole = made(Welded.build, Assembly)
    assert [str(t) for t, _ in whole.machined_faces] == [str(whole.a.b.top)]
    assert whole.a.machined_faces == []  # the block alone is cut to size without it

    other = Block()

    def elsewhere(self):
        self.a = Block()
        self.machined(other.b.top)

    def fitted(self):
        self.a = Block()
        self.fit(self.a.b, "h7")

    assert refused(elsewhere, Assembly).code == "bad-allow" and refused(fitted, Assembly).code == "bad-fit"


def test_a_fits_needs_is_a_kind():
    def build(self):
        self.b = Box(10 * mm, 10 * mm, 10 * mm)
        self.fit(self.b, "H7", needs=123)

    assert refused(build).code == "bad-fit"


# --- part ports ---------------------------------------------------------------------------------------------------


def test_a_part_port_stands_for_its_part_in_an_allow_and_a_mass():
    class Top(Assembly):
        def build(self):
            self.sub = Held().at(100 * mm, 0 * mm)
            self.allow("thin-wall", on=self.sub.item, reason="a test")

        def checks(self):
            same = mass(self.sub.item) == mass(self.sub) and centre_of_mass(self.sub.item) == centre_of_mass(self.sub)
            yield check("the export weighs as the part", same)

    result = build(Top())
    assert [c.passed for c in result.checks] == [True]
    top = Top().record()
    assert top.scoped_allows[0].on == (top.sub.inner,)


def test_a_centre_of_mass_in_a_parts_own_frame_does_not_move_with_it():
    class Sub(Assembly):
        def build(self):
            self.item = Block().at(3 * mm, 0 * mm)

        def checks(self):
            x = centre_of_mass(self.item, frame=self)[0]
            yield check("3 along its own x", abs(x.value - 3) < 1e-6, measured=x)
            yield check("in the world by default", centre_of_mass(self.item)[0] != x)

    class Top(Assembly):
        def build(self):
            self.sub = Sub().at(100 * mm, 0 * mm, turn=90 * deg)

    assert [c.passed for c in build(Top()).checks] == [True, True]


# --- names --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["build", "record", "at", "mass", "size"])
def test_an_empty_list_takes_no_name_a_full_one_could_not(name):
    def build(self):
        self.add(name, [])

    assert refused(build, Assembly, __annotations__={"size": Length}, size=5 * mm).code in (
        "reserved-name", "duplicate-name")


class Drilled(Part):
    def build(self):
        self.b = Box(30 * mm, 30 * mm, 5 * mm)
        self.h = Holes(hole.clearance(M3), at=[(0 * mm, 0 * mm)]).through(self.b.top)

    def helper(self):
        """A method a drilled hole may not take the name of."""


@pytest.mark.parametrize("name", ["record", "helper", "h", "b"])
def test_drilled_holes_take_a_free_name(name):
    def build(self):
        self.a, self.b = Drilled(), Drilled().at(0 * mm, 0 * mm, 5 * mm)
        drill(self.a, name, hole.tapped(M3), under=self.b.h)

    assert refused(build, Assembly).code in ("reserved-name", "duplicate-name")


def test_one_hole_is_a_drills_mate_once():
    class Pair(Part):
        def build(self):
            self.b = Box(30 * mm, 30 * mm, 5 * mm)
            self.h = Holes(hole.clearance(M3), at=[(0 * mm, 0 * mm)]).through([self.b.top, self.b.bottom])

    def build(self):
        self.a, self.b = Drilled(), Pair().at(0 * mm, 0 * mm, 5 * mm)
        drill(self.a, "taps", hole.tapped(M3), under=[self.b.h[0], self.b.h[0]])

    err = refused(build, Assembly)
    assert err.code == "bad-drill" and "twice" in err.message


def test_a_port_is_declared_by_its_own_part():
    def build(self):
        self.a = Block()
        self.a.port("late", self.a.b.top)

    assert refused(build, Assembly).code == "frozen-part"


# --- rides --------------------------------------------------------------------------------------------------------


def rides(*pairs):
    def build(self):
        self.sub, self.other = Held(), Block()
        parts = {"sub": self.sub, "inner": self.sub.item, "other": self.other}
        for rider, on in pairs:
            self.ride(parts[rider], on=parts[on])
    return build


@pytest.mark.parametrize("pairs", [
    [("sub", "inner")], [("inner", "sub")], [("inner", "other"), ("other", "sub")], [("other", "sub"), ("inner", "other")],
    [("other", "inner"), ("sub", "other")],
])
def test_a_ride_round_through_a_sub_assembly_is_refused(pairs):
    assert "rides go one way" in refused(rides(*pairs), Assembly).message


def test_a_ride_on_a_part_of_a_sub_assembly_stands():
    made(rides(("other", "inner")), Assembly)


# --- brackets -----------------------------------------------------------------------------------------------------


def test_brackets_nested_past_the_limit_are_a_coded_refusal():
    from aicad.measure_parse import ParseError, parse
    from aicad.paths import resolve

    def build(self):
        self.b = Box(9 * mm, 9 * mm, 9 * mm)
        self.s = Shell(self.b.top, 1 * mm)

    part = made(build)
    with pytest.raises(ParseError, match="nested more than 64 brackets deep at column") as err:
        parse("distance(" * 1000 + "a" + ", b)" * 1000)
    assert err.value.column is not None
    with pytest.raises(AicadError, match="nested more than 64 brackets deep"):
        resolve(part, f"{part.path}.s.inner[" * 1000 + f"{part.path}.b.top" + "]" * 1000)

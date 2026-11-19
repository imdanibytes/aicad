"""Wood and timber round two, D (the shed's findings 5 and 7): `framing.end_cut` cuts a member's free end plumb, level
or square (its volume, its refusals, a cut that removes nothing failing); a skew nail is a line, started a third of its
length from the joint on a side face of the member it goes through and driven at 30deg, its length in each member read
from the bodies (one that runs out of a face of the second member, or misses it, fails); a face-nailed joint of
members crossing at an angle reads its true contact patch (the common face of the two bodies, its area and angle),
and one with an inside corner fits its nails to the roomiest convex part; `framing_rules.convex_parts`."""
import math

import pytest

from aicad import Assembly, build, mm
from aicad.processes.timber import framing_rules as rules
from aicad.cards import timber
from aicad.kernel.faces import solids_of, volume
from aicad.kits import framing

S = timber.metric(47, 100)
THIN = timber.metric(38, 89)


def at(*c):
    return tuple(v * mm for v in c)


def framing_checks(result):
    return {c.name.split(":")[0].split()[-1]: c for c in result.checks if c.name.startswith("framing")}


def _refused(build_body, words):
    class Bad(Assembly):
        def build(self):
            build_body(self)

    errors = [d.message for d in build(Bad()).diagnostics if d.level == "error"]
    assert any(words in e for e in errors), errors


# --- end cuts -------------------------------------------------------------------------------------------------------

class Rafter(Assembly):
    """A 47 x 100 rafter at `pitch` up from its tail at the origin, its end `end` cut `cut` (through `point`)."""
    pitch, cut, end, point = 25.0, "plumb", "a", None

    def build(self):
        p = math.radians(self.pitch)
        self.raf = framing.member(at(0, 0, 0), at(0, 1000 * math.cos(p), 1000 * math.sin(p)), spec=S, up=(0, 0, 1))
        self.tc = framing.end_cut(self.raf, end=self.end, cut=self.cut,
                                  at=None if self.point is None else at(*self.point))

    def checks(self):
        yield from framing.checks(self)


@pytest.mark.parametrize("cut, end", [("plumb", "a"), ("plumb", "b"), ("level", "a"), ("level", "b")])
def test_an_end_cut_takes_off_the_wedge_beyond_its_long_point(cut, end):
    r = build(type("R", (Rafter,), {"cut": cut, "end": end})())
    c = framing_checks(r)["tc"]
    t = math.tan(math.radians(25))
    wedge = 0.5 * 100 * 100 * (t if cut == "plumb" else 1 / t) * 47  # the whole end: a triangle 100 deep
    assert c.passed and f"its end {end} cut {cut}, {25 if cut == 'plumb' else 65}deg off square" in c.message, c.message
    assert f"{wedge / 1000:.1f}cm3 off" in c.message, (c.message, wedge)
    left = volume(r.built.children["raf"].local_body.shape)
    assert left == pytest.approx(47 * 100 * 1000 - wedge, rel=1e-6)
    assert len(solids_of(r.built.children["raf"].local_body.shape)) == 1
    stock = next(d for d in r.diagnostics if d.code == "timber-stock")
    assert f"its {'start' if end == 'a' else 'end'} angled" in stock.message, stock.message


def test_a_square_end_cut_shortens_a_member_to_a_point():
    r = build(type("R", (Rafter,), {"pitch": 0.0, "cut": "square", "end": "b", "point": (0, 900, 0)})())
    c = framing_checks(r)["tc"]
    assert c.passed and "0deg off square, 470.0cm3 off" in c.message, c.message  # 100mm of 47 x 100


def test_an_end_cut_beyond_the_end_cuts_nothing():
    # the cut's own guard refuses it as it is built (the check's "cuts nothing" is the same fact, read after)
    r = build(type("R", (Rafter,), {"pitch": 0.0, "cut": "square", "end": "b", "point": (0, 1200, 0)})())
    errors = [d for d in r.diagnostics if d.level == "error"]
    assert [d.code for d in errors] == ["no-effect"] and "tc_raf removes nothing" in errors[0].message


def test_end_cut_refusals():
    def member(s, b=(0, 1000, 0)):
        return framing.member(at(0, 0, 0), at(*b), spec=S, up=(1, 0, 0) if b[2] else (0, 0, 1))

    def plumb_on_a_post(s):
        s.post = member(s, (0, 0, 1000))
        s.c = framing.end_cut(s.post, cut="plumb")

    def level_on_a_joist(s):
        s.j = member(s)
        s.c = framing.end_cut(s.j, cut="level")

    def square_nowhere(s):
        s.j = member(s)
        s.c = framing.end_cut(s.j, cut="square")

    def bad_end(s):
        s.j = member(s)
        s.c = framing.end_cut(s.j, end="c")

    def bad_cut(s):
        s.j = member(s)
        s.c = framing.end_cut(s.j, cut="mitre")

    _refused(plumb_on_a_post, "a plumb cut runs along it")
    _refused(level_on_a_joist, "a level cut runs along it")
    _refused(square_nowhere, "names where: at=")
    _refused(bad_end, 'end= is "a"')
    _refused(bad_cut, "cut= is one of 'plumb'")


# --- skew nails as lines ----------------------------------------------------------------------------------------------

class Toe(Assembly):
    """A joist on edge (its underside at z 100) skew-nailed to a member under it: `under` "bearer" (47 x 100 on
    edge), "plate" (47 x 100 laid flat, 47 deep) or "ledge" (38 x 89 flat, only 5.5mm of it under the joist)."""
    under, size, nails = "bearer", "3.75x90", 2

    def build(self):
        self.joist = framing.member(at(0, -600, 150), at(0, 600, 150), spec=S, up=(0, 0, 1))
        if self.under == "bearer":
            self.b = framing.member(at(-600, 0, 50), at(600, 0, 50), spec=S, up=(0, 0, 1))
        elif self.under == "plate":
            self.b = framing.member(at(-600, 0, 76.5), at(600, 0, 76.5), spec=S, up=(0, 1, 0))
        else:
            self.b = framing.member(at(62.5, -300, 81), at(62.5, 300, 81), spec=THIN, up=(1, 0, 0))
        self.n = framing.nail(self.joist, self.b, nails=self.nails, size=self.size, skew=True)

    def checks(self):
        yield from framing.checks(self)


def test_a_skew_nail_is_a_line_through_both_members():
    from aicad.processes.timber.kernel.framing_measured import skew_lines

    r = build(Toe())
    c = framing_checks(r)["n"]
    assert c.passed and "1 and 1 on joist's two faces, started 30mm from the joint at 30deg" in c.message, c.message
    kids = r.built.children
    got = skew_lines(kids["joist"], kids["b"], r.built.part.joist, r.built.part.b, 2, "3.75x90")
    (one, two) = got["lines"]
    assert one["side"] == 1 and two["side"] == -1  # alternate faces
    for x in (one, two):
        # 30mm above the joint along its square, so 30 / cos 30 = 34.6mm in the joist, the rest in the bearer
        assert x["in_a"] == pytest.approx(30 / math.cos(math.radians(30)), abs=1e-3)
        assert x["in_a"] + x["in_b"] == pytest.approx(90, abs=1e-3) and x["out"] == 0
        assert x["start"][2] == pytest.approx(130) and abs(x["start"][0]) == pytest.approx(23.5)
        assert x["dir"][2] == pytest.approx(-math.cos(math.radians(30)))
        assert x["dir"][0] * x["start"][0] < 0  # leaning in toward the joist's middle


def test_a_skew_nail_that_runs_out_of_the_second_member_fails():
    # a 100mm nail started 33mm up at 30deg goes 53mm down past the joint: 6mm out of a 47mm plate's underside
    c = framing_checks(build(type("T", (Toe,), {"under": "plate", "size": "4x100"})()))["n"]
    assert not c.passed and "skew nails 1, 2 run 7mm out of a face of b after 54mm in it (framing-nail-through)" \
        in c.message, c.message
    fits = framing_checks(build(type("T", (Toe,), {"under": "plate", "size": "3.35x75"})()))["n"]
    assert fits.passed and "29mm in joist, 46mm in b" in fits.message, fits.message


def test_a_skew_nail_that_misses_the_second_member_fails():
    # the ledge is under the joist's edge by 5.5mm: both nails cross the joint beside it and pass under its edge
    c = framing_checks(build(type("T", (Toe,), {"under": "ledge"})()))["n"]
    assert not c.passed and "skew nails 1, 2 miss b: 35mm in joist, the rest in neither" in c.message, c.message


def test_too_many_skew_nails_for_the_joint_fail():
    c = framing_checks(build(type("T", (Toe,), {"nails": 3})()))["n"]
    assert not c.passed and "3 skew nails don't fit: joist's two faces hold 2 over the 47mm joint" in c.message


# --- the true contact patch --------------------------------------------------------------------------------------------

class Brace(Assembly):
    """A 38 x 89 brace laid flat across a 47 x 100 member on its side at `angle` in plan, face-nailed through the brace;
    `bite`: the lower member notched by a block flush with its top, so its face has an inside corner under the brace."""
    angle, bite, nails = 45.0, False, 2

    def build(self):
        a = math.radians(self.angle)
        self.lower = framing.member(at(0, -300, 0), at(0, 300, 0), spec=S, up=(1, 0, 0))
        d = (400 * math.sin(a), 400 * math.cos(a))
        self.brace = framing.member(at(-d[0], -d[1], 42.5), at(d[0], d[1], 42.5), spec=THIN,
                                    up=(math.cos(a), -math.sin(a), 0))
        if self.bite:
            self.block = framing.member(at(20, 0, -26.5), at(300, 0, -26.5), spec=S, up=(0, 0, 1))
            self.bm = framing.notch(self.lower, onto=self.block)
        self.n = framing.nail(self.brace, self.lower, nails=self.nails, size="3.35x75")

    def checks(self):
        yield from framing.checks(self)


def test_a_brace_across_a_member_reads_its_parallelogram():
    c = framing_checks(build(Brace()))["n"]
    # the common face: the lower member's 100mm face across the brace's 89mm one at 45deg, 100 x 89 / sin 45
    area = 100 * 89 / math.sin(math.radians(45))
    assert c.passed and f"(the common face, {area:.0f}mm2, 4 sides, lower's grain at 45deg to brace's)" in c.message, \
        c.message
    square = framing_checks(build(type("B", (Brace,), {"angle": 90.0})()))["n"]
    assert "(the common face, 8900mm2, 4 sides, lower's grain at 90deg to brace's)" in square.message, square.message


def test_a_contact_with_an_inside_corner_reads_its_roomiest_convex_part():
    c = framing_checks(build(type("B", (Brace,), {"angle": 90.0, "bite": True})()))["n"]
    assert c.passed and "convex parts, the roomiest read" in c.message, c.message


def test_convex_parts_tile_a_polygon():
    ell = [(0, 0), (10, 0), (10, 3), (3, 3), (3, 10), (0, 10)]
    parts = rules.convex_parts(ell)
    assert len(parts) == 2 and all(rules.convex(p) for p in parts)
    assert sum(rules.area(p) for p in parts) == pytest.approx(rules.area(ell))
    square = [(0, 0), (0, 5), (5, 5), (5, 0)]  # clockwise: returned counter-clockwise, one piece
    (one,) = rules.convex_parts(square)
    assert rules.area(one) == pytest.approx(25) and rules.convex(one)
    assert rules.skew_room(47, 3.75, True) == 1 and rules.skew_room(75, 3.75, False) == 3
    assert rules.skew_room(30, 3.75, False) == 0  # under 5d from each end
    assert rules.skew_places(3, 0.0, 3.75, False) == [(1, -9.375), (-1, 0.0), (1, 9.375)]

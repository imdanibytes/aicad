"""Crossings (crossings spec §1 to §3): a cable declared `over=` another is drawn humped over it where the two cross,
its span's length grown by the hump; a cycle, a non-cable and a bad side are refused; a crossing on a bend is
recorded, not laid; a span sheath's members are humped alike, so the sheath is still laid.

The rigs: two cables crossing square on a plate, one bending across the other, and W2's two-clip rig with a third
cable across the span its two cables share."""
import math
import re

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm
from aicad.kits.wiring.kernel.solve import solve_cable
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.kits.wiring import FERRULE_05, FERRULE_15, Cable, cables_ok
from tests.mech.test_bundle import Shared


class Plate(Part):
    """A plate, two terminals either side along x and two along y, all on its top; one more on its +y side, and two
    along x near it."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 400 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        for name, at, n, hw in (("w", (-150, 0, 4.5), "+x", FERRULE_15), ("e", (150, 0, 4.5), "-x", FERRULE_15),
                                ("s", (0, -150, 3.5), "+y", FERRULE_05), ("n", (0, 150, 3.5), "-y", FERRULE_05),
                                ("ne", (60, 150, 4.5), "-y", FERRULE_15), ("bw", (-150, 130, 3.5), "+x", FERRULE_05),
                                ("be", (150, 130, 3.5), "-x", FERRULE_05)):
            setattr(self, f"{name}_frame", Datum.frame(at=tuple(c * mm for c in at), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class Cross(Assembly):
    """a (9mm) along x, b (7mm) along y, crossing square at the plate's middle; a lies over b when `over`."""

    over = False

    def build(self):
        self.plate = Plate()
        self.b = Cable("CF10_4X05C", ends=(self.plate.s, self.plate.n))
        self.a = Cable("CF10_4G15C", ends=(self.plate.w, self.plate.e), over=[self.b] if self.over else ())

    def checks(self):
        yield from cables_ok(self, by=[])


class CrossOver(Cross):
    over = True


def _checks(result) -> dict:
    return {c.name: c for c in result.checks}


def _errors(result) -> list:
    return [d.message for d in result.diagnostics if d.level == "error"]


@pytest.fixture(scope="module")
def bare():
    return build(Cross())


@pytest.fixture(scope="module")
def over():
    result = build(CrossOver())
    assert not _errors(result), _errors(result)
    return result


def test_two_cables_crossing_fail_apart_without_over(bare):
    apart = _checks(bare)["cables_ok(a): apart"]
    assert not apart.passed and "span 0 and" in apart.message and "reach" in apart.message, apart.message


def test_a_cable_over_another_is_humped_and_apart(bare, over):
    apart = _checks(over)["cables_ok(a): apart"]
    assert apart.passed, apart.message
    plain, humped = (solve_cable(r.built, r.built.part.a) for r in (bare, over))
    [cross] = humped.crossings
    assert cross.over is over.built.part.b and cross.reason is None and not cross.chosen
    assert cross.h == pytest.approx(4.5 + 3.5 - 1.0)  # the axes 1mm apart along z already
    assert cross.n == pytest.approx((0, 0, 1)) and cross.theta == pytest.approx(math.pi / 2)
    [f0], [f1] = plain.free, humped.free
    assert f1.extra == pytest.approx(cross.extra) and f1.extra > 0
    assert f1.length == pytest.approx(f0.length + f1.extra)
    assert sum(p.length for p in f1.pieces) == pytest.approx(f1.length, abs=1e-6)
    r = 4.5
    grown = volume(over.built.children["a"].body.shape) - volume(bare.built.children["a"].body.shape)
    assert grown == pytest.approx(math.pi * r * r * f1.extra, rel=0.02)
    top = max(max(p.start[2], p.end[2]) for p in f1.pieces)
    assert top == pytest.approx(4.5 + cross.h)


def test_the_cable_it_lies_over_is_unchanged(bare, over):
    """b declares no over=: its solve is W2's, piece for piece."""
    plain, again = (solve_cable(r.built, r.built.part.b) for r in (bare, over))
    assert again.crossings == () and [f.pieces for f in again.free] == [f.pieces for f in plain.free]
    assert [f.extra for f in again.free] == [0.0]


class Cycle(Assembly):
    def build(self):
        self.plate = Plate()
        self.b = Cable("CF10_4X05C", ends=(self.plate.s, self.plate.n))
        self.a = Cable("CF10_4G15C", ends=(self.plate.w, self.plate.e), over=[self.b])
        object.__setattr__(self.b, "_over", ((self.a, None),))  # b over a: as a later declaration would make it


def test_a_cycle_is_refused():
    errors = _errors(build(Cycle()))
    assert any("lies over" in e and "which lies over" in e for e in errors), errors


class _Refused(Assembly):
    item = None

    def build(self):
        self.plate = Plate()
        self.b = Cable("CF10_4X05C", ends=(self.plate.s, self.plate.n))
        self.a = Cable("CF10_4G15C", ends=(self.plate.w, self.plate.e), over=[self.item(self)])


@pytest.mark.parametrize("item, words", [
    (lambda s: s.plate, "over= lists the cables it lies over"),
    (lambda s: (s.b, "+w"), "side is one of +x, -x, +y, -y, +z, -z"),
])
def test_a_non_cable_and_a_bad_side_are_refused(item, words):
    cls = type("R", (_Refused,), {"item": staticmethod(item)})
    errors = _errors(build(cls()))
    assert any(words in e for e in errors), errors


def test_the_same_cable_twice_is_refused():
    class Twice(_Refused):
        def build(self):
            self.plate = Plate()
            self.b = Cable("CF10_4X05C", ends=(self.plate.s, self.plate.n))
            self.a = Cable("CF10_4G15C", ends=(self.plate.w, self.plate.e), over=[self.b, (self.b, "+z")])

    errors = _errors(build(Twice()))
    assert any("in it twice" in e for e in errors), errors


class Bend(Assembly):
    """a runs from w to ne, an S (arc, straight, arc); b along x across its last arc."""

    def build(self):
        self.plate = Plate()
        self.b = Cable("CF10_4X05C", ends=(self.plate.bw, self.plate.be))
        self.a = Cable("CF10_4G15C", ends=(self.plate.w, self.plate.ne), over=[self.b])


def test_a_crossing_on_a_bend_is_recorded_not_laid():
    result = build(Bend())
    assert not _errors(result), _errors(result)
    solved = solve_cable(result.built, result.built.part.a)
    assert solved.crossings and all(c.reason is not None for c in solved.crossings)
    assert any("on its bend" in c.reason for c in solved.crossings), [c.reason for c in solved.crossings]
    assert all(f.extra == 0.0 for f in solved.free)


class Under(Part):
    """Two terminals either side of W2's base along y, at x=0: a cable across the span its clips' cables share."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(0 * mm, -170 * mm, 0 * mm)
        self.s_frame = Datum.frame(at=(0 * mm, -140 * mm, 3.5 * mm), normal="+y")
        self.port("s", self.s_frame, hardware=FERRULE_05)
        self.n_frame = Datum.frame(at=(0 * mm, 140 * mm, 3.5 * mm), normal="-y")
        self.port("n", self.n_frame, hardware=FERRULE_05)


class SheathOver(Shared):
    """W2's rig, its spindle cable lying over a third cable across the span it shares with z (z declares none). z's
    via runs b to a, the span the other way round from sp's."""

    def build(self):
        from aicad.kits.wiring import Clip
        from aicad.core.xyz import xyz
        from tests.mech.test_bundle import Base, Upright

        self.base = Base()
        self.upright = Upright()
        self.under = Under()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-60 * mm, y=0 * mm), along="x", fix="screw")
        self.w = Cable("CF10_4X05C", ends=(self.under.s, self.under.n))
        self.sp = Cable("CF10_4G15C", ends=(self.upright.j1, self.base.t1), via=[self.a, self.b], over=[self.w])
        self.z = Cable("CF10_4X05C", ends=(self.base.t2, self.upright.j2), via=[self.b, self.a])


def test_a_sheathed_span_is_humped_alike_and_the_sheath_laid():
    from aicad.kits.wiring.kernel.sheath_bodies import lay, same_pieces
    from aicad.kits.wiring.sheaths import sheaths_of

    result = build(SheathOver())
    assert not _errors(result), _errors(result)
    root, b = result.built.part, result.built
    sp, z = solve_cable(b, root.sp), solve_cable(b, root.z)
    [ssp] = [f for f in sp.free if f.extra > 0]
    [sz] = [f for f in z.free if f.extra > 0]
    assert ssp.extra == pytest.approx(sz.extra)
    assert same_pieces(ssp.pieces, sz.pieces) and len(ssp.pieces) > 3
    assert [c.radius_a for c in sp.crossings if c.reason is None] == pytest.approx([8.0])  # the bundle's 16mm
    sheath = next(s for s in sheaths_of(root) if s.span)
    laid = lay(sheath, {id(root.sp): sp, id(root.z): z}, b)
    assert laid.pieces is not None
    assert volume(b.children[sheath.name].body.shape) == pytest.approx(
        math.pi * 8.0 ** 2 * ssp.length, rel=2e-3)
    apart = _checks(result)["cables_ok(w): apart"]
    assert apart.passed, apart.message


def test_no_over_costs_nothing():
    """A cable with no over= (nor a sheath mate's) is solved as before: `lay` hands its solves back as they are."""
    from aicad.kits.wiring.kernel import crossings
    from aicad.kits.wiring.kernel.solve import SolvedCable

    class _C:
        over = ()
        clips = ()

    given = [SolvedCable(object(), ())]
    assert crossings.lay(None, _C(), given, [None]) is given


def test_the_check_cache_names_the_cables_it_lies_over(over):
    """A cable's body reads the bodies of the cables it lies over, its span-sheath mates' too (`alongside`)."""
    from aicad.kits.wiring.cable_checks import alongside

    root = over.built.part
    assert root.b in alongside(root.a) and root.a not in alongside(root.b)
    rig = SheathOver()
    build(rig)
    assert rig.w in alongside(rig.z) and rig.w in alongside(rig.sp)


# --- the crossing rule (crossings spec §4, §5) ------------------------------------------------------------------------

def test_crossing_passes_none_declared(bare):
    for name in ("a", "b"):
        rule = _checks(bare)[f"cables_ok({name}): crossing"]
        assert rule.passed and "none is declared" in rule.message, rule.message


def test_crossing_passes_laid_with_what_it_lies_over(over):
    rule = _checks(over)["cables_ok(a): crossing"]
    cross = solve_cable(over.built, over.built.part.a).crossings[0]
    assert rule.passed and not rule.warns, rule.message
    length = 2 * (cross.c + cross.L)
    for words in ("is laid: over b on its span 0 near (0, 0, 4.5) at 90deg", "lifted 7mm along +z",
                  f"its hump {round(length, 1):g}mm long (2(c + L)", f"adding {cross.extra:.2f}mm"):
        assert words in rule.message, (words, rule.message)
    assert "aicad's choice" not in rule.message  # the axes 1mm apart: the sign is theirs
    assert "none is declared" in _checks(over)["cables_ok(b): crossing"].message


def test_a_span_sheath_mate_is_laid_over_its_mates_cable():
    rules = _checks(build(SheathOver()))
    for name in ("sp", "z"):
        rule = rules[f"cables_ok({name}): crossing"]
        assert rule.passed and "over w" in rule.message and "on its span 1 near" in rule.message, rule.message
    assert "over w (sp's over=: b_a_sheath holds them there, lifted as one)" in rules["cables_ok(z): crossing"].message
    assert "sp's over=" not in rules["cables_ok(sp): crossing"].message


class BendChecked(Bend):
    def checks(self):
        yield from cables_ok(self, by=[])


def test_crossing_fails_naming_both_cables_where_why_and_the_fix():
    rule = _checks(build(BendChecked()))["cables_ok(a): crossing"]
    assert not rule.passed, rule.message
    for words in ("a crosses b, which it lies over, on its span 0 near", "as built", "crosses on its bend",
                  "move a stop so it crosses on the straight", "or take self.b out of a's over="):
        assert words in rule.message, (words, rule.message)
    assert rule.location is not None


class Unused(Cross):
    """a lies over b, which it crosses, and over c along its +y side, which it never does."""

    def build(self):
        self.plate = Plate()
        self.b = Cable("CF10_4X05C", ends=(self.plate.s, self.plate.n))
        self.c = Cable("CF10_4X05C", ends=(self.plate.bw, self.plate.be))
        self.a = Cable("CF10_4G15C", ends=(self.plate.w, self.plate.e), over=[self.b, self.c])


def test_a_cable_in_over_never_crossed_warns():
    rule = _checks(build(Unused()))["cables_ok(a): crossing"]
    assert rule.passed and rule.warns and "cable-over-unused" in rule.warns, (rule.warns, rule.message)
    assert "over b on its span 0" in rule.message
    assert "its over= lists c, which it never crosses as built" in rule.message, rule.message
    assert "allow('cable-over-unused', reason=...)" in rule.message


def test_apart_proposes_over():
    for a, b in (("a", "b"), ("b", "a")):
        apart = _checks(build(Cross()))[f"cables_ok({a}): apart"]
        assert not apart.passed and (f"or let one lie over the other where they cross (over=[self.{b}] on {a}'s "
                                     f"Cable)") in apart.message, apart.message


# --- a crossing on a carriage, read over its poses --------------------------------------------------------------------

class Floor(Part):
    """A plate: a terminal on its +x side heading -x, two either side along y."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(600 * mm, 400 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        for name, at, n, hw in (("e", (200, 0, 4.5), "-x", FERRULE_15), ("s", (0, -150, 3.5), "+y", FERRULE_05),
                                ("n", (0, 150, 3.5), "-y", FERRULE_05)):
            setattr(self, f"{name}_frame", Datum.frame(at=tuple(c * mm for c in at), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class Sled(Part):
    """A carriage over the floor's -x end, its terminal heading +x `rise` mm over the floor's."""

    process = "cnc"
    material = "aluminium_6061"
    rise = 0.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm).at(-200 * mm, 0 * mm, 40 * mm)
        self.w_frame = Datum.frame(at=(-150 * mm, 0 * mm, (4.5 + self.rise) * mm), normal="+x")
        self.port("w", self.w_frame, hardware=FERRULE_15)


class Carried(Assembly):
    """a from the sled to the floor along x, lying over b (still, along y at x=0); the sled slides along x over
    `stroke`, so a's one span's ends move apart."""

    pos: Length = 0 * mm
    stroke = (-60.0, 60.0)
    rise = 0.0

    def build(self):
        self.floor = Floor()
        self.sled = type("S", (Sled,), {"rise": self.rise})().at(self.pos, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.sled, along="+x", range=tuple(v * mm for v in self.stroke), at=self.pos)
        self.b = Cable("CF10_4X05C", ends=(self.floor.s, self.floor.n))
        self.a = Cable("CF10_4G15C", ends=(self.sled.w, self.floor.e), over=[self.b])

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def _carried(**attrs):
    result = build(type("C", (Carried,), attrs)())
    assert not _errors(result), _errors(result)
    return result


def test_a_moving_span_is_read_over_its_poses():
    from aicad.kits.wiring.kernel.measured import facts

    result = _carried(rise=6.0)
    rule = _checks(result)["cables_ok(a): crossing"]
    assert rule.passed and not rule.warns, rule.message
    assert "span 0, whose ends move apart, also at" in rule.message and "poses of its motions" in rule.message
    assert "a crossing found only between those poses is not read" in rule.message, rule.message
    node, root = result.built, result.built.part
    f = facts(node, root.a, (root.slide,))
    reads = f.crossings
    assert reads.spans == (0,) and len(reads.poses) > 2
    assert all(found and all(c.reason is None for c in found) for found in reads.found)
    extras = [x[0] for x in reads.extras if not math.isnan(x[0])]
    assert max(extras) > min(extras) + 1e-6  # the S's straight tilts as the sled slides: its lift changes
    bare = _carried(rise=6.0, build=_no_over)
    g = facts(bare.built, bare.built.part.a, (bare.built.part.slide,))
    [s], [t] = f.sampled, g.sampled
    assert s.worst == pytest.approx(t.worst + max(f.solved.free[0].extra, *extras))
    assert s.shortest == pytest.approx(t.shortest + min(f.solved.free[0].extra, *extras))
    assert f"{max(f.solved.free[0].extra, *extras):.2f}mm" in rule.message


def _no_over(self):
    Carried.build(self)
    object.__setattr__(self.a, "_over", ())


def test_a_crossing_that_cant_be_laid_at_a_sampled_pose_fails_there():
    rule = _checks(_carried(stroke=(-60.0, 140.0)))["cables_ok(a): crossing"]
    assert not rule.passed, rule.message
    assert re.search(r"at -o pos=1\d\dmm \(it moves relative to it: read at the poses its motions give\)", rule.message), rule.message
    assert "no room" in rule.message and "move a stop so it crosses further from the bend" in rule.message
    assert "a crosses b, which it lies over, on its span 0" in rule.message


def test_a_humped_bundle_span_lanes_its_ramps_turn():
    """W2's outer-lane allowance, (D - d)/2 a radian, reads a humped span's turn as drawn: its ramps' arcs in."""
    from dataclasses import replace

    from aicad.kits.wiring.kernel.cable_lengths import span_lanes

    result = build(SheathOver())
    root = result.built.part
    [fr] = [f for f in solve_cable(result.built, root.sp).free if f.extra > 0]
    ramps = sum(p.angle for p in fr.pieces if hasattr(p, "angle")) - sum(fr.span.turns)
    assert ramps > 0 and fr.rho is not None
    grown = span_lanes(root.sp, fr) - span_lanes(root.sp, replace(fr, extra=0.0))
    assert grown == pytest.approx((2 * fr.rho - root.sp.spec.od.value) / 2 * ramps)

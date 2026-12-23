"""The `parts-overlap` lint (`kernel.overlaps`): two parts that share volume as built, made or bought, on every
process; touching is fine; a Tool, a cable, a belt on its own wraps, two toothed parts and a part seated inside its
holder (a found `collet` relation) are left out; an allow on the child holding either accepts it, one on a child
`with_=` the other only that pair."""
from aicad import Assembly, Box, Part, build, mm
from aicad.kits.cnc import EndMill, Spindle, collet
from aicad.profile import Profile

NONE, FDM = Profile(process="none"), Profile(process="fdm")


class Block(Part):
    process = "none"
    w = 20.0

    def build(self):
        self.body = Box(self.w * mm, 20 * mm, 5 * mm)


class Printed(Block):
    process = "fdm"


def pair(dx, first=Block, second=Block, allow=None):
    class Pair(Assembly):
        def build(self):
            self.a = first()
            self.b = second().at(dx * mm, 0 * mm)
            if allow == "scoped":
                self.allow("parts-overlap", on=self.b, reason="by design")
            elif allow == "whole":
                self.allow("parts-overlap", reason="by design")

    return Pair()


def found(result):
    return [d for d in result.diagnostics if d.code == "parts-overlap"]


def test_two_bought_parts_placed_into_each_other_warn():
    [d] = found(build(pair(5), profile=NONE))
    assert (d.level, d.path, d.measured.value, d.suppressed_reason) == ("warning", "pair", 1500.0, None)
    assert d.message.startswith("pair.a and pair.b overlap by 1500mm³ in x -5..10, y -10..10, z 0..5mm"), d.message


def test_made_and_bought_alike():
    [d] = found(build(pair(5, Printed, Block), profile=FDM))
    assert d.measured.value == 1500.0


def test_touching_is_fine():
    assert found(build(pair(20), profile=NONE)) == []
    assert found(build(pair(20.005), profile=NONE)) == []


def test_an_allow_on_either_child_or_the_assembly_accepts_it():
    for how in ("scoped", "whole"):
        [d] = found(build(pair(5, allow=how), profile=NONE))
        assert d.suppressed_reason == "by design", how
        assert not [u for u in build(pair(5, allow=how), profile=NONE).diagnostics if u.code == "unused-allow"]


def test_an_allow_on_a_plug_with_its_host_accepts_that_pair_and_not_a_third_part_s_overlap():
    """#60.5: `allow("parts-overlap", on=plug, with_=host)` covers the plug in its host; the plug's clash with a
    third part stays a finding (on= alone would hide it); the hint names the pair form."""

    class Plugged(Assembly):
        def build(self):
            self.host = Block()
            self.plug = Block().at(15 * mm, 0 * mm)  # into the host 5mm
            self.third = Block().at(30 * mm, 0 * mm)  # into the plug 5mm, clear of the host
            self.allow("parts-overlap", on=self.plug, with_=self.host, reason="a plug threaded into its host")

    result = build(Plugged(), profile=NONE)
    by_pair = {tuple(sorted(d.subject)): d for d in found(result)}
    assert set(by_pair) == {("plugged.host", "plugged.plug"), ("plugged.plug", "plugged.third")}, by_pair
    assert by_pair["plugged.host", "plugged.plug"].suppressed_reason == "a plug threaded into its host"
    clash = by_pair["plugged.plug", "plugged.third"]
    assert clash.suppressed_reason is None
    assert "allow('parts-overlap', on=<the child holding one>, with_=<the child holding the other>" in clash.message
    assert not [u for u in result.diagnostics if u.code == "unused-allow"]


def test_the_path_is_the_nearest_assembly_holding_both():
    class Outer(Assembly):
        def build(self):
            self.inner = pair(5)
            self.c = Block().at(100 * mm, 0 * mm)

    [d] = found(build(Outer(), profile=NONE))
    assert d.path == "outer.inner" and "outer.inner.a and outer.inner.b" in d.message


def test_a_cutter_in_its_spindles_collet_is_seated_inside_it():
    """A cutter jointed at a Spindle's nut is held in its collet (the cnc kit's found `collet` relation): its shank in
    the nose (570mm³ on the router) is explained."""
    from aicad import joint

    class Head(Assembly):
        def build(self):
            self.spindle = Spindle("DC52_500W", nose=45 * mm)
            self.cutter = EndMill("C3D_201", collet=collet("ERM11"))
            joint(self.spindle.nut, self.cutter.nut)

    assert found(build(Head(), profile=NONE)) == []


def test_an_unscoped_allow_covers_every_pair_below_its_assembly():
    """#173: the assembly and the part were passed to `below` the wrong way round, so it never held."""
    from aicad.kernel.overlaps import allowed

    class P(Part):
        def build(self):
            self.b = Box(10 * mm, 10 * mm, 10 * mm)

    class Inner(Assembly):
        def build(self):
            self.p, self.q = P(), P().at(1 * mm, 0 * mm, 0 * mm)
            self.allow("parts-overlap", reason="covers only what is inside it")

    class A(Assembly):
        def build(self):
            self.p1, self.inner = P(), Inner().at(2 * mm, 0 * mm, 0 * mm)

    class Accepting(A):
        def build(self):
            super().build()
            self.allow("parts-overlap", reason="intended")

    a, b = A(), Accepting()
    a.record()
    b.record()
    assert allowed(a.inner.p, a.inner.q) and not allowed(a.p1, a.inner.p)
    assert allowed(b.p1, b.inner.p)

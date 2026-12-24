"""Sheaths (sheaths spec): where cables share a clip or a span, one body at their bundle's D holds them; each member
breaks out of it at its lane; `cables_ok` reads the sheath's clearance at that D, every two cable bodies apart, and
proposes a split for a bundle grown past its clip.

The rigs are W2's two-clip rig (`test_bundle.Shared`: a 9mm and a 7mm cable through two HT_MB4A they share), a
block under its shared span, the two cables crossed with no clip, and a clip too small for the bundle."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, mm, xyz
from aicad.kernel.faces import volume
from aicad.kernel.mass import mass_and_centre
from aicad.kits.wiring.kernel.sheath_measured import splits
from aicad.kits.wiring import FERRULE_05, FERRULE_15, Cable, Clip, Sheath, cables_ok
from aicad.kits.wiring import clip_rules as clr
from tests.mech.test_bundle import Base, Shared, Upright

D = 16.0  # Glenair: 9.0 + 7.0


@pytest.fixture(scope="module")
def shared():
    result = build(Shared())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return result


def _checks(result) -> dict:
    return {c.name: c for c in result.checks}


def test_sheaths_are_registered_for_the_clips_and_the_span_they_share(shared):
    root = shared.built.part
    sheaths = {k: c for k, c in root.children.items() if isinstance(c, Sheath)}
    assert list(sheaths) == ["a_sheath", "b_sheath", "a_b_sheath"]
    for s in sheaths.values():
        assert [m.name for m in s.members] == ["sp", "z"] and s.bundle == pytest.approx(D)
    assert not sheaths["a_sheath"].span and sheaths["a_b_sheath"].span


def test_a_sheath_is_drawn_at_the_bundles_d_and_its_members_break_out(shared):
    """The span's sheath is a 16mm pipe along the span; each member's body is its own d along the rest of its path."""
    from aicad.kits.wiring.kernel.solve import solve_cable

    b, root = shared.built, shared.built.part
    sp = solve_cable(b, root.sp)
    span = sp.free[1]
    assert volume(b.children["a_b_sheath"].body.shape) == pytest.approx(math.pi * (D / 2) ** 2 * span.length, rel=1e-3)
    for name in ("sp", "z"):
        solved = solve_cable(b, getattr(root, name))
        r = solved.cable.spec.od.value / 2
        alone = sum(f.length for f in solved.free if f.index != 1)
        assert volume(b.children[name].body.shape) == pytest.approx(math.pi * r * r * alone, rel=1e-3), name


def test_the_wiring_weighs_its_members_g_per_m(shared):
    """Sheaths spec principle 3: a sheath weighs what its members' pieces in it would."""
    from aicad.kits.wiring.kernel.solve import solve_cable

    b, root = shared.built, shared.built.part
    want = 0.0
    for c in (root.sp, root.z):
        s = solve_cable(b, c)
        want += c.spec.g_per_m.value / 1000 * (s.free_length + s.held_length)
    got = sum(mass_and_centre([n], shared.profile)[0] for k, n in b.children.items()
              if type(n.part).__name__ in ("Cable", "Sheath"))
    assert got == pytest.approx(want, rel=2e-3)


def test_each_member_enters_its_clip_at_its_lane(shared):
    """Side by side across the clip, (D - d)/2 off the bundle's axis: 3.5mm for the 9mm cable, 4.5mm for the 7mm,
    on the side it breaks out on (from the upright), and on the axis where it runs on in the sheath."""
    from aicad.kits.wiring.kernel.solve import solve_cable

    root = shared.built.part
    offsets = {}
    for c in (root.sp, root.z):
        held = solve_cable(shared.built, c).held
        offsets[c.name] = held[0].way_in.point[1]
        assert held[0].way_out.point[1] == pytest.approx(0.0)  # on into the span they share
        assert held[1].way_in.point[1] == pytest.approx(0.0)
    assert sorted(abs(v) for v in offsets.values()) == pytest.approx([3.5, 4.5])
    assert offsets["sp"] * offsets["z"] < 0  # either side of the axis: sp from +y, z from -y
    assert offsets["sp"] > 0


def test_the_sheath_rules_and_apart_pass_on_the_rig(shared):
    rules = _checks(shared)
    for name in ("cables_ok(a_b_sheath): clear", "cables_ok(a_sheath): clear", "cables_ok(sp): apart",
                 "cables_ok(z): apart", "cables_ok(a_b_sheath): members"):
        assert rules[name].passed, rules[name].message
    assert "16mm bundle" in rules["cables_ok(a_b_sheath): clear"].message
    assert "a_sheath, b_sheath, a_b_sheath hold it" in rules["cables_ok(sp): apart"].message


class Step(Part):
    """A block under the span the cables share: its top 1mm into the bundle's 16mm, 3.5mm under the 9mm cable."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        top = 4.7 + D / 2 - D / 2 + 1.0  # the bundle's bottom (the seat, 4.7mm) plus 1mm
        self.body = Box(30 * mm, 40 * mm, top * mm).at(0 * mm, 0 * mm, 0 * mm)


class Stepped(Shared):
    def build(self):
        super().build()
        self.step = Step()


def test_a_sheath_that_reaches_into_a_part_fails_clear():
    """Daniel: the runs with the sheath must not collide at the new dimensions."""
    result = build(Stepped())
    rules = _checks(result)
    clear = rules["cables_ok(a_b_sheath): clear"]
    assert not clear.passed
    assert "passes into step as built" in clear.message and "16mm bundle" in clear.message, clear.message


class Crossed(Assembly):
    """The two cables from the upright to the base with their terminals swapped across, no clip: they cross."""

    def build(self):
        self.base = SwappedBase()
        self.upright = Upright()
        self.sp = Cable("CF10_4G15C", ends=(self.upright.j1, self.base.t1))
        self.z = Cable("CF10_4X05C", ends=(self.upright.j2, self.base.t2))

    def checks(self):
        yield from cables_ok(self, by=[])


class SwappedBase(Base):
    def build(self):
        self.body = Box(500 * mm, 300 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.t1_frame = Datum.frame(at=(-220 * mm, -30 * mm, 4.5 * mm), normal="+x")
        self.port("t1", self.t1_frame, hardware=FERRULE_15)
        self.t2_frame = Datum.frame(at=(-220 * mm, 30 * mm, 4.5 * mm), normal="+x")
        self.port("t2", self.t2_frame, hardware=FERRULE_05)


def test_two_cables_drawn_into_each_other_fail_apart():
    result = build(Crossed())
    rules = _checks(result)
    for name in ("sp", "z"):
        apart = rules[f"cables_ok({name}): apart"]
        assert not apart.passed, apart.message
        assert "sp's span 0 and z's span 0 reach" in apart.message and "pass them through one clip" in apart.message
    assert not [k for k in result.built.children if k.endswith("_sheath")]  # no clip, no sheath


class Tight(Assembly):
    """Shared's cables through an HT_RB14 (its window 14mm): their 16mm bundle overflows it, each alone fits."""

    def build(self):
        self.base = Base()
        self.upright = Upright()
        self.a = Clip("HT_RB14", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x")
        self.sp = Cable("CF10_4G15C", ends=(self.upright.j1, self.base.t1), via=[self.a])
        self.z = Cable("CF10_4X05C", ends=(self.upright.j2, self.base.t2), via=[self.a])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_bundle_past_its_clip_is_offered_a_split():
    result = build(Tight())
    fits = _checks(result)["cables_ok(a): fits"]
    assert not fits.passed
    assert "split the bundle in two: sp (9mm) stay, z (7mm) move to a clip of their own beside a" in fits.message
    assert 'self.a_2 = Clip("HT_RB14", on=self.base, face="+z", at=xyz(x=60*mm, y=' in fits.message, fits.message
    assert "self.z = Cable(..., via=[self.a_2])" in fits.message


class _C:
    """A cable as `splits` reads it: its spec's od."""

    def __init__(self, name, od):
        self.name = name
        self.spec = type("S", (), {"od": type("Q", (), {"value": od})()})()


def test_splits_prefer_the_most_even_bundle_then_the_fewest_moved():
    cables = [_C("a", 9.0), _C("b", 7.0), _C("c", 7.0), _C("d", 4.0)]
    found = splits(cables, lambda d: d <= 14.0)
    assert found, "some split passes"
    stay, move = found[0]
    ds = [clr.bundle_d([c.spec.od.value for c in g]) for g in (stay, move)]
    assert all(d <= 14.0 for d in ds)
    best = min(max(clr.bundle_d([c.spec.od.value for c in g]) for g in pair) for pair in found)
    assert max(ds) == pytest.approx(best)
    assert stay[0].name == "a"
    assert splits(cables, lambda d: d <= 8.0) == []  # the 9mm cable fits no clip of 8mm


def test_a_sheath_is_in_the_step_and_the_render_but_no_bom_row(shared):
    """Sheaths spec §1: no BOM row of its own (its cables are listed by the metre, its ties are its clips' rows), a
    product in the STEP coloured as a cable, drawn in the render."""
    from aicad.kernel.fab_bom import bom_rows
    from aicad.kernel.render import render
    from aicad.kernel.xcaf import xcaf_bytes

    rows, _ = bom_rows(shared, shared.profile)
    assert not [r for r in rows if "heath" in r.designation], [r.designation for r in rows]
    assert [r for r in rows if "CF10_4G15C cable" in r.designation]
    data, _ = xcaf_bytes(shared.built, None, shared.profile)
    assert b"a_b_sheath" in data
    [view] = render(shared, views=("iso",), size=(200, 150))
    assert view.png[:8] == b"\x89PNG\r\n\x1a\n"


class _Posts(Part):
    """Two terminals far apart either side of `test_spans.Pair`, for a cable of the root's through the pair's
    clips."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 60 * mm, 40 * mm).at(0 * mm, 100 * mm, 0 * mm)
        self.f1 = Datum.frame(at=(400 * mm, 20 * mm, 10 * mm), normal="-x")
        self.port("e", self.f1, hardware=FERRULE_15)
        self.f2 = Datum.frame(at=(-400 * mm, 20 * mm, 10 * mm), normal="+x")
        self.port("t", self.f2, hardware=FERRULE_15)


class Across(Assembly):
    """The pair's own cable through its two clips, and the root's z through them too: one clip carries cables declared
    in two assemblies."""

    def build(self):
        from tests.mech.test_spans import Pair, Plate

        self.plate = Plate()
        self.posts = _Posts()
        self.pair = Pair()
        self.z = Cable("CF10_4G15C", ends=(self.posts.e, self.posts.t), via=[self.pair.a, self.pair.b])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_clip_carrying_cables_of_two_assemblies_lays_its_lanes():
    """Review: the pair's lanes read where the root's cable's stops sit, which the pair can't reach: its lane faces no
    way there, and the build goes on (the root's cable is no member of the pair's sheath: drawn whole, `apart` reads
    it)."""
    result = build(Across())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    rules = _checks(result)
    assert "cables_ok(z): apart" in rules and "cables_ok(pair.sp): apart" in rules
    assert "z" not in [m.name for m in result.built.part.pair.children["a_b_sheath"].members] \
        if "a_b_sheath" in result.built.part.pair.children else True


class _Quiet(Shared):
    def checks(self):
        return ()


class Two(Assembly):
    """Two of W2's rigs, each with a `cables_ok` of its own over the one node."""

    def build(self):
        self.x = _Quiet()
        self.y = _Quiet().at(0 * mm, 400 * mm, 0 * mm)

    def checks(self):
        yield from cables_ok(self.x, by=[])
        yield from cables_ok(self.y, by=[])


def test_two_machines_on_one_node_read_their_own_wiring():
    """Review: each `cables_ok` reads its own cables' wiring, not the first one's."""
    rules = _checks(build(Two()))
    for m in ("x", "y"):
        for name in (f"cables_ok({m}.sp): apart", f"cables_ok({m}.a_b_sheath): clear"):
            assert rules[name].passed, rules[name].message
        assert f"{m}.a_b_sheath" in rules[f"cables_ok({m}.a_b_sheath): clear"].message


class PortBase(Base):
    def build(self):
        super().build()
        self.pf = Datum.frame(at=(150 * mm, 0 * mm, 20 * mm), normal="-x")
        self.port("p", self.pf)


class TightPort(Tight):
    """`Tight` with z through a port of the base before the clip."""

    def build(self):
        self.base = PortBase()
        self.upright = Upright()
        self.a = Clip("HT_RB14", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x")
        self.sp = Cable("CF10_4G15C", ends=(self.upright.j1, self.base.t1), via=[self.a])
        self.z = Cable("CF10_4X05C", ends=(self.upright.j2, self.base.t2), via=[self.base.p, self.a])


def test_a_split_names_a_port_in_via_by_its_path():
    fits = _checks(build(TightPort()))["cables_ok(a): fits"]
    assert not fits.passed
    assert "self.z = Cable(..., via=[self.base.p, self.a_2])" in fits.message, fits.message


class _Sub(Assembly):
    def build(self):
        self.base = Base()
        self.upright = Upright()
        self.a = Clip("HT_RB14", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x")
        self.port("a", self.a)
        for n in ("j1", "j2"):
            self.port(n, getattr(self.upright, n))
        for n in ("t1", "t2"):
            self.port(n, getattr(self.base, n))


class TightAbove(Assembly):
    """`Tight`'s clip in a sub-assembly, the cables the root's."""

    def build(self):
        self.sub = _Sub()
        self.sp = Cable("CF10_4G15C", ends=(self.sub.j1, self.sub.t1), via=[self.sub.a])
        self.z = Cable("CF10_4X05C", ends=(self.sub.j2, self.sub.t2), via=[self.sub.a])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_split_of_a_clip_below_says_where_its_second_goes():
    """Review: the second clip goes in the clip's own assembly, exported, and the cable above names it through it."""
    fits = _checks(build(TightAbove()))["cables_ok(sub.a): fits"]
    assert not fits.passed
    assert ("in _Sub's build(): self.a_2 = Clip(\"HT_RB14\", on=self.base" in fits.message
            and 'self.port("a_2", self.a_2)' in fits.message), fits.message
    assert "self.z = Cable(..., via=[self.sub.a_2])" in fits.message


def test_a_sweep_leaves_sheaths_out(shared):
    """The router's review: a motion's sweep reads a sheath's members, never the sheath (it would meet its own
    members where they break out), as `kernel.units` does."""
    from aicad.mechanism.moving import sweep_units

    root = shared.built.part
    assert [s for s in root.children.values() if isinstance(s, Sheath)]
    assert not [u for u in sweep_units(root) if isinstance(u, Sheath)]

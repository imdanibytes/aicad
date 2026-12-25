"""F1 Task 8 (spec §5, the feasibility study §1.4): a carriage leaves its rail only along it, swept until clear of
the rail's end, so an upright past the rail's end blocks it until the upright is off; a nut leaves along its screw;
a part others stand on is a support."""
from collections import Counter

import pytest

from aicad import Assembly, Box, Cylinder, Part, build, joint, mm, reach
from aicad.kits.mech import Carriage, Rail
from tests.helpers import counted


class Bed(Part):
    """300 x 60 x 10 under z 0, the rail's seat."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(300 * mm, 60 * mm, 10 * mm).at(150 * mm, 0 * mm, -10 * mm)


class Upright(Part):
    """A wall across the rail's line at x = `x`, 10 thick, standing on the bed past the rail's end."""
    process = "cnc"
    material = "aluminium_6061"
    x = 205.0

    def build(self):
        self.body = Box(10 * mm, 60 * mm, 60 * mm).at(self.x * mm, 0 * mm, 0 * mm)


class Slide(Assembly):
    """A 200mm MGN12 from x 0 to 200 on the bed, a carriage at x 100, an upright at x 205 (5mm past the rail's end,
    so a carriage sliding off +x meets it) and one at -15."""
    uprights = True

    def build(self):
        self.bed = Bed()
        self.rail = Rail("MGN12", 200 * mm)
        self.car = Carriage("MGN12H")
        joint(self.rail.top, self.car.rail)  # on the rail's top's middle: x 100
        if self.uprights:
            self.right = Upright()
            self.left = type("L", (Upright,), {"x": -15.0})()


def _verdict(cls, order):
    """`verify`'s verdict on `order` taken off, and its words: the failure's message, or the pass's verified
    state (`states.words`, as reach's message carries it)."""
    from aicad.checks import Reach
    from aicad.kernel import states as S
    r = build(cls(), checks=False)
    node = r.built
    decl = Reach(targets=(), desk=False, name="t", without=tuple(getattr(node.part, k) for k in order))
    v = S.verify(node, decl, r.profile, fixes=False)
    return v, (S.words(node, v.offs) if v.ok else v.result.message)


def test_a_carriage_does_not_lift_off_its_rail():
    v, msg = _verdict(Slide, ["car"])
    assert not v.ok, msg
    assert "car" in msg and "+x past right after" in msg and "-x past left after" in msg, msg
    assert "+z" not in msg, msg


def test_with_an_upright_off_it_slides_off_that_end():
    v, msg = _verdict(Slide, ["right", "car"])
    assert v.ok, msg
    assert "car off" in msg and "along +x" in msg and "clear of rail" in msg, msg


def test_without_uprights_it_slides_off_the_nearer_clear_end():
    class Open(Slide):
        uprights = False

    v, msg = _verdict(Open, ["car"])
    assert v.ok and ("along +x" in msg or "along -x" in msg), msg
    assert "+z" not in msg.split("car off", 1)[1].split(")")[0], msg


def test_the_sweep_runs_until_clear_of_the_rails_end_not_the_carriages_extent():
    from aicad.kernel import states as S
    r = build(Slide(), checks=False)
    g = S.graph(S.view(r.built))
    [gd] = S.guides(r.built, g, S._keys(r.built, r.built.part.car, None), frozenset())
    assert gd.kind == "rail" and abs(gd.axis[0]) == pytest.approx(1.0), gd


def test_a_part_others_stand_on_is_a_support():
    from aicad.kernel import states as S
    r = build(Slide(), checks=False)
    g = S.graph(S.view(r.built))
    assert "bed" in S.supports(r.built, g, frozenset(g.kids)), S.supports(r.built, g, frozenset(g.kids))
    assert "car" not in S.supports(r.built, g, frozenset(g.kids))


def test_reach_states_see_the_guide_too():
    class R(Slide):
        def checks(self):
            yield reach(self.car.screws, without=[self.right])  # the carriage stays: its taps reached from +z

    r = build(R())
    [c] = [c for c in r.checks if c.name.startswith("reach")]
    assert c.passed, c.message


class Nutted(Assembly):
    """An SFU1204 standing along z (0 to 300) with its nut at z 150, a plate across its line at z 320 over the
    screw's top."""

    def build(self):
        from aicad.kits.mech import BallNut, BallScrew

        self.screw = BallScrew("SFU1204", 300 * mm)
        self.nut = BallNut("SFU1204").at(0 * mm, 0 * mm, 150 * mm)
        self.cap = type("Cap", (Part,), {"build": lambda s: setattr(s, "body", Box(80 * mm, 80 * mm, 5 * mm).at(
            0 * mm, 0 * mm, 320 * mm))})()


def test_a_nut_leaves_along_its_screw_until_clear_of_its_end():
    from aicad.checks import Reach
    from aicad.kernel import states as S
    r = build(Nutted(), checks=False)
    g = S.graph(S.view(r.built))
    [gd] = S.guides(r.built, g, frozenset({"nut"}), frozenset())
    assert gd.kind == "screw" and gd.guide == "screw" and abs(gd.axis[2]) == pytest.approx(1.0), gd
    v = S.verify(r.built, Reach(targets=(), desk=False, name="t", without=(r.built.part.nut,)), r.profile,
                 fixes=False)
    assert v.ok, v.result.message
    [off] = v.offs
    # off its lower end (the cap is over the top): past the screw's z 0 from the nut's top, plus CLEAR
    assert off.direction[2] < -0.99 and off.guide == "screw", off
    top = S._span([b for b in S._scene_bodies(r.built, Reach(targets=(), desk=False, name="t"), None,
                                              frozenset())[1] if b.key == "nut"], (0.0, 0.0, 1.0))[1]
    assert off.travel == pytest.approx(top + S.CLEAR), off


class Socket(Part):
    """40 x 30 x 30 from x 0 to 40, a blind Ø8.4 slide bore 20 deep into it from its +x face, on the rod's line."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        from aicad import Holes
        self.body = Box(40 * mm, 30 * mm, 30 * mm).at(20 * mm, 0 * mm, -15 * mm)
        self.bore = Holes(8.4 * mm, 20 * mm).through(self.body.right)


class Socketed(Assembly):
    """A Ø8 rod from x 20 to 80 in the socket's blind bore (its floor at x 20), a wall at x 90 past its free end."""

    def build(self):
        from aicad.kits.mech import Rod
        self.socket = Socket()
        self.rod = Rod(8 * mm, length=60 * mm).at(20 * mm, 0 * mm, 0 * mm, axis="+x")
        self.wall = type("W", (Upright,), {"x": 95.0})()


def test_a_slide_bores_part_stays_an_obstacle_along_its_line():
    """Review: a slide joins any coaxial bore, a blind one too, so a guide that is not a catalogue rail, screw or rod
    (or its block on one) still stands in the way along its line: the rod is not pushed out through the bore's
    floor."""
    from aicad.kernel import states as S
    r = build(Socketed(), checks=False)
    g = S.graph(S.view(r.built))
    [gd] = S.guides(r.built, g, frozenset({"rod"}), frozenset())
    assert gd.kind == "rod" and gd.guide == "socket", gd
    v, msg = _verdict(Socketed, ["rod"])
    assert not v.ok, msg
    assert "+x past wall" in msg and "-x past socket" in msg, msg


def test_a_pattern_of_sub_assemblies_stands_for_every_part_in_it():
    """#178: a pattern's own instances were taken for its units, so none of a patterned sub-assembly's parts went."""
    from types import SimpleNamespace

    from aicad import Assembly, Box, Part, mm
    from aicad.kernel import access, states
    from aicad.kernel.evaluate import evaluate

    class Leaf(Part):
        def build(self):
            self.b = Box(10 * mm, 10 * mm, 10 * mm)

    class Sub(Assembly):
        def build(self):
            self.leaf = Leaf()

    class Root(Assembly):
        def build(self):
            self.subs = Sub().at_each([(0 * mm, 0 * mm, 0 * mm), (20 * mm, 0 * mm, 0 * mm)])

    root = evaluate(Root())
    decl = SimpleNamespace(without=(root.part.subs,), path="root", name="reach", source=None)
    every = {"subs[0]", "subs[1]", "subs[0].leaf", "subs[1].leaf"}
    assert states._keys(root, root.part.subs, decl) == access._left_out(root, decl) == every
    assert access._left_out(root, decl, leaves=False) == {"subs[0]", "subs[1]"}


def test_a_body_nearing_another_at_a_slant_is_stepped_by_the_sweeps_step(monkeypatch):
    """#297: a round pin that only just catches another it passes (as the wires of two linked rings do) closed the last of
    its way in ever smaller steps, a distance each."""
    from aicad.kernel import states

    class Pin(Part):
        def build(self):
            self.body = Cylinder(5 * mm, 10 * mm)

    class Lid(Part):
        def build(self):
            self.body = Box(80 * mm, 80 * mm, 2 * mm)

    class Caged(Assembly):
        def build(self):
            self.a = Pin()
            self.east = Pin().at(12 * mm, 9.9 * mm, 0 * mm)
            self.north = Pin().at(-9.9 * mm, 12 * mm, 0 * mm)
            self.west = Pin().at(-12 * mm, -9.9 * mm, 0 * mm)
            self.south = Pin().at(9.9 * mm, -12 * mm, 0 * mm)
            self.lid = Lid().at(0 * mm, 0 * mm, 11 * mm)
            self.floor = Lid().at(0 * mm, 0 * mm, -3 * mm)

    steps = Counter()
    counted(monkeypatch, steps, states, "_extrema")
    v, msg = _verdict(Caged, ["a"])
    assert not v.ok and all(f"past {b}" in msg for b in ("east", "north", "west", "south")), msg
    assert steps["_extrema"] <= 100, steps  # 60; 336 before

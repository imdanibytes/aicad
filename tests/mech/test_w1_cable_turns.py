"""One cable through a drag chain (W1 spec §3, §4, §5): declared once its assembly is placed, solved as free spans
(arc-line-arc at k·d) and the chain's own length, drawn as a circle swept along each piece, and re-solved by `turns`
at every step: a free span that meets a part fails there, and nothing it sits on, nor its chain, is swept against it.
The bench: a carriage over a 300mm stroke, an IGUS_08_20_R38 under it on its tray (the base), a CF10_4X05C from a
junction on the carriage into the chain's moving bracket, out of its fixed one along the base to a clip and on to a
box's terminal."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, evaluate, mm
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.parts import DragChain
from aicad.parts.cables import Cable

LIFT = 20 * mm  # the chain's tray's top


class Base(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 200 * mm, 20 * mm)
        self.clip_frame = Datum.frame(at=(-100 * mm, 0 * mm, LIFT + 9.65 * mm), normal="-x")
        self.port("clip", self.clip_frame)


class Terminal(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 40 * mm)
        self.end_frame = Datum.frame(at=(20 * mm, 0 * mm, 9.65 * mm), normal="+x")
        self.port("end", self.end_frame)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm)
        # the junction 120mm short of the chain's moving bracket, level with it, the run going on along +x
        self.join_frame = Datum.frame(at=(-120 * mm, 0 * mm, -94.35 * mm), normal="+x")
        self.port("join", self.join_frame)


class Post(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 60 * mm)


class Bench(Assembly):
    post_y: Length = 200 * mm  # a post far off the cable; 60mm puts it across the clip-to-box span

    def build(self):
        self.base = Base()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.base).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Carriage().at(0 * mm, 0 * mm, 200 * mm)
        self.box = Terminal().at(-240 * mm, 60 * mm, LIFT)
        self.post = Post().at(-160 * mm, self.post_y, LIFT)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])
        self.cable = Cable("CF10_4X05C", ends=(self.carriage.join, self.box.end), via=[self.chain, self.base.clip])

    def checks(self):
        yield mech.turns(self, self.slide)


@pytest.fixture(scope="module")
def bench():
    part = Bench()
    return part, evaluate(part)


def test_a_cable_is_solved_once_its_assembly_is_placed(bench):
    """Spec §4: the junction's span into the moving bracket and the fixed bracket's to the clip are rigid (k_fixed,
    5·7 = 35mm); the chain section is the chain's length, 320mm; the body is a circle of its od along it all."""
    from aicad.kernel.cables import solve_cable

    part, built = bench
    solved = solve_cable(built, part.cable)
    assert [(f.a, f.b, f.radius, f.moving) for f in solved.free] == [
        ("carriage.join", "chain.moving", 35.0, False), ("chain.fixed", "base.clip", 35.0, False),
        ("base.clip", "box.end", 35.0, False)]
    assert solved.chain_length == pytest.approx(320) and solved.sections[0].enter == "moving"
    assert solved.free[1].length == pytest.approx(100)  # out of the fixed bracket straight along -x to the clip
    body = built.children["cable"]
    total = solved.free_length + solved.chain_length
    assert volume(body.shape) == pytest.approx(math.pi * 3.5 ** 2 * total, rel=1e-6)
    assert {t.role for t in body.body.table.all_tags()} == {"span0", "span1", "span2", "chain0"}


def test_turns_re_solves_it_at_every_step(bench):
    [check] = build(Bench()).checks
    assert check.passed and "(cable, chain re-solved at every step)" in check.message, check.message


def test_a_free_span_that_meets_a_part_fails_where_it_meets_it():
    """Spec §4: swept against everything but what it sits on and its chain: a post across the clip-to-box span."""
    [check] = build(Bench(post_y=40 * mm)).checks
    assert not check.passed and "bench.cable and bench.post touch or overlap" in check.message, check.message


def test_the_chain_section_keeps_its_length_at_every_step(bench):
    """Spec §4, §10: the in-chain length is DragChain.length at every step; the junction's span rides with the
    carriage."""
    from aicad.kernel.cables import solve_cable
    from aicad.kernel.measure import _step_moves

    part, built = bench
    sweep = mech.turns(part, part.slide)
    lengths = set()
    for _, motions in sweep.steps:
        solved = solve_cable(built, part.cable, _step_moves(built, sweep, motions))
        assert solved.chain_length == pytest.approx(320)
        lengths.add(round(solved.free[0].length, 6))
    assert len(lengths) == 1


def test_a_cable_on_one_carriage_is_solved_once_and_moved(monkeypatch):
    """Spec §5: a cable whose ends one motion moves is moved whole, solved once for the stroke (the memo by its
    holders' relative translations), and a junction joins it to the chain's cable (the run goes on through it)."""
    from aicad.kernel import cables

    class Riding(Bench):
        def build(self):
            super().build()
            self.carriage_b = Carriage().at(0 * mm, 0 * mm, 260 * mm)
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                    carried=[self.carriage_b], chains=[self.chain])
            self.hop = Cable("CF9_4X05", ends=(self.carriage_b.join, self.carriage.join))

    calls = []
    real = cables.solve_cable
    monkeypatch.setattr(cables, "solve_cable", lambda node, cable, *a, **k: calls.append(cable.name) or
                        real(node, cable, *a, **k))
    [check] = build(Riding()).checks
    assert check.passed, check.message
    assert calls.count("hop") == 2, calls.count("hop")  # the build's, then one for the whole stroke (moved after)

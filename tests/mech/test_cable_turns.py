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
from aicad.kits.cnc import DragChain
from aicad.kits.wiring.cables import Cable
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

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
        yield mech.turns_ok(self, self.slide)


@pytest.fixture(scope="module")
def bench():
    part = Bench()
    return part, evaluate(part)


def test_a_cable_is_solved_once_its_assembly_is_placed(bench):
    """Spec §4: the junction's span into the moving bracket and the fixed bracket's to the clip are rigid (k_fixed,
    5·7 + 3.5 = 38.5mm: W2 spec §6, k·d + d/2); the chain section is the chain's length, 320mm; the body is a circle
    of its od along it all."""
    from aicad.kits.wiring.kernel.solve import solve_cable

    part, built = bench
    solved = solve_cable(built, part.cable)
    assert [(f.a, f.b, f.radius, f.moving) for f in solved.free] == [
        ("carriage.join", "chain.moving", 38.5, False), ("chain.fixed", "base.clip", 38.5, False),
        ("base.clip", "box.end", 38.5, False)]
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
    """Spec §4, §10: the in-chain length is DragChain.length at every step: its drawn neutral line's pieces, summed,
    are igus' S/2 + K in whole links (W1 fix batch 4, the final review's I3 (c): `chain_length` is the chain's own
    constant, so comparing it with 320 compared a constant with itself), from the moving bracket's place at that step
    to the fixed bracket's; the junction's span rides with the carriage."""
    from aicad.kits.wiring.kernel.solve import solve_cable
    from aicad.kernel.evaluate import port_frame
    from aicad.kernel.measure import _step_moves

    part, built = bench
    spec = part.chain.spec
    links = math.ceil((300 / 2 + spec.k.value) / spec.pitch.value - 1e-9)  # igus: L = S/2 + K, whole links
    sweep = mech.turns_ok(part, part.slide)
    fixed, moving = (port_frame(built, part.chain.ports[end]).origin for end in ("fixed", "moving"))
    lengths, places = set(), set()
    for _, motions in sweep.steps:
        moves = _step_moves(built, sweep, motions)
        solved = solve_cable(built, part.cable, moves)
        [section] = solved.sections
        travel = moves.get("carriage").TranslationPart().X() if moves.get("carriage") is not None else 0.0
        assert sum(p.length for p in section.pieces) == pytest.approx(links * spec.pitch.value)
        assert section.way_in.point == pytest.approx((moving[0] + travel, moving[1], moving[2]))  # with the carriage
        assert section.way_out.point == pytest.approx(tuple(fixed))
        places.add(round(section.way_in.point[0], 6))
        lengths.add(round(solved.free[0].length, 6))
    assert len(lengths) == 1 and len(places) == len(sweep.steps) > 1


class Leg(Part):
    """A table's leg, 20 x 20 x 50, its foot at its placed z."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 50 * mm)


class Floor(Part):
    """400 x 400 x 10 (z 0 to 10), a cable's ends d/2 (3.5mm) over it at x ±150, n along x: a CF10_4X05C lies on it."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 400 * mm, 10 * mm)
        self.a_frame = Datum.frame(at=(-150 * mm, 0 * mm, 13.5 * mm), normal="+x")
        self.port("a", self.a_frame)
        self.b_frame = Datum.frame(at=(150 * mm, 0 * mm, 13.5 * mm), normal="-x")
        self.port("b", self.b_frame)


class Snag(Assembly):
    """A table's leg on a slide along y over a cable lying still on the floor (W1 spec §10.3): its foot at `leg_z`,
    5mm under the cable's top (17mm) at 12mm."""

    pos: Length = 100 * mm
    leg_z: Length = 12 * mm
    leg_x = 0.0

    def build(self):
        self.floor = Floor()
        self.table = Leg().at(self.leg_x * mm, self.pos, self.leg_z)
        self.slide = mech.Slide(self.table, along="+y", range=(-150 * mm, 150 * mm), at=self.pos)
        self.cable = Cable("CF10_4X05C", ends=(self.floor.a, self.floor.b))

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def test_a_moving_table_snags_a_still_cable_where_its_leg_crosses_it():
    """Spec §10.3, the final review's I3 (a): a moving table's leg over a cable lying still on the floor; turns fails
    where the leg first reaches the cable, -13.48mm (the leg's face, 10mm off its centre, at the cable's side, 3.5mm
    off its line), and a leg 5.5mm higher passes 0.5mm over it."""
    [snag] = build(Snag()).checks
    assert not snag.passed and "at table at -13.4766mm, snag.table and snag.cable touch or overlap" in \
        snag.message, snag.message
    [over] = build(Snag(leg_z=17.5 * mm)).checks
    assert over.passed and "closest snag.table and snag.cable, 0.5mm" in over.message, over.message


def test_a_cable_turns_runs_into_is_told_where_to_add_a_clip_or_which_to_move():
    """W1 fix batch 4 (the after-probe's smaller frictions): a turns failure on a cable said where it touched and to
    shorten the stroke or move the part, not what to do with the cable. It names the cable's span nearest the
    contact, to route with a clip, and the stop of it nearest there to move (the leg near floor.b)."""
    [snag] = build(type("Near", (Snag,), {"leg_x": 120.0})()).checks
    assert not snag.passed and "; near.cable is a cable: add a clip (a port in via=) to route its span 0 (floor.a to " \
        "floor.b) round near.table, or move floor.b, the stop of it nearest where they meet" in snag.message, \
        snag.message


def test_a_cable_on_one_carriage_is_solved_once_and_moved(monkeypatch):
    """Spec §5: a cable whose ends one motion moves is moved whole, solved once for the stroke (the memo by its
    holders' relative translations), and a junction joins it to the chain's cable (the run goes on through it)."""
    from aicad.kits.wiring.kernel import solve as cables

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

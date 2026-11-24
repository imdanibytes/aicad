"""A cable's waypoints at any depth (W1 spec §3): the feasibility's machine as a test. The root holds X (placed
axis="-y"), X holds Z (turned 90deg on X's plate) and a drag chain on its bed; a cable runs from a port Z's plate
forwards up through X to a board on the root, through X's chain. At the root's `turns` steps and at `Slide.to()`
poses its waypoints land where a rebuild with those positions puts them; keyed by the forwarding assembly the
forwarded port would stay put, and read through its Roll the chain's moving bracket would be 75mm off (both pinned
as the bugs they were). The gate: a waypoint behind an unexported child is `bad-cable` in A1's words; a frame port
forwarded level by level passes. Junctions, the declaration's refusals, reach at a pose, and a swing."""
import math

import pytest

from aicad import A, Assembly, Box, Datum, Length, Part, build, deg, evaluate, mm, reach
from aicad.checks import combine
from aicad.core.part import port_origin
from aicad.cables.kernel.solve import solve_cable, stop_way
from aicad.kernel.measure import _step_moves
from aicad.kernel.units import rel
from aicad.kits import mech
from aicad.kits.mech.checks import _grid_step
from aicad.parts import Cable, CableError
from aicad.kits.cnc import DragChain
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


class Block(Part):
    process = "none"
    material = "aluminium_6061"
    l: Length = 50 * mm
    w: Length = 50 * mm
    h: Length = 10 * mm

    def build(self):
        self.body = Box(self.l, self.w, self.h)
        self.lead_frame = Datum.frame(at=(0 * mm, self.w / 2, self.h / 2), normal="+y")
        self.port("lead", self.lead_frame)


class Inner(Assembly):
    pos: Length = 0 * mm

    def build(self):
        self.bed = Block(l=200 * mm, w=60 * mm, h=10 * mm)
        self.plate = Block(l=60 * mm, w=60 * mm, h=10 * mm).at(self.pos, 0 * mm, 10 * mm)
        self.slide = mech.Slide(self.plate, along="+x", range=(-40 * mm, 40 * mm), at=self.pos)
        self.port("travel", self.slide)
        self.port("plate", self.plate)
        self.port("bed", self.bed)
        self.port("lead_fwd", self.plate.lead)


class Outer(Assembly):
    pos: Length = 0 * mm
    z_pos: Length = 0 * mm
    private = False  # a cable of its own reading Z's bed (Inner exports it)

    def build(self):
        self.bed = Block(l=500 * mm, w=80 * mm, h=20 * mm)
        self.plate = Block(l=120 * mm, w=120 * mm, h=10 * mm).at(self.pos, 0 * mm, 20 * mm)
        self.z = Inner(pos=self.z_pos).at(self.pos, 0 * mm, 30 * mm, turn=90 * deg)
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, position=self.pos, tray=self.bed).at(
            0 * mm, -60 * mm, 20 * mm)
        self.slide = mech.Slide(self.plate, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                carried=[self.z], chains=[self.chain])
        self.port("travel", self.slide)
        self.port("ztravel", self.z.travel)
        self.port("plate", self.plate)
        self.port("z", self.z)
        self.port("chain", self.chain)
        self.port("lead_fwd", self.z.lead_fwd)
        if self.private:
            self.hop = Cable("CF9_4X05", ends=(self.z.bed.lead, self.plate.lead))


class Root(Assembly):
    x_pos: Length = 0 * mm
    z_pos: Length = 0 * mm
    deep = False  # the cable starts at x.z.bed.lead, which X does not export
    outer = Outer

    def build(self):
        self.base = Block(l=600 * mm, w=600 * mm, h=10 * mm)
        self.x = self.outer(pos=self.x_pos, z_pos=self.z_pos).at(10 * mm, 50 * mm, 100 * mm, axis="-y")
        self.board = Block(l=80 * mm, w=60 * mm, h=5 * mm).at(-200 * mm, -200 * mm, 10 * mm)
        start = self.x.z.bed.lead if self.deep else self.x.lead_fwd
        self.cable = Cable("CF10_4X05C", ends=(start, self.board.lead), via=[self.x.chain])


@pytest.fixture(scope="module")
def machine():
    root = Root()
    return root, evaluate(root)


POSES = [(-150.0, -40.0), (150.0, 40.0), (75.0, -10.0)]


def _rebuilt(root, x, z, plan):
    """The machine rebuilt at x, z (the `-o` way), its cable solved under the built machine's plan (the bracket it
    enters by is read as built, Decision 9: a rebuild elsewhere would read its own)."""
    import dataclasses

    again = Root(x_pos=x * mm, z_pos=z * mm)
    built = evaluate(again)
    old, new = id(root.x.chain), id(again.x.chain)
    same = dataclasses.replace(plan, enter={new: plan.enter[old]}, slot={new: plan.slot[old]})
    return solve_cable(built, again.cable, None, same)


def _ways(solved) -> list:
    out = []
    for f in solved.free:
        out += [f.way_a, f.way_b]
    return out


@pytest.mark.parametrize("x, z", POSES)
def test_at_turns_steps_the_waypoints_land_where_a_rebuild_puts_them(machine, x, z):
    """Spec §3, §10: a forwarded port (twice), X's chain's brackets, the board's port, at the root's grid steps."""
    from aicad.cables.kernel.solve import cable_plan

    root, built = machine
    sweep = mech.turns_ok(root, [root.x.travel, root.x.ztravel])
    slides = [root.x.travel.ref, root.x.ztravel.ref]
    moves = _step_moves(built, sweep.sweeps[0], _grid_step(slides, (x, z))[1])
    plan = cable_plan(built, root.cable)
    swept = solve_cable(built, root.cable, moves, plan)
    rebuilt = _rebuilt(root, x, z, plan)
    for got, want in zip(_ways(swept), _ways(rebuilt)):
        assert got.point == pytest.approx(want.point, abs=1e-6) and got.direction == pytest.approx(want.direction)
    assert swept.chain_length == pytest.approx(rebuilt.chain_length) == pytest.approx(320)


def test_at_slide_to_poses_too(machine):
    from aicad.cables.kernel.solve import cable_plan

    root, built = machine
    moved = combine([root.x.travel.to(150 * mm), root.x.ztravel.to(40 * mm)])
    sweep = mech.turns_ok(root, [root.x.travel, root.x.ztravel])
    swept = solve_cable(built, root.cable, _step_moves(built, sweep.sweeps[0], moved.moves),
                        cable_plan(built, root.cable))
    rebuilt = _rebuilt(root, 150, 40, cable_plan(built, root.cable))
    for got, want in zip(_ways(swept), _ways(rebuilt)):
        assert got.point == pytest.approx(want.point, abs=1e-6)


def test_keyed_by_its_owner_a_forwarded_port_would_not_move(machine):
    """The bug W1 avoids (R1 batch 9's for belts): a forwarded port's owner is the assembly forwarding it, which no
    step moves; its origin's part is what moves."""
    root, built = machine
    sweep = mech.turns_ok(root, [root.x.travel, root.x.ztravel])
    moves = _step_moves(built, sweep.sweeps[0], _grid_step([root.x.travel.ref, root.x.ztravel.ref], (150.0, 40.0))[1])
    port = root.x.lead_fwd
    assert moves.get(rel(built, port.owner)) is None
    assert moves.get(rel(built, port_origin(port).owner)) is not None


def test_read_through_its_roll_a_chains_moving_bracket_would_be_75mm_off(machine):
    """The bug W1 avoids: `moves.get(chain)` is the chain's Roll, half the travel; the bracket goes with the
    carriage, `moves.rolls`' whole travel."""
    root, built = machine
    sweep = mech.turns_ok(root, [root.x.travel, root.x.ztravel])
    moves = _step_moves(built, sweep.sweeps[0], _grid_step([root.x.travel.ref, root.x.ztravel.ref], (150.0, 0.0))[1])
    half = moves.get("x.chain").TranslationPart()
    rigid, travel = moves.rolls["x.chain"]
    assert math.hypot(half.X(), half.Y(), half.Z()) == pytest.approx(75)
    assert math.hypot(*travel) == pytest.approx(150)


def test_a_cables_ends_and_clips_are_used_ports():
    """A port a cable runs from, to or through is used, as a belt's are (the unused-port lint: the router's prototype
    reported its tray's terminals and the upright's clips as joined by nothing)."""
    from aicad import build
    build = swept_in_full(build)  # check levels: the certified sweep

    result = build(Root())
    unused = {d.path for d in result.diagnostics if d.code == "unused-port"}
    assert not unused & {"root.board.lead", "root.x.lead_fwd"}, unused  # the cable's two ends


def test_the_gate_refuses_a_waypoint_behind_an_unexported_child():
    """Spec §3: A1's exact refusal, at the Cable's line."""
    result = build(type("Deep", (Root,), {"deep": True})())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and "x.z.bed is inside x, which does not export it: add " \
        "self.port(\"z_bed\", self.z.bed) in Outer.build()" in error.message, error.message


def test_the_gate_passes_a_port_forwarded_level_by_level_and_a_childs_own_export():
    """x.lead_fwd (Inner forwards plate.lead, Outer forwards z.lead_fwd) passes at the root; a cable of X's own reads
    z.bed, which Inner exports."""
    private = type("PrivateOuter", (Outer,), {"private": True})
    result = build(type("Private", (Root,), {"outer": private})())
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    inner = build(private())
    assert not [d for d in inner.diagnostics if d.level == "error"], inner.diagnostics


@pytest.mark.parametrize("make, words", [
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.a.body.top)), "a cable's end 1 is a frame port"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), via=[s.a]), "via lists the clips (frame ports) and drag "
                                                                         "chains"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), via=[s.chain, s.chain]),
     "is in via twice: a cable rides a chain once, from one bracket to the other: list it once in via="),
    # W1 fix batch 4 (final review m6): a part, a face, given for a port, named as such, not as Python's repr
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b)), "got b, a part, not a port: give one of its frame ports "
                                                        "(b.lead)"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.a.body.top)), "got a.body.top, a face, not a port: give a "
                                                                 "Datum.frame port on that part"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), via=[s.b]), "got b, a part, not a port: give one of its "
                                                                        "frame ports (b.lead)"),
    # the after-probe's stuck point 4: a parameter named like the port it shadows
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.sw.lead)),
     "got 1mm, sw's parameter lead, not its port lead: a parameter named like a port shadows it (sw.lead reads the "
     "parameter): rename the parameter"),
    (lambda s: Cable("LEAD_23HS22", ends=(s.a.lead, s.b.lead), via=[s.chain]),
     "LEAD_23HS22 is not chain-rated (StepperOnline 23HS22-2804S drawing (oyostepper.com's copy, its sister store's): a "
     "plain lead): end it at a port on the carriage before the chain's moving bracket (a terminal, hardware=JST_XH), "
     "and run a chain cable (CF10_4X05C) from there through the chain: two Cables"),
    (lambda s: Cable("NOPE", ends=(s.a.lead, s.b.lead)), "Cable 'NOPE': aicad.parts has CF9_3X014"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), slack=1.5), "slack is the share added to the free spans"),
    # W1 fix batch 4 (final review m11): an infinite current printed "infA" in the current line
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), current=float("inf") * A),
     "current is the current through it, a finite one (current=2.8*A), got infA"),
    # W1 fix batch 5 (cable-probe b: current= took a bare number, no unit)
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), current=10.4),
     "current is the current through it, in amps: current=10.4*A (from aicad import A), got 10.4"),
])
def test_the_declarations_refusals(make, words):
    class Bench(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(200 * mm, 0 * mm, 0 * mm)
            self.sw = Switch().at(0 * mm, 100 * mm, 0 * mm)
            self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm).at(0 * mm, 200 * mm, 0 * mm)
            self.cable = make(self)

    result = build(Bench())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and words in error.message, error.message
    assert " object at 0x" not in error.message and "Ref(" not in error.message, error.message


class Switch(Block):
    """A block with a parameter `lead`, which shadows its port `lead` (the after-probe's limit switch)."""

    lead: Length = 1 * mm


def test_a_catalogue_constant_given_as_an_end_is_no_shadowed_port():
    """W1 fix batch 5 (the fix-batch-4 re-review's minor 4): the shadowing read matched by identity alone, so M3 given
    as an end beside a child whose `bolt: Bolt = M3` holds the same object read as "pcb's parameter bolt ... rename
    the parameter", and pcb has no port bolt. Only a Length or Angle parameter shadows a port."""
    from aicad import Bolt, M3

    class Pcb(Block):
        bolt: Bolt = M3

    class Bench(Assembly):
        def build(self):
            self.a = Block()
            self.pcb = Pcb().at(200 * mm, 0 * mm, 0 * mm)
            self.cable = Cable("CF9_4X05", ends=(self.a.lead, M3))

    [error] = [d for d in build(Bench()).diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and "got Bolt(M3)" in error.message, error.message
    assert "rename the parameter" not in error.message and "parameter bolt" not in error.message, error.message


class Enclosing(Assembly):
    """A cable declared in `inner` whose end is a port of `a`, the root's own part: outside the assembly that
    declares it (the final review's m6: it passed the gate and failed as "not part of enclosing.inner")."""

    def build(self):
        self.a = Block().at(0 * mm, 100 * mm, 0 * mm)
        a = self.a

        class Inner(Assembly):
            def build(self):
                self.x = Block()
                self.cable = Cable("CF9_4X05", ends=(self.x.lead, a.lead))

        self.inner = Inner()


def test_a_waypoint_outside_the_cables_assembly_is_refused_naming_the_fix():
    [error] = [d for d in build(Enclosing()).diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and "enclosing.a is not below enclosing.inner, the assembly that declares " \
        "cable: declare the Cable in Enclosing.build(), an assembly every end, clip and chain of it is below" in \
        error.message, error.message


def test_a_junction_joins_one_cables_end_to_anothers_start():
    """Decision 7: the run goes on through a junction along its n; two cables both starting there are refused."""
    class Joined(Assembly):
        both = False

        def build(self):
            self.a, self.b, self.c = Block(), Block().at(200 * mm, 0 * mm, 0 * mm), Block().at(400 * mm, 0 * mm, 0 * mm)
            self.lead = Cable("CF9_4X05", ends=(self.a.lead, self.b.lead))
            self.ext = Cable("CF9_4X05", ends=(self.b.lead if not self.both else self.a.lead, self.c.lead))

    from aicad.cables.kernel.solve import cable_plan

    part = Joined()
    built = evaluate(part)
    assert cable_plan(built, part.lead).arrive == 1 and cable_plan(built, part.ext).arrive == -1
    result = build(type("Both", (Joined,), {"both": True})())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert "joins both.lead and both.ext, which both start there: a junction joins the end of one" in error.message


class Arm(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 10 * mm, 10 * mm).at(40 * mm, 0 * mm, 0 * mm)
        self.pivot_frame = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.tip_frame = Datum.frame(at=(80 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("pivot", self.pivot_frame)
        self.port("tip", self.tip_frame)


class Swinging(Assembly):
    def build(self):
        self.base = Block(l=40 * mm, w=40 * mm, h=10 * mm).at(0 * mm, -100 * mm, 0 * mm)
        self.arm = Arm().at(0 * mm, 0 * mm, 20 * mm)
        self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, 30 * deg))
        self.cable = Cable("CF9_4X05", ends=(self.arm.tip, self.base.lead))

    def checks(self):
        yield mech.turns_ok(self, self.swing)


def test_a_swing_re_solves_a_cable_on_its_part():
    """Spec §4: a cable whose end a swing turns is re-solved at every step of its sweep."""
    [check] = build(Swinging()).checks
    assert check.passed and "cable re-solved at every step" in check.message, check.message


def test_reach_at_a_pose_poses_the_cable(machine):
    """Spec §4: `reach(at=)` builds a cable whose holders the pose moves where they put it."""
    from types import SimpleNamespace

    from aicad.kernel.access import _moved_belts
    from aicad.kernel.measure import _Bands
    from aicad.kernel.faces import bounds

    root, built = machine
    moved = root.x.travel.to(150 * mm)
    moves = _step_moves(built, SimpleNamespace(label="pose", source=None), moved.moves)
    cables = _moved_belts(built, moves)
    assert [c.path for c in cables] == ["root.cable"]
    pose = SimpleNamespace(belts=cables, steps=[("pose", ())], between=None, source=None)
    unit, _ = _Bands(built, pose, hold=False).placed("cable", moves, ("step", 0))
    still, _ = _Bands(built, pose, hold=False).placed("cable", {}, ("step", 0))
    assert bounds(unit.shape) != pytest.approx(bounds(still.shape))

"""A drag chain's mounts (W1 Task 9b): a part jointed to its bracket port (`chain.fixed` or `chain.moving`) is its
mount, read from the joint graph (`DragChain.mounts`). `turns` proves a mount clear of the chain's whole sweep once,
from its bracket (the chain's runs and bend as they go past it), and leaves it out of the steps, as it does the
chain's tray: a riser 0.01mm from the chain's end (its ports' gap) cost the sweep a chain rebuild at every bisection
(the router's Decision 30: 223s cold). W1 fix batch 5 (cable-probe b: a riser placed by .at() under the moving
bracket cost 10,305 chain rebuilds): a part touching a bracket's box as built (`kernel.chains.bracket_box`) and moving
with it is a mount too. A part near the chain but not at a bracket, a mount that reaches under its run, or one another
motion moves, is swept step by step as before."""
import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, joint, mm
from aicad.kernel import measure
from aicad.kits import mech
from aicad.parts import DragChain

LIFT = -9.65 * mm  # the chain's lower run's pitch line on z = 0 (as test_r1_chains places it)


class Beam(Part):
    """The chain's tray: its top at the chain's underside."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(500 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, LIFT - 20 * mm)


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(40 * mm, 60 * mm, 10 * mm)


class Riser(Part):
    """A block on a bracket's port (`seat`, n +x: the joint faces it to the chain's -x): `back` along -x from it,
    `ahead` past it under the chain's run, from `drop` under the run's section (its underside: the port is at its
    middle, 9.65mm up) to `rise` over that."""

    process = "cnc"
    material = "aluminium_6061"
    back: Length = 30 * mm
    ahead: Length = 0 * mm
    drop: Length = 40 * mm
    rise: Length = 0 * mm

    def build(self):
        self.body = Box(self.back + self.ahead, 28.2 * mm, self.drop + self.rise).at(
            (self.ahead - self.back) / 2, 0 * mm, -9.65 * mm - self.drop)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("seat", self.seat_frame)


class Foot(Riser):
    """A block under the fixed bracket, on the beam: from the beam's top up to the chain's lower run's top."""

    drop: Length = 9.65 * mm
    rise: Length = 9.65 * mm


class Bench(Assembly):
    """A carriage over a 300mm stroke, its R38 chain's lower run on a beam (its tray), its fixed end at x = 0 and its
    moving end built at mid-stroke over it (z 76). `how` places the riser: "moving" jointed to the moving bracket and
    carried by the slide, "fixed" jointed to the fixed bracket (a `Foot`), "still" jointed to the moving bracket but
    carried by nothing, "at" placed where "moving" puts it by `.at()` (no joint). `riser_args` its other sizes."""

    how = "moving"
    riser_kind = Riser
    riser_args: dict = {}
    ahead: Length = 0 * mm

    def build(self):
        self.beam = Beam()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.riser = self.riser_kind(ahead=self.ahead, **self.riser_args)
        if self.how == "at":
            self.riser.at(0 * mm, 0 * mm, 76 * mm)
        else:
            joint(self.chain.fixed if self.how == "fixed" else self.chain.moving, self.riser.seat)
        carried = [self.riser] if self.how in ("moving", "at") else []
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                carried=carried, chains=[self.chain])

    def checks(self):
        yield mech.turns(self, self.slide)


@pytest.fixture
def probes(monkeypatch):
    """Each pair the sweep bisects (`measure._probe`, the continuous refinement's reading between steps), by its two
    paths, and how many times it is read."""
    seen: dict = {}
    real = measure._probe

    def counted(node, decl, ux, uy, x, y, *args, **kwargs):
        at = real(node, decl, ux, uy, x, y, *args, **kwargs)
        key = frozenset((x.part.path, y.part.path))
        seen.setdefault(key, 0)

        def read(t):
            seen[key] += 1
            return at(t)

        return read

    monkeypatch.setattr(measure, "_probe", counted)
    return seen


def _turns(kind, **params):
    result = build(kind(**params))
    [c] = [c for c in result.checks if c.name.startswith("turns")]
    return c, result


def _bench(**attrs):
    return type("Bench", (Bench,), attrs)


def test_a_riser_on_the_moving_bracket_is_its_chains_mount(probes):
    """The riser jointed to the moving bracket stands beyond its port (the chain's end 0.01mm short of it), carried
    with it: proved clear of the chain's whole sweep once and never read between the steps."""
    c, result = _turns(Bench)
    chain = result.built.children["chain"].part
    assert [(end, part.path) for end, part in chain.mounts] == [("moving", "bench.riser")]
    assert c.passed, c.message
    assert "riser holds chain's moving bracket, clear of the chain's whole sweep past it (measured once)" in \
        c.message, c.message
    assert frozenset(("bench.chain", "bench.riser")) not in probes, probes


def test_a_mount_on_the_fixed_bracket(probes):
    """A foot jointed to the fixed bracket, on the beam: the upper run passes over it at the stroke's -x half."""
    c, result = _turns(_bench(how="fixed", riser_kind=Foot))
    chain = result.built.children["chain"].part
    assert [(end, part.path) for end, part in chain.mounts] == [("fixed", "bench.riser")]
    assert c.passed and "riser holds chain's fixed bracket, clear of the chain's whole sweep past it (measured " \
        "once)" in c.message, c.message
    assert frozenset(("bench.chain", "bench.riser")) not in probes, probes


def test_a_block_placed_on_the_bracket_is_its_mount_as_one_jointed_is(probes):
    """W1 fix batch 5 (cable-probe b: its riser, placed by .at() under the moving bracket and carried with the
    carriage, cost the root's turns 10,350 chain rebuilds): a part that touches a bracket's box as built
    (`kernel.chains.bracket_box`) and moves with it is the chain's mount, as one jointed to the port is: proved
    clear once and never read between the steps."""
    c, result = _turns(_bench(how="at"))
    assert result.built.children["chain"].part.mounts == ()  # no joint: its touch says it
    assert c.passed, c.message
    assert "riser holds chain's moving bracket, clear of the chain's whole sweep past it (measured once)" in \
        c.message, c.message
    assert frozenset(("bench.chain", "bench.riser")) not in probes, probes


def test_a_block_touching_the_bracket_that_reaches_into_the_run_fails_where_it_hits():
    """The same block placed by .at() 2mm into the upper run's end: its mount's proof fails, so it is swept as any
    part, meets the chain as built, and says what a mount may be."""
    c, result = _turns(_bench(how="at"), ahead=2 * mm)
    assert result.built.children["chain"].part.mounts == ()
    assert not c.passed, c.message
    assert c.message.startswith("at carriage at -150mm, bench.chain and bench.riser touch or overlap"), c.message
    assert "riser is chain's mount (touching its moving bracket as built): a mount stands beyond the bracket's " \
        "port" in c.message, c.message


class Hood(Part):
    """A 20 x 28.2 x 10 block the carriage carries 0.5mm over the chain's upper run, 40mm from its moving bracket:
    near the chain, not at its bracket."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 28.2 * mm, 10 * mm).at(50 * mm, 0 * mm, 86.15 * mm)


class Hooded(Assembly):
    """The bench's chain and carriage, a hood the carriage carries near the upper run."""

    def build(self):
        self.beam = Beam()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.hood = Hood()
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                carried=[self.hood], chains=[self.chain])

    def checks(self):
        yield mech.turns(self, self.slide)


def test_a_part_near_the_chain_but_not_at_its_bracket_is_still_swept(probes):
    """A part the carriage carries 0.5mm over the upper run, away from the bracket's box: no mount, swept step by step
    and read between the steps."""
    c, _ = _turns(Hooded)
    assert c.passed, c.message
    assert "hood holds" not in c.message, c.message
    assert probes.get(frozenset(("hooded.chain", "hooded.hood")), 0) > 0, probes


def test_a_mount_reaching_under_its_run_is_swept_as_any_part():
    """A riser jointed to the moving bracket that reaches 10mm under the upper run touches the run's underside: no
    proof from the bracket holds it, so it is swept, fails, and says what a mount may be."""
    c, _ = _turns(Bench, ahead=10 * mm)
    assert not c.passed and "bench.chain and bench.riser touch or overlap" in c.message, c.message
    assert "riser is chain's mount (jointed to its moving bracket): a mount stands beyond the bracket's port (the " \
        "chain stops 0.01mm short of it) and moves with it; one that reaches under or over the chain, or that " \
        "another motion moves, is swept as any part" in c.message, c.message


def test_a_mount_the_slide_does_not_carry_is_swept():
    """A riser jointed to the moving bracket but carried by nothing stays where it is built: the moving end runs into
    it at the stroke's -x half."""
    c, _ = _turns(_bench(how="still"))
    assert not c.passed and "bench.chain and bench.riser touch or overlap" in c.message, c.message
    assert "riser is chain's mount" in c.message, c.message

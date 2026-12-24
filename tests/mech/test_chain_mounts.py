"""A drag chain's mounts (W1 Task 9b): a part jointed to its bracket port (`chain.fixed` or `chain.moving`) is its
mount, read from the joint graph (`DragChain.mounts`). `turns` proves a mount clear of the chain's whole sweep once,
from its bracket (the chain's runs and bend as they go past it), and leaves it out of the steps, as it does the
chain's tray: a riser 0.01mm from the chain's end (its ports' gap) cost the sweep a chain rebuild at every bisection
(the router's Decision 30: 223s cold). W1 fix batch 5 (cable-probe b: a riser placed by .at() under the moving
bracket cost 10,305 chain rebuilds): a part touching a bracket's box as built (`kits.cnc.kernel.chain_body.bracket_box`) and moving
with it is a mount too. A part near the chain but not at a bracket, a mount that reaches under its run, or one another
motion moves, is swept step by step as before. W1 fix batch 7 (the fix 5-6 re-review's I1): a cable or belt is never
a mount, though it touch a bracket's box: the sweep re-solves it, so it has no rigid move to share with its bracket,
and it is swept."""
import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, joint, mm
from aicad.kernel import measure
from aicad.kits import cnc, mech
from aicad.kits.wiring import FERRULE_05, JST_XH, Cable

LIFT = -9.65 * mm  # the chain's lower run's pitch line on z = 0 (as test_chains places it)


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
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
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
        yield mech.turns_ok(self, self.slide)


@pytest.fixture
def probes(monkeypatch):
    """Each pair the sweep bisects (`measure.probe_pair`, the continuous refinement's reading between steps), by its two
    paths, and how many times it is read."""
    seen: dict = {}
    real = measure.probe_pair

    def counted(node, decl, ux, uy, x, y, *args, **kwargs):
        at = real(node, decl, ux, uy, x, y, *args, **kwargs)
        key = frozenset((x.part.path, y.part.path))
        seen.setdefault(key, 0)

        def read(t):
            seen[key] += 1
            return at(t)

        return read

    monkeypatch.setattr(measure.sweep, "probe_pair", counted)
    return seen


def _turns(kind, **params):
    result = build(kind(**params), level="heavy", skip=["build_order"], refuse_unknown=False)  # the certified sweep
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
    (`kits.cnc.kernel.chain_body.bracket_box`) and moves with it is the chain's mount, as one jointed to the port is: proved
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
    x: Length = 50 * mm
    z: Length = 86.15 * mm

    def build(self):
        self.body = Box(20 * mm, 28.2 * mm, 10 * mm).at(self.x, 0 * mm, self.z)


class Hooded(Assembly):
    """The bench's chain and carriage, a hood the carriage carries near the upper run."""

    hood_x: Length = 50 * mm
    hood_z: Length = 86.15 * mm

    def build(self):
        self.beam = Beam()
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.hood = Hood(x=self.hood_x, z=self.hood_z)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                carried=[self.hood], chains=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def test_a_part_near_the_chain_but_not_at_its_bracket_is_still_swept():
    """A part the carriage carries 0.5mm over the upper run, away from the bracket's box: no mount, measured at every
    step (the closest pair)."""
    c, _ = _turns(Hooded)
    assert c.passed, c.message
    assert "hood holds" not in c.message and "closest hooded.chain and hooded.hood, 0.5mm" in c.message, c.message


def test_between_the_steps_a_part_riding_with_a_bracket_is_proved_without_rebuilding_the_chain(probes, monkeypatch):
    """W1 fix batch 5 (cable-probe b's 10,305 rebuilds): between two steps the sweep bisected the hood, 0.5mm over the
    run, down to half a millimetre of stroke, each reading the chain rebuilt where that place puts it (about 1,300).
    A part that moves with one of the chain's brackets over an interval is proved apart on all of it at once,
    against the chain's whole sweep over it as that bracket sees it (`Bands.bracket_envelope`'s boxes)."""
    from aicad.kits.cnc.kernel import chain_body as chains

    built = []
    real = chains.chain_at

    def counted(b, q, store):
        if (id(b.part), round(q, 9)) not in store:
            built.append(q)
        return real(b, q, store)

    monkeypatch.setattr(chains, "chain_at", counted)
    c, _ = _turns(Hooded)
    assert c.passed, c.message
    assert probes.get(frozenset(("hooded.chain", "hooded.hood")), 0) == 0, probes  # never read between the steps
    assert len(built) <= 12, len(built)  # the chain where it is built and at the 11 steps


def test_a_part_riding_with_a_bracket_that_the_run_reaches_still_fails():
    """The proof between the steps is only as wide as the chain's sweep: a hood 170mm along from the moving bracket,
    2mm into the upper run's height, is clear of the run as built (the bend 100mm along) and met once the carriage is
    far enough to -x that the upper run reaches under it."""
    c, _ = _turns(Hooded, hood_x=170 * mm, hood_z=83.65 * mm)
    assert not c.passed and "hooded.chain and hooded.hood touch or overlap" in c.message, c.message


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


class TermPost(Part):
    """A still block holding a cable's terminal `t` (n -y) 1.5mm behind the chain's fixed end (x 0), 25mm to its +y
    side, the cable leaving along -y across behind the chain."""

    process = "cnc"
    material = "aluminium_6061"
    x: Length = -1.5 * mm

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(self.x, 32.75 * mm, -5 * mm)
        self.t_frame = Datum.frame(at=(self.x, 25 * mm, 0 * mm), normal="-y")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class LegCarriage(Part):
    """A plate up at z 200 with a leg down at x -80, y -70, its junction `j` (n +y) at the leg's foot."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(200 * mm, 160 * mm, 10 * mm).at(-40 * mm, -20 * mm, 200 * mm)
        self.leg = Box(10 * mm, 10 * mm, 200 * mm).at(-80 * mm, -70 * mm, 5 * mm)
        self.j_frame = Datum.frame(at=(-80 * mm, -62.25 * mm, 10 * mm), normal="+y")
        self.port("j", self.j_frame, hardware=JST_XH)


class Tethered(Assembly):
    """W1 fix batch 7 (the fix 5-6 re-review's I1): the bench's chain and tray, and a CF9_4X05 that does not ride the
    chain, from a still post's terminal 1.5mm behind the chain's fixed end, across behind it, to a junction on the
    carriage the chain's slide moves over +-150mm. As built its span curves away to -x: it touches the fixed bracket's
    box (within `MOUNT_TOUCH`), 1mm clear of the chain's whole sweep from that bracket; past about +65mm it curves
    the other way, into the chain's lower run (943mm3 at +150mm)."""

    post_x: Length = -1.5 * mm

    def build(self):
        self.beam = Beam()
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
        self.post = TermPost(x=self.post_x)
        self.carriage = LegCarriage().at(0 * mm, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])
        self.cable = Cable("CF9_4X05", ends=(self.post.t, self.carriage.j))

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def test_a_cable_touching_a_bracket_is_no_mount_and_is_swept():
    """W1 fix batch 7 (I1): fix batch 5's mount by contact took the cable, which touches the fixed bracket's box as
    built, for the chain's mount, and read its motion (none: the sweep re-solves it, so it has no transform) as the
    still bracket's, so it proved it once as built and never swept it: turns passed while it ran 943mm3 into the
    chain. A cable or belt is never a mount: it is swept, and fails where it first meets the chain."""
    from aicad.kits.cnc.kernel.chain_body import _mount_end

    c, result = _turns(Tethered)
    chain, cable = result.built.children["chain"], result.built.children["cable"]
    assert _mount_end(chain, cable) is None
    assert not c.passed, c.message
    assert "cable holds" not in c.message, c.message
    assert c.message.startswith("at carriage at 65.3"), c.message  # W2: at k·d + d/2, 65.8 at k·d
    assert "tethered.cable and tethered.chain touch or overlap" in c.message, c.message
    assert "span 0 (post.t to carriage.j)" in c.message, c.message



class Looped(Assembly):
    """The fix 5-6 re-review's I1 for a belt: the bench's chain and tray, and a closed belt round a still stack of two
    625 bearings (a smooth idler, no flange beyond the band) and a pulley the carriage carries, 80mm behind the
    chain's fixed end and 60mm to its -y side, in the plane z 1. As built the band's wrap on the stack reaches to 0.9mm
    short of the fixed end, inside the fixed bracket's box, its spans away to -x; past about +76mm its span from the
    stack to the pulley crosses the chain's lower run."""

    stack_x: Length = -10.3 * mm

    def build(self):
        self.beam = Beam()
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
        self.stack = mech.BallBearing("625").at_each([(self.stack_x, 0 * mm, z) for z in (-4 * mm, 1 * mm)])
        self.pulley = mech.Pulley(20).at(-80 * mm, -60 * mm, -9 * mm)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.belt = mech.Belt([(self.stack, "ccw"), (self.pulley, "ccw")], closed=True)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                carried=[self.pulley], chains=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def test_a_belt_touching_a_bracket_is_no_mount_and_is_swept():
    """The same for a belt's band, which the sweep re-solves as the carriage moves the pulley: no mount, swept, and
    failing where its span first crosses the chain."""
    from aicad.kits.cnc.kernel.chain_body import _mount_end, _touched_end

    c, result = _turns(Looped)
    chain, belt = result.built.children["chain"], result.built.children["belt"]
    assert _touched_end(chain, belt) == "fixed" and _mount_end(chain, belt) is None
    assert not c.passed, c.message
    assert "belt holds" not in c.message, c.message
    assert c.message.startswith("at carriage at 76.2"), c.message
    assert "looped.belt and looped.chain touch or overlap" in c.message, c.message


def left_out(rig, band: str) -> tuple:
    """What the sweep of `rig.slide` makes of the band `band` (a child's name) by the chain: the bracket whose box it
    touches as built (`_touched_end`), whether the sweep re-solves it, and what it would leave out of its steps for
    the pair (either order: `_rests`' and `_mounted`'s proofs once, `_chain_bound`'s between the steps), first as the
    rules stand, then with the band taken for that bracket's mount (`_mount_end`, as fix batch 5's rule took it)."""
    from aicad.kernel import measure
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.measure import rel
    from aicad.kits.cnc.kernel import chain_body as chains

    node = evaluate(rig)
    decl = mech.turns_ok(rig, rig.slide)
    steps = [(label, measure.step_moves(node, decl, motions)) for label, motions in decl.steps]
    chain, unit = node.children["chain"], node.children[band]
    touched = chains._touched_end(chain, unit)

    def found():
        bands = measure.Bands(node, decl)
        out = [f(node, decl, bands, x, y, steps, {}) for f in (chains._rests, chains._mounted)
               for x, y in ((chain, unit), (unit, chain))]
        out += [chains._chain_bound(node, decl, bands, x, y, {}) for x, y in ((chain, unit), (unit, chain))]
        return [f for f in out if f is not None]

    resolved, as_is = rel(node, unit.part) in measure.Bands(node, decl).belts, found()
    real = chains._mount_end
    chains._mount_end = lambda c, p: (touched or "fixed", "touching") if p is unit else real(c, p)
    try:
        forced = found()
    finally:
        chains._mount_end = real
    return touched, resolved, as_is, forced


@pytest.mark.parametrize("kind, band", [(Tethered, "cable"), (Looped, "belt")])
def test_a_band_never_moves_as_a_still_bracket(kind, band):
    """The second guard: a band the sweep re-solves has no transform in a step's moves (its None there says it is
    re-solved, not that it stays where it is built), so even taken for the fixed bracket's mount it never moves as
    that still bracket does (`_same_rigid`): nothing leaves it out of the steps."""
    touched, resolved, as_is, forced = left_out(kind(), band)
    assert touched == "fixed" and resolved, (touched, resolved)
    assert as_is == [] and forced == [], (as_is, forced)

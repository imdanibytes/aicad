"""The kit declarations' measuring (G1 Task 6): PartDistance and RigidSweep on
boxes, where every distance is known: the first clashing step is the one
reported, motions turn about the checking part's own z axis and shift in its
own plane, whatever places that part."""
import math

import pytest
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, build, deg, mm
from aicad.checks import PartDistance, RigidSweep
from aicad.kernel import measure
from aicad.kernel.measure import sweep_samples
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Pair(Assembly):
    def build(self):
        self.a = Block().at(0 * mm, 0 * mm)
        self.b = Block().at(30 * mm, 0 * mm)

    def checks(self):
        steps = (("step 0", ()),
                 ("step 1", ((self.b, (0.0, -10.0, 0.0)),)),
                 ("step 2", ((self.b, (0.0, -25.0, 0.0)),)),
                 ("step 3", ((self.b, (90.0, -30.0, 0.0)),)))
        yield RigidSweep(steps=steps, pairs=((self.a, self.b),), code="gear-interference", fix="move b", name="sweep")
        yield PartDistance(a=self.a, b=self.b, expected=20 * mm, tol=0.01 * mm, code="gear-mesh-gap",
                           fix="place b 20mm away", name="gap")


class Outer(Assembly):
    def build(self):
        self.pair = Pair().at(100 * mm, 50 * mm, turn=30 * deg)


def _sweep(part):
    return next(d for d in part.checks() if isinstance(d, RigidSweep))


def test_the_sweep_fails_at_the_first_step_that_clashes():
    result = build(Pair())
    sweep = next(c for c in result.checks if c.name == "sweep")
    assert sweep.status == "fail" and sweep.code == "gear-interference"
    assert sweep.message == "at step 2, pair.a and pair.b touch or overlap: move b"
    gap = next(c for c in result.checks if c.name == "gap")
    assert gap.status == "pass" and gap.measured.value == pytest.approx(20.0)


def test_the_samples_turn_about_the_assemblys_axis():
    result = build(Pair())
    got = [s.distance for s in sweep_samples(result.built, _sweep(result.built.part))]
    # step 3: b turned 90deg about the origin to (0, 30), then shifted to (-30, 30)
    assert got == pytest.approx([20.0, 10.0, 0.0, math.hypot(20, 20)], abs=1e-9)


def test_motions_are_in_the_checking_parts_own_frame():
    result = build(Outer())
    node = result.built.children["pair"]
    got = [s.distance for s in sweep_samples(node, _sweep(node.part))]
    assert got == pytest.approx([20.0, 10.0, 0.0, math.hypot(20, 20)], abs=1e-9)


def test_a_distance_off_its_tolerance_fails_with_its_code_and_fix():
    class Near(Pair):
        def checks(self):
            yield PartDistance(a=self.a, b=self.b, expected=19 * mm, tol=0.5 * mm, code="gear-mesh-gap",
                               fix="place b 19mm away", name="gap")

    [gap] = build(Near()).checks
    assert gap.status == "fail" and gap.code == "gear-mesh-gap"
    assert gap.message == "near.a and near.b are 20mm apart; expected 19mm ± 0.5mm: place b 19mm away"


class Shell(Part):
    def build(self):
        self.body = Box(11 * mm, 11 * mm, 11 * mm)


class Touching(Assembly):
    at_u: Length = 10 * mm
    slack: Length = 0 * mm

    def build(self):
        self.a = Block().at(0 * mm, 0 * mm)
        self.b = Block().at(self.at_u, 0 * mm)

    def checks(self):
        yield RigidSweep(steps=(("as built", ()),), pairs=((self.a, self.b),), slack=self.slack,
                         code="gear-interference", fix="part them", name="sweep")


def test_a_unit_wholly_inside_another_is_a_clash():
    """Faces 0.5mm apart, within the near-face filter: the classifier sees the block inside the shell."""
    class Nested(Assembly):
        def build(self):
            self.a = Block().at(0 * mm, 0 * mm)
            self.b = Shell().at(0 * mm, 0 * mm, -0.5 * mm)  # 0.5mm round the block on every side

        def checks(self):
            yield RigidSweep(steps=(("as built", ()),), pairs=((self.a, self.b),), code="gear-interference",
                             fix="part them", name="sweep")
            yield PartDistance(a=self.a, b=self.b, expected=0.5 * mm, tol=0.01 * mm, code="gear-mesh-gap",
                               fix="part them", name="gap")

    sweep, gap = build(Nested()).checks
    assert sweep.status == "fail" and sweep.message.startswith("at as built, nested.a and nested.b touch or overlap")
    assert gap.status == "fail" and gap.measured.value == 0.0


def test_slack_forgives_touching_within_it_and_nothing_deeper():
    """G1 carry: gears at zero backlash touch, their splines overlapping by about 3µm. A shift of `slack` along the
    line of the units' origins parts a touching pair, so it passes; with no slack it clashes; an overlap deeper than
    the slack still clashes."""
    assert build(Touching()).checks[0].status == "fail"
    [forgiven] = build(Touching(slack=0.02 * mm)).checks
    assert forgiven.status == "pass" and forgiven.message.startswith("touching within the 0.02mm slack")
    assert "1 of 1 pair samples touch, each parted by a 0.02mm shift" in forgiven.message
    assert forgiven.measured.value == 0.0 and "or touching within a 0.02mm shift" in forgiven.expected
    [deep] = build(Touching(at_u=9.9 * mm, slack=0.02 * mm)).checks
    assert deep.status == "fail" and deep.code == "gear-interference"


def test_a_sweep_that_moves_a_part_not_its_child_is_encapsulation():
    class Moves(Pair):
        def checks(self):
            yield RigidSweep(steps=(("step 0", ((Block(), (0.0, 1.0, 0.0)),)),), pairs=((self.a, self.b),),
                             code="gear-interference", fix="move b", name="sweep")

    [sweep] = build(Moves()).checks
    assert sweep.status == "fail" and sweep.code == "encapsulation" and "is not a part of moves" in sweep.message


def test_a_sweep_with_no_steps_is_refused():
    class Empty(Pair):
        def checks(self):
            yield RigidSweep(steps=(), pairs=((self.a, self.b),), code="gear-interference", fix="move b", name="sweep")

    [sweep] = build(Empty()).checks
    assert sweep.status == "fail" and sweep.code == "bad-check-args" and "proves nothing" in sweep.message


class Big(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 40 * mm)


def test_a_unit_wholly_inside_another_far_from_its_faces_is_a_clash():
    """Fix round 1: faces 15mm apart, beyond the near-face filter, so the whole solids are measured; the
    distance between them reads their faces' gap, and the classifier sees the block inside."""
    class Deep(Assembly):
        def build(self):
            self.a = Block().at(0 * mm, 0 * mm, 15 * mm)
            self.b = Big().at(0 * mm, 0 * mm)

        def checks(self):
            yield RigidSweep(steps=(("as built", ()),), pairs=((self.a, self.b),), code="gear-interference",
                             fix="part them", name="sweep")
            yield PartDistance(a=self.a, b=self.b, expected=15 * mm, tol=0.01 * mm, code="gear-mesh-gap",
                               fix="part them", name="gap")

    sweep, gap = build(Deep()).checks
    assert sweep.status == "fail" and sweep.measured.value == 0.0
    assert gap.status == "fail" and gap.measured.value == 0.0


def test_a_distance_of_zero_must_part_under_its_slack():
    """Fix round 1: at an expected 0mm a touch and an overlap both measure 0; the slack tells them apart."""
    class Gap0(Touching):
        def checks(self):
            yield PartDistance(a=self.a, b=self.b, expected=0 * mm, tol=0.01 * mm, slack=self.slack,
                               code="gear-mesh-gap", fix="part them", name="gap")

    [touch] = build(Gap0(slack=0.02 * mm)).checks
    assert touch.status == "pass"
    [deep] = build(Gap0(at_u=9.9 * mm, slack=0.02 * mm)).checks
    assert deep.status == "fail" and deep.code == "gear-mesh-gap"
    assert deep.message == ("gap0.a and gap0.b touch or overlap, beyond a 0.02mm shift along their line of centres; "
                            "expected 0mm ± 0.01mm: part them")


class Bar(Assembly):
    """A 100mm bar, and a block 8mm off its side: further than `_NEAR`."""

    def build(self):
        self.bar = Long().at(0 * mm, 0 * mm)
        self.block = Block().at(0 * mm, 18 * mm)


class Long(Part):
    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)


def test_far_units_are_measured_on_their_nearest_faces_only(monkeypatch):
    """Beyond `_NEAR` the filter widens to the distance found, never to the
    whole solids: the bar's far pieces (its faces divided, `_divided`) are
    left out, well under half of them are measured, and the distance is still
    exact."""
    from aicad.kernel import measure
    from aicad.kernel.faces import faces_of, solids_of

    result = build(Bar())
    bar, block = (measure._Unit(result.built.children[name]) for name in ("bar", "block"))
    sizes, solids, real = [], [], measure._solutions
    monkeypatch.setattr(measure.distance, "_solutions",
                        lambda a, b: sizes.append(len(faces_of(a))) or solids.append(len(solids_of(a))) or real(a, b))
    value, pairs = measure._nearest(bar.faces, block.faces)  # no `whole`: the filter alone
    assert value == pytest.approx(8.0, abs=1e-9)
    assert sizes and 3 * max(sizes) < len(bar.faces)  # 30 of 112 pieces
    assert not any(solids)  # the whole solids have 6 faces, fewer than the bar's divided pieces
    assert all(abs(p[1] - 5.0) < 1e-6 and abs(q[1] - 13.0) < 1e-6 for p, q in pairs)


class Notched(Assembly):
    """A block in the notch of an L-shaped plate: the plate's face pieces beside the notch have boxes over the
    block's, their faces 5mm off."""

    def build(self):
        self.plate = Ell().at(0 * mm, 0 * mm)
        self.block = Block().at(0 * mm, 0 * mm)


class Ell(Part):
    def build(self):
        self.body = Box(60 * mm, 60 * mm, 10 * mm)
        self.notch = Extrude(Sketch.rect(40 * mm, 40 * mm).on(self.body.top, offset=(10 * mm, 10 * mm)), 10 * mm,
                             cut=True)


def _notched(monkeypatch):
    from aicad.kernel import measure

    result = build(Notched())
    plate, block = (measure._Unit(result.built.children[name]) for name in ("plate", "block"))
    calls, real = [], measure._solutions
    monkeypatch.setattr(measure.distance, "_solutions", lambda a, b: calls.append((a, b)) or real(a, b))
    return measure, plate, block, calls, real


def test_a_distance_beyond_the_reach_is_measured_again_over_the_faces_within_it(monkeypatch):
    """Boxes within the reach whose faces are 5mm apart: the measure over them finds more than the reach, and the
    second, over the faces within that distance, is the exact one."""
    measure, plate, block, calls, real = _notched(monkeypatch)
    value, _ = measure._nearest(plate.faces, block.faces)
    assert value == pytest.approx(5.0, abs=1e-9) and len(calls) == 2
    assert value == pytest.approx(real(plate.shape, block.shape)[0], abs=1e-9)


def test_the_whole_solids_are_measured_when_the_faces_within_the_reach_are_most_of_them(monkeypatch):
    """The widened reach (2mm: no face is within `_NEAR`) holds every piece of the block: the undivided shapes are
    measured at once, with the same distance."""
    measure, plate, block, calls, real = _notched(monkeypatch)
    value, _ = measure._nearest(plate.faces, block.faces, (plate.shape, block.shape))
    assert value == pytest.approx(5.0, abs=1e-9)
    assert len(calls) == 1 and calls[0][0].IsSame(plate.shape) and calls[0][1].IsSame(block.shape)
    calls.clear()
    assert plate.distance(block)[0] == pytest.approx(5.0, abs=1e-9)
    assert calls[-1][0].IsSame(plate.shape) and calls[-1][1].IsSame(block.shape)


Z = (0.0, 0.0, 1.0)


def test_prisms_are_measured_across_their_axis(monkeypatch):
    """Blocks are prisms along z: every sample of the sweep is read on their
    ends' edges, and equals what their faces read."""
    result = build(Pair())
    node = result.built
    across = []
    real = measure._Unit._across
    monkeypatch.setattr(measure._Unit, "_across", lambda *a: across.append(real(*a)) or across[-1])
    got = [s.distance for s in sweep_samples(node, _sweep(node.part))]
    assert got == pytest.approx([20.0, 10.0, 0.0, math.hypot(20, 20)], abs=1e-9)
    assert len(across) >= 4 and None not in across  # read across the axis, never fallen back to the faces
    a, b = (measure._Unit(node.children[n]) for n in ("a", "b"))
    assert a.distance(b, axis=Z)[0] == pytest.approx(a.distance(b)[0], abs=1e-9)


class Stepped(Part):
    """A slab with a post: ends at three heights, so not one prism."""

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 2 * mm)
        self.post = Box(4 * mm, 4 * mm, 20 * mm).on(self.slab.top)


class Over(Assembly):
    def build(self):
        self.stand = Stepped().at(0 * mm, 0 * mm)
        self.block = Block().at(15 * mm, 0 * mm, 3 * mm)  # 1mm above the slab, 8mm from the post


def test_a_part_that_is_not_one_prism_is_measured_on_its_faces():
    result = build(Over())
    stand, block = (measure._Unit(result.built.children[n]) for n in ("stand", "block"))
    assert stand.prism(Z) is None and block.prism(Z) is not None
    assert stand.distance(block, axis=Z)[0] == pytest.approx(1.0, abs=1e-9)


class Stack(Assembly):
    def build(self):
        self.low = Block().at(0 * mm, 0 * mm)
        self.high = Block().at(0 * mm, 0 * mm, 15 * mm)  # 5mm above: no height in common


def test_prisms_one_above_the_other_are_measured_on_their_faces():
    result = build(Stack())
    low, high = (measure._Unit(result.built.children[n]) for n in ("low", "high"))
    assert low._across(high, None, None, Z) is None
    assert low.distance(high, axis=Z)[0] == pytest.approx(5.0, abs=1e-9)


def test_only_motions_across_the_axis_keep_heights():
    turn = gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(5, 5, 0), gp_Dir(0, 0, 1)), 0.7)
    tilt = gp_Trsf()
    tilt.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), 0.1)
    lift, slide = gp_Trsf(), gp_Trsf()
    lift.SetTranslation(gp_Vec(0, 0, 1))
    slide.SetTranslation(gp_Vec(3, -2, 0))
    assert measure._planar_about(None, Z) and measure._planar_about(turn, Z) and measure._planar_about(slide, Z)
    assert not measure._planar_about(tilt, Z) and not measure._planar_about(lift, Z)


class Pin(Part):
    tall: Length = 10 * mm

    def build(self):
        self.body = Box(4 * mm, 4 * mm, self.tall)


class Plate(Part):
    hole: Length = 0 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        if self.hole.value > 0:
            self.bore = Extrude(Sketch.rect(self.hole, self.hole).on(self.body.top), 10 * mm, cut=True)


class Pinned(Assembly):
    """A 4mm square pin in a 20mm square plate, 8mm from its sides: the pin's section lies inside the plate's."""

    tall: Length = 10 * mm
    at_z: Length = 0 * mm
    hole: Length = 0 * mm

    def build(self):
        self.plate = Plate(hole=self.hole).at(0 * mm, 0 * mm)
        self.pin = Pin(tall=self.tall).at(0 * mm, 0 * mm, self.at_z)

    def checks(self):
        yield RigidSweep(steps=(("as built", ()),), pairs=((self.plate, self.pin),), code="gear-interference",
                         fix="part them", name="sweep")


@pytest.mark.parametrize("tall, at_z", [(10, 0), (30, -10)], ids=["flush", "through"])
def test_a_prism_inside_anothers_section_overlaps_it(tall, at_z):
    """The pin's edges are 8mm from the plate's, but it is sunk in the plate, its ends flush with the plate's or
    poking out of both: no vertex of either lies inside the other. One point of each boundary loop, halfway up the
    heights they share, does."""
    result = build(Pinned(tall=tall * mm, at_z=at_z * mm))
    plate, pin = (measure._Unit(result.built.children[n]) for n in ("plate", "pin"))
    assert plate.prism(Z) is not None and pin.prism(Z) is not None
    assert plate.distance(pin)[0] == 0.0 and plate.distance(pin, axis=Z)[0] == 0.0
    [sweep] = result.checks
    assert sweep.status == "fail" and sweep.measured.value == 0.0


def test_a_prism_in_a_hole_of_another_reads_its_clearance():
    """A 4mm pin in a 6mm square hole through the plate: the pin lies in the plate's section's hole, not in it."""
    result = build(Pinned(hole=6 * mm))
    plate, pin = (measure._Unit(result.built.children[n]) for n in ("plate", "pin"))
    assert plate.prism(Z) is not None and pin.prism(Z) is not None
    assert plate.distance(pin, axis=Z)[0] == pytest.approx(1.0, abs=1e-9)
    [sweep] = result.checks
    assert sweep.status == "pass" and sweep.measured.value == pytest.approx(1.0, abs=1e-9)


def test_a_prisms_end_is_measured_in_local_pieces():
    """The bar's top end is divided into pieces (`_divided`), whose edges, the split ones inside the end among them,
    are measured: no edge's box spans the bar, and the distance and closest points are the faces' (an edge inside
    the end is further than the end's boundary from anything outside it, but at its ends, which lie on it)."""
    result = build(Bar())
    bar, block = (measure._Unit(result.built.children[n]) for n in ("bar", "block"))
    edges = bar.prism(Z).edges
    assert len(edges) > 4 and all(b.CornerMax().X() - b.CornerMin().X() < 50 for _, b in edges)
    value, pairs = bar.distance(block, axis=Z)
    assert value == pytest.approx(bar.distance(block)[0], abs=1e-9) == pytest.approx(8.0, abs=1e-9)
    assert all(abs(p[1] - 5.0) < 1e-6 and abs(q[1] - 13.0) < 1e-6 and abs(p[2] - 5.0) < 1e-6 for p, q in pairs)


def test_a_sweep_stops_at_its_first_failing_step():
    """#62: the check names only its first failure, so its steps stop there: the steps after it are never read, and
    the failure named is the one the whole sweep names."""
    result = build(Pair())
    sweep = _sweep(result.built.part)
    whole = sweep_samples(result.built, sweep)
    stopped = sweep_samples(result.built, sweep, first_failure=True)
    assert [s.label for s in whole][-1] == "step 3"
    assert [s.label for s in stopped] == ["step 0", "step 1", "step 2"]
    assert stopped == whole[:3]


def test_a_clash_at_the_build_pose_reads_one_step():
    class Built(Pair):
        def build(self):
            self.a = Block().at(0 * mm, 0 * mm)
            self.b = Block().at(5 * mm, 0 * mm)

    result = build(Built())
    sweep = next(c for c in result.checks if c.name == "sweep")
    assert sweep.status == "fail" and sweep.message.startswith("at step 0, built.a and built.b touch or overlap")
    stopped = sweep_samples(result.built, _sweep(result.built.part), prune=True, first_failure=True)
    assert [s.label for s in stopped] == ["step 0"]

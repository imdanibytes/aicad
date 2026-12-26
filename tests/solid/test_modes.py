"""`solid.modes` read from a design: several modes with their shapes, the parts' own weight, what bolts hold together, and one
solve a build."""
import math
import re

import numpy as np
import pytest
import scipy.sparse as sp

from aicad import Assembly, Box, Datum, Holes, Hz, N, Part, Sim, build, deg, g, given, hole, limit, mm
from aicad.cache import BuildCache
from aicad.catalog import M5
from aicad.kits import solid
from aicad.kits.solid.kernel import steady_solved
from aicad.kits.solid.kernel.pressed import pressed
from aicad.kits.solid.mode_shapes import Mode, matched
from aicad.kits.solid.solving import System
from aicad.parts import Screw
from tests.solid.shapes import box, meshed, model, on

E, RHO = 210000.0, 7.85e-9
LONG, WIDE, THIN = 200.0, 10.0, 3.0
GRAMS = 12000


class Reed(Part):
    """A thin upright strip."""

    material, process = "steel", "cnc"

    def build(self):
        self.bar = Box(WIDE * mm, THIN * mm, LONG * mm)
        self.port("foot", self.bar.bottom)
        self.port("head", self.bar.top)


class Laden(Reed):
    """The same, weighing far more."""

    def build(self):
        super().build()
        self.weighs = GRAMS * g


class Standing(Assembly):
    Reed, count, by = Reed, 4, "foot"

    def build(self):
        self.reed = self.Reed()

    def checks(self):
        yield solid.modes(self.reed, held=[getattr(self.reed, self.by)], count=self.count, name="rings")


def rings(design, **kw):
    result = build(design, level="heavy", only=["rings"], **kw)
    assert len(result.checks) == 1, result.diagnostics
    return result.checks[0]


def said(check) -> list:
    """Each mode's frequency and shape, in order."""
    lines = [str(i.value) for i in check.inputs if i.name.startswith("mode ")]
    return [(float(line.split("Hz")[0]), line) for line in lines]


def cantilever(root, deep):
    return root ** 2 / (2 * math.pi) * deep / LONG ** 2 * math.sqrt(E / 12 / RHO)


def test_the_lowest_modes_are_said_with_which_way_the_part_moves():
    got = said(rings(Standing()))
    assert len(got) == 4
    want = [(cantilever(1.87510, THIN), "along y"), (cantilever(1.87510, WIDE), "along x"),
            (cantilever(4.69409, THIN), "about x"), (cantilever(7.85476, THIN), "bending")]
    want.sort()
    for (hz, line), (theory, way) in zip(got, want):
        assert hz == pytest.approx(theory, rel=0.03) and way in line, (line, theory)


def test_a_count_that_is_none_is_refused():
    result = build(type("Standing", (Standing,), {"count": 0})(), level="heavy")
    assert "count=" in str((result.checks, result.diagnostics))


def test_a_part_standing_under_its_own_weight_rings_lower_than_hanging():
    stood, hung = (rings(type("Standing", (Standing,), {"Reed": Laden, "count": 1, "by": by})()).measured
                   for by in ("foot", "head"))
    buckles = 7.8373 * E * WIDE * THIN ** 3 / 12 / LONG ** 2  # the weight a column just bears (Greenhill)
    share = GRAMS / 1000 * 9.80665 / buckles
    assert (stood / hung) ** 2 == pytest.approx((1 - share) / (1 + share), abs=0.02)
    assert share > 0.1  # and it is no small thing here


class Strip(Part):
    material, process = "steel", "cnc"

    def build(self):
        self.bar = Box(60 * mm, 20 * mm, 3 * mm)
        self.top = Datum.frame(at=(20 * mm, 0 * mm, 3 * mm), normal="+z")
        self.hole = Holes(hole.clearance(M5)).through(self.top)
        self.port("root", self.bar.left)


class Plain(Part):
    material, process = "steel", "cnc"

    def build(self):
        self.bar = Box(60 * mm, 20 * mm, 3 * mm)


class Lap(Assembly):
    """Two strips lapped on one bolt, a nut beyond; the bolt is not drawn."""

    how, Over = "gripped", Strip

    def build(self):
        self.near = Strip()
        self.far = self.Over().at(40 * mm, 0 * mm, 3 * mm, turn=180 * deg)

    def checks(self):
        yield solid.modes(self.near, self.far, held=[self.near.root], count=3, name="rings", **{self.how: [(self.near, self.far)]})


def test_a_bolt_presses_its_parts_together_in_a_ring_that_widens_with_what_it_clamps():
    node = build(Lap()).built
    [[ring]] = pressed(node, node, [c.part for c in node.children.values()]).values()
    ends = [M5.form.dw or M5.head_d.value, 0.95 * M5.nut_af.value]
    assert ring.out == pytest.approx(min(ends) / 2 + 3 * math.tan(math.radians(30)))
    assert ring.middle == pytest.approx((20, 0, 3))


def test_parts_held_by_their_bolt_are_softer_than_parts_held_wherever_they_touch():
    gripped, whole = (said(rings(type("Lap", (Lap,), {"how": how})())) for how in ("gripped", "as_one"))
    assert gripped[0][0] < whole[0][0]
    turning = [next(hz for hz, line in got if "far turning about y 5" in line) for got in (gripped, whole)]
    assert turning[0] < 0.9 * turning[1]  # the lap opens beyond the ring


def test_gripped_parts_with_no_screw_through_both_are_refused():
    check = rings(type("Lap", (Lap,), {"Over": Plain})())
    assert "not solved" in check.message and "no screw" in check.message


def test_two_near_modes_that_change_places_on_a_finer_mesh_are_matched_by_shape():
    points = np.random.default_rng(1).random((50, 3))
    body, up, across = np.zeros(50, int), points * [0, 0, 1], points * [1, 0, 0]
    was = [Mode(100.0, points, body, up), Mode(101.0, points, body, across)]
    now = [Mode(98.0, points, body, -across), Mode(99.0, points, body, up)]
    assert [(a.figure, b.figure) for a, b in matched(was, now)] == [(101.0, 98.0), (100.0, 99.0)]


def test_a_mode_is_solved_once_a_build_and_again_when_what_it_is_made_of_changes(tmp_path, monkeypatch):
    solves, solve = [], steady_solved._figures
    monkeypatch.setattr(steady_solved, "_figures", lambda *a: solves.append(1) or solve(*a))
    heavier = type("Standing", (Standing,), {"Reed": Laden})
    # each a design's own line: the store keeps what a stored answer tells of the source
    first, again, laden = [(rings(design(), cache=BuildCache(tmp_path)).measured, len(solves)) for design in
                           (Standing, Standing, heavier)]
    assert first == again and first[1] == 1
    assert laden[0] < first[0] and laden[1] == 2


def test_holding_a_whole_face_takes_memory_by_its_points_not_their_square(monkeypatch):
    asked, svd = [], np.linalg.svd
    monkeypatch.setattr(np.linalg, "svd", lambda a, **kw: asked.append(a.shape) or svd(a, **kw))
    mesh = meshed(box((0, 0, 0), (30, 30, 3)), size=3)
    held = np.zeros((len(mesh.points), 3), bool)
    held[mesh.tris[on(mesh, lambda p: abs(p[..., 2]) < 1e-6)]] = True
    m = model(mesh, held)
    system = System(m.k, held.ravel(), m.near, mesh.corners)
    assert system.null is None
    assert held.sum() > 100 and max(rows for rows, _ in asked) == 6


def test_the_smoother_knows_the_stiffest_thing_in_the_mesh_however_alone_it_stands():
    """One sliver among a hundred thousand good tets: a smoother that missed it grew there, and the solve crept."""
    mesh = meshed(box((0, 0, 0), (60, 20, 6)), size=2)
    held = np.zeros((len(mesh.points), 3), bool)
    held[mesh.points[:, 0] < 1e-6] = True
    m = model(mesh, held)
    tied = np.zeros((held.size, 1))
    tied[3 * np.flatnonzero(mesh.points[:, 0] > 59.9)[:3]] = 1.0  # three points held to each other's sum: nothing else is so stiff
    k = m.k + 6 * float(m.k.diagonal().max()) * sp.csr_array(tied @ tied.T)
    system = System(k, held.ravel(), m.near, mesh.corners)
    alone = (tied.T @ k @ tied) / (tied.T @ sp.diags_array(k.diagonal()) @ tied)
    assert system.precondition.high > alone.item()
    force = np.where(held, 0.0, 1.0).ravel()
    moved = system.solve(force)
    assert system.iterations < 60 and np.abs(system.k @ moved - force)[~held.ravel()].max() < 1e-5


def test_how_widely_a_bolt_may_grip_is_in_the_range_of_every_mode():
    """The least is no more than the head's own press, the most less than one body; what is not known is told."""
    gripped, whole = (rings(type("Lap", (Lap,), {"how": how})()) for how in ("gripped", "as_one"))
    ranges = [tuple(map(float, re.search(r"Hz \((\S+) to (\S+)\)", line).groups())) for _, line in said(gripped)]
    for (low, high), (hz, _) in zip(ranges, said(gripped)):
        assert low < 0.96 * hz and high > 1.01 * hz
    assert ranges[0][1] <= said(whole)[0][0] * 1.005  # no bolt holds more than one body does
    assert "grip" in {i.name for i in gripped.inputs} and "grip" not in {i.name for i in whole.inputs}


def test_how_widely_a_bolt_may_grip_is_in_the_range_of_a_buckling_load():
    """The lap pushed end to end, its far end free: a softer grip lets it fold sooner."""
    class Pushed(Lap):
        def sims(self):
            yield Sim("pushed", given(self.far.root, force=(-100 * N, 0 * N, 0 * N)))

        def checks(self):
            yield solid.buckling(self.near, self.far, held=[self.near.root], name="folds", **{self.how: [(self.near, self.far)]})

    def folds(how):
        [check] = [c for c in build(type("Lap", (Pushed,), {"how": how})(), level="heavy").checks if c.name.startswith("folds in")]
        return check

    gripped, whole = folds("gripped"), folds("as_one")
    assert gripped.measured < whole.measured
    [grip] = [i.value for i in gripped.inputs if i.name == "grip"]
    least, most = (float(x) for x in re.search(r"moves it (\S+)% to (\S+)%", grip).groups())
    assert least < 0 <= most, grip
    assert "grip" not in {i.name for i in whole.inputs}


def test_a_limit_a_bolted_joint_meets_only_as_taken_is_warned_of():
    class Judged(Lap):
        def build(self):
            super().build()
            limit(self, "first_mode", at_least=235 * Hz)

    result = build(Judged(), level="heavy")
    assert next(c for c in result.checks if c.name == "rings").measured > 235
    assert "limit-band" in {d.code for d in result.diagnostics}


class Tapped(Part):
    material, process = "steel", "cnc"

    def build(self):
        self.bar = Box(60 * mm, 20 * mm, 8 * mm)
        self.top = Datum.frame(at=(20 * mm, 0 * mm, 8 * mm), normal="+z")
        self.tap = Holes(hole.tapped(M5, thread_length=8 * mm)).through(self.top)
        self.port("root", self.bar.left)


class Screwed(Assembly):
    """A strip on a block by one screw: drawn, tightened, and all that touches in contact with friction; or gripped."""

    drawn = False

    def build(self):
        self.near = Tapped()
        self.far = Strip().at(40 * mm, 0 * mm, 8 * mm, turn=180 * deg)
        if self.drawn:
            self.screw = Screw("ISO 4017 M5", length=10 * mm).at(20 * mm, 0 * mm, 11 * mm, axis="-z")

    def checks(self):
        parts = (self.near, self.far, *([self.screw] if self.drawn else []))
        joins = {"preload": 5000 * N} if self.drawn else {"gripped": [(self.near, self.far)]}
        yield solid.modes(*parts, held=[self.near.root], name="rings", **joins)


@pytest.mark.slow
def test_a_joint_solved_with_its_screw_and_friction_is_in_the_range_of_its_grip():
    drawn, gripped = (rings(type("Screwed", (Screwed,), {"drawn": d})()) for d in (True, False))
    [low, high] = map(float, re.search(r"Hz \((\S+) to (\S+)\)", said(gripped)[0][1]).groups())
    assert low < drawn.measured < high
    assert gripped.measured == pytest.approx(drawn.measured, rel=0.03)

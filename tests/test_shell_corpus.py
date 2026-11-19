"""The shell corpus (M2 decision 2026-10-01, spec §5.2): realistic parts
shelled the way enclosures, cases and cups are, to measure how often
`Shell` is refused and to hold the line on what it builds.

Every part that builds must be tight: no edge or vertex looser than
`ops.LOOSE_EDGE` by flag, none standing off its vertices or faces by
measure (`invariants.assert_tight`). Its wall must be the shell's
definition, checked point by point against the unshelled part
(`invariants.shell_wall_disagreements`), and where there is a closed form
(a box with rounded vertical edges, a cylinder, a drafted box) its volume
must match it. A part that is refused must say why (`CORPUS_REFUSED`).

The corpus and its refusal rates, before and after the tightening, are in
`.superpowers/sdd/shell-tight-report.md`."""
import math
from pathlib import Path

import pytest

from aicad import (Angle, Box, Cylinder, Datum, Draft, Extrude, Fillet, Length, Loft, Part, Revolve, Shell, Sketch,
                   build_file, deg, mm)
from aicad.kernel.evaluate import evaluate
from aicad.kernel import ops
from aicad.kernel import blend_ops
from aicad.kernel.faces import exact_volume
from aicad.kernel.tagged import KernelOpError
from tests.kernel.invariants import assert_tight, max_tolerances, shell_wall_disagreements

FIXTURES = Path(__file__).parent / "fixtures" / "projects"
EXAMPLES = Path(__file__).parent.parent / "examples"


def _corners(dx, dy):
    return [(u * mm, v * mm) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class _Shelled(Part):
    """A corpus part: `solid()` builds the body, `opening()` names the face
    the shell opens. `HOLLOW = False` (`_solid_of`) leaves the shell out."""

    HOLLOW = True
    wall: Length = 2 * mm

    def build(self):
        self.solid()
        if self.HOLLOW:
            self.cavity = Shell(self.opening(), self.wall)


class Enclosure(_Shelled):
    """An enclosure box, its vertical edges rounded, open at the top."""

    r: Length = 3 * mm
    W, D, H = 80, 50, 30

    def solid(self):
        b = self.body = Box(self.W * mm, self.D * mm, self.H * mm)
        self.round0 = Fillet(self.r, edges_between=(b.front, b.left))
        self.round1 = Fillet(self.r, edges_between=(b.left, b.back))
        self.round2 = Fillet(self.r, edges_between=(b.back, b.right))
        self.round3 = Fillet(self.r, edges_between=(b.right, b.front))

    def opening(self):
        return self.body.top

    def wall_volume(self):
        t, r = self.wall.value, self.r.value
        outer = (self.W * self.D - (4 - math.pi) * r * r) * self.H
        cavity = ((self.W - 2 * t) * (self.D - 2 * t) - (4 - math.pi) * (r - t) ** 2) * (self.H - t)
        return outer - cavity


class Standoffs(_Shelled):
    """A cover: a plate with four standoff posts and a boss on its floor
    face, shelled from the other side so the posts come out hollow."""

    d: Length = 7 * mm

    def solid(self):
        b = self.body = Box(70 * mm, 50 * mm, 20 * mm)
        self.posts = Cylinder(self.d / 2, 8 * mm).on(b.top).at_each(_corners(50, 30))
        self.boss = Box(12 * mm, 8 * mm, 5 * mm).on(b.top)

    def opening(self):
        return self.body.bottom


class Cup(_Shelled):
    """A revolved cup, its side a cylinder (`taper` 0) or a cone, open at
    the top."""

    taper: Length = 0 * mm
    R, H = 25, 40

    def solid(self):
        self.axial = Datum.frame(normal="-y")
        self.body = Revolve(Sketch.polygon(points=[
            (0 * mm, 0 * mm), (self.R * mm, 0 * mm), (self.R * mm + self.taper, self.H * mm), (0 * mm, self.H * mm),
        ]).on(self.axial))

    def opening(self):
        return self.body.side[2]

    def wall_volume(self):
        if self.taper.value != 0:
            return None  # a cone: no closed form here
        t = self.wall.value
        return math.pi * (self.R ** 2 * self.H - (self.R - t) ** 2 * (self.H - t))


class Knob(_Shelled):
    """A revolved knob: a skirt, a conical shoulder and a cap, open at the
    bottom."""

    cap: Length = 10 * mm

    def solid(self):
        self.axial = Datum.frame(normal="-y")
        self.body = Revolve(Sketch.polygon(points=[
            (0 * mm, 0 * mm), (15 * mm, 0 * mm), (15 * mm, 10 * mm), (self.cap, 16 * mm), (self.cap, 20 * mm),
            (0 * mm, 20 * mm),
        ]).on(self.axial))

    def opening(self):
        return self.body.side[0]


class RoundBox(_Shelled):
    """A box rounded on every edge, open at the top: refused, because the
    top runs smoothly into the fillets round it."""

    r: Length = 4 * mm

    def solid(self):
        b = self.body = Box(60 * mm, 40 * mm, 25 * mm)
        self.v0 = Fillet(self.r, edges_between=(b.front, b.left))
        self.v1 = Fillet(self.r, edges_between=(b.left, b.back))
        self.v2 = Fillet(self.r, edges_between=(b.back, b.right))
        self.v3 = Fillet(self.r, edges_between=(b.right, b.front))
        self.low = Fillet(self.r, edges_of=b.bottom)
        self.high = Fillet(self.r, edges_of=b.top)

    def opening(self):
        return self.body.top


class RoundBottomBox(RoundBox):
    """The same box with its rim edges left sharp: it builds."""

    def solid(self):
        b = self.body = Box(60 * mm, 40 * mm, 25 * mm)
        self.v0 = Fillet(self.r, edges_between=(b.front, b.left))
        self.v1 = Fillet(self.r, edges_between=(b.left, b.back))
        self.v2 = Fillet(self.r, edges_between=(b.back, b.right))
        self.v3 = Fillet(self.r, edges_between=(b.right, b.front))
        self.low = Fillet(self.r, edges_of=b.bottom)


class Foot(_Shelled):
    """A Gridfinity-like bin: a lofted foot widening up to the bin's
    footprint, the bin on it, open at the top."""

    def solid(self):
        self.foot = Loft([Sketch.rect(35.6 * mm, 35.6 * mm),
                          Sketch.rect(41.5 * mm, 41.5 * mm).at(0 * mm, 0 * mm, 4.75 * mm)])
        self.bin = Box(41.5 * mm, 41.5 * mm, 20 * mm).on(self.foot.end)

    def opening(self):
        return self.bin.top


class Drafted(_Shelled):
    """A box drafted on its four sides from the floor, open at the top."""

    angle: Angle = 2 * deg
    W, D, H = 60, 40, 30

    def solid(self):
        b = self.body = Box(self.W * mm, self.D * mm, self.H * mm)
        self.draft = Draft([b.front, b.back, b.left, b.right], self.angle, neutral=b.bottom)

    def opening(self):
        return self.body.top

    def wall_volume(self):
        t, k = self.wall.value, math.tan(math.radians(self.angle.value))
        inset = t / math.cos(math.radians(self.angle.value))  # a side's offset, measured across

        def integral(z0, z1, extra):  # of (W - 2zk - 2extra)(D - 2zk - 2extra) dz: quadratic, Simpson is exact
            area = lambda z: (self.W - 2 * z * k - 2 * extra) * (self.D - 2 * z * k - 2 * extra)  # noqa: E731
            return (z1 - z0) / 6 * (area(z0) + 4 * area((z0 + z1) / 2) + area(z1))

        return integral(0, self.H, 0) - integral(t, self.H, inset)


class TaperedPosts(_Shelled):
    """A moulded cover: a plate with tapered posts, shelled from below."""

    taper: Angle = 3 * deg

    def solid(self):
        b = self.body = Box(70 * mm, 50 * mm, 12 * mm)
        self.posts = Extrude(Sketch.circle(4 * mm).on(b.top).at_each(_corners(50, 30)), 10 * mm, taper=self.taper)

    def opening(self):
        return self.body.bottom


class ConeBoss(_Shelled):
    """A revolved conical boss standing on a plate, shelled from below."""

    def solid(self):
        self.body = Box(60 * mm, 60 * mm, 10 * mm)
        self.axial = Datum.frame(normal="-y")
        self.boss = Revolve(Sketch.polygon(points=[(0 * mm, 10 * mm), (12 * mm, 10 * mm), (6 * mm, 20 * mm),
                                                   (0 * mm, 20 * mm)]).on(self.axial))

    def opening(self):
        return self.body.bottom


class LyingRevolve(_Shelled):
    """A half-turned rib lying on a plate (a frustum of a cone on its
    side: the loose edges the ops fuzz found were on such cones), shelled
    from below."""

    def solid(self):
        b = self.body = Box(60 * mm, 40 * mm, 10 * mm)
        self.rib = Revolve(Sketch.polygon(points=[(-20 * mm, 0 * mm), (20 * mm, 0 * mm), (20 * mm, 3 * mm),
                                                  (-20 * mm, 6 * mm)]).on(b.top), 180 * deg, axis="u")

    def opening(self):
        return self.body.bottom


# the M2b fixture parts (tests/fixtures/projects/m2b_scene), shelled
class M2bKnob(_Shelled):
    R, H = 10, 20

    def solid(self):
        self.axial = Datum.frame(normal="-y")
        self.body = Revolve(Sketch.polygon(points=[(0 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 20 * mm),
                                                   (0 * mm, 20 * mm)]).on(self.axial))

    def opening(self):
        return self.body.side[2]

    wall_volume = Cup.wall_volume
    taper = 0 * mm


class M2bTray(_Shelled):
    def solid(self):
        self.transition = Loft([Sketch.rect(40 * mm, 40 * mm),
                                Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm)])

    def opening(self):
        return self.transition.end


class M2bFunnel(_Shelled):
    def solid(self):
        self.transition = Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])

    def opening(self):
        return self.transition.start


class M2bPin(_Shelled):
    def solid(self):
        self.shank = Extrude(Sketch.circle(5 * mm), 20 * mm, taper=5 * deg)

    def opening(self):
        return self.shank.start


CORPUS_BUILT = {
    "enclosure": (Enclosure, dict(wall=2 * mm, r=3 * mm)),
    "enclosure_thin_wall_big_radius": (Enclosure, dict(wall=1.2 * mm, r=6 * mm)),
    "standoffs": (Standoffs, dict(wall=2 * mm, d=7 * mm)),
    "standoffs_thin": (Standoffs, dict(wall=1.2 * mm, d=5 * mm)),
    "cup": (Cup, dict(wall=2 * mm)),
    "cup_widening": (Cup, dict(wall=1.2 * mm, taper=5 * mm)),
    "cup_narrowing": (Cup, dict(wall=2.5 * mm, taper=-5 * mm)),
    "knob": (Knob, dict(wall=1.6 * mm)),
    "knob_wide_cap": (Knob, dict(wall=2 * mm, cap=12 * mm)),
    "round_bottom_box": (RoundBottomBox, dict(wall=1.6 * mm)),
    "gridfinity_foot": (Foot, dict(wall=1.2 * mm)),
    "gridfinity_foot_thick": (Foot, dict(wall=2 * mm)),
    "drafted": (Drafted, dict(wall=2 * mm)),
    "drafted_steep": (Drafted, dict(wall=1.2 * mm, angle=5 * deg)),
    "tapered_posts": (TaperedPosts, dict(wall=2 * mm)),
    "cone_boss": (ConeBoss, dict(wall=1.6 * mm)),
    "lying_revolve": (LyingRevolve, dict(wall=1.2 * mm)),
    "m2b_knob": (M2bKnob, dict(wall=2 * mm)),
    "m2b_tray": (M2bTray, dict(wall=2 * mm)),
    "m2b_funnel": (M2bFunnel, dict(wall=2 * mm)),
    "m2b_pin": (M2bPin, dict(wall=1 * mm)),
}

CORPUS_REFUSED = {
    "round_box": (RoundBox, dict(wall=1.6 * mm),
                  r"the opening round_box\.body\.top runs smoothly into round_box\.high\.face\[.*\] \(tangent along their "
                  r"edge\), and a shell cannot open a face that blends into the next: shell first and round the rim "
                  r"after"),
    "standoffs_wall_as_thick_as_a_post": (Standoffs, dict(wall=2.5 * mm, d=5 * mm),
                                          r"the round face standoffs\.posts\[0\]\.side \(r=2\.5mm\) is thinner than the "
                                          r"wall; use thickness < 2\.5mm"),
}


def _solid_of(cls):
    return type(cls.__name__, (cls,), {"HOLLOW": False})


def _opening_faces(built, part):
    """The faces of the unshelled `built` body that `part.opening()` names
    (by its tag's text, the part's name aside)."""
    ref = str(part.opening()).split(".", 1)[1]
    return [key.face for key, tags in built.table.faces.items()
            if any(str(t).split(".", 1)[1] == ref for t in tags)]


@pytest.mark.parametrize("name", CORPUS_BUILT)
def test_every_corpus_shell_builds_tight_and_is_its_definition(name):
    cls, params = CORPUS_BUILT[name]
    part = cls(**params)
    hollow = evaluate(part).body
    solid = evaluate(_solid_of(cls)(**params)).body
    assert_tight(solid, hollow, name)
    openings = _opening_faces(solid, part)
    assert openings, f"{name}: no face named {part.opening()}"
    checked, wrong = shell_wall_disagreements(solid.shape, openings, part.wall.value, hollow.shape, n=600)
    assert checked > 150 and wrong == 0, f"{name}: {wrong} of {checked} points disagree with the shell's definition"
    closed_form = part.wall_volume() if hasattr(part, "wall_volume") else None
    if closed_form is not None:
        assert exact_volume(hollow.shape) == pytest.approx(closed_form, rel=1e-6)


@pytest.mark.parametrize("name", CORPUS_REFUSED)
def test_every_corpus_refusal_says_why(name):
    cls, params, cause = CORPUS_REFUSED[name]
    with pytest.raises(KernelOpError, match=cause) as exc:
        evaluate(cls(**params))
    assert exc.value.code in ("feature-failed", "no-effect")


@pytest.mark.parametrize("project,target", [
    (EXAMPLES / "enclosure", "parts/enclosure.py"), (FIXTURES / "m2a_scene", "parts/scene.py:Case"),
    (FIXTURES / "m2a_practice", "parts/sliding_box.py"),
], ids=["enclosure", "m2a_scene", "m2a_practice"])
def test_the_fixture_projects_shells_are_tight(project, target):
    """The M2a fixture projects' shelled parts build and stay tight (the M2b
    fixtures have no shell: their parts are shelled in the corpus above)."""
    result = build_file(target, root=project)
    assert result.ok, result.diagnostics
    bodies, stack = [], [result.built]
    while stack:
        built = stack.pop()
        stack.extend(built.children.values())
        if built.local_body is not None:
            bodies.append(built.local_body)
    assert bodies
    for body in bodies:
        assert max(max_tolerances(body.shape)) <= blend_ops.LOOSE_EDGE

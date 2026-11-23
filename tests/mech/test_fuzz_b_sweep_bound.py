"""Track B (sweep speed) fuzz: a straight sweep's swept bound (`kernel.measure._swept_gap`, B1) never changes what a
`turns` says, and is a lower bound.

- A head two slides carry (X along Y's gantry) rides a fixed rail at a small gap, with a post somewhere about the
  head's way (touching it between two steps, or anywhere near): every `turns` check (the box of both slides, and
  each slide's own stroke) says word for word, figure for figure, what it says with the bound bypassed
  (`kernel.units._FRESH`, the speed caches' test hook);
- for random boxes, each moved by its own translation, the bound over an interval is never more than the two boxes'
  distance at any t in it (their exact distance, by OCCT).

`ci` runs a few examples; the `fuzz` profile `FUZZ_EXAMPLES` (`AICAD_FUZZ_B_SWEEP` overrides it), e.g.

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_b_sweep_bound.py --hypothesis-profile=fuzz
"""
import contextlib
import os

from hypothesis import Phase, example, given, settings
from hypothesis import strategies as st
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.Bnd import Bnd_Box
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

from aicad import Assembly, Box, Part, build, mm
from aicad.kits import mech
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_B_SWEEP", "30"))


def examples(ci: int) -> settings:
    """`ci` examples under the `ci` profile; `FUZZ_EXAMPLES` under `fuzz`. No explain phase (it re-runs builds)."""
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@contextlib.contextmanager
def _fresh():
    """The speed caches and the swept bound bypassed (the test hook), restored however the block ends."""
    from aicad.kernel import units

    units._FRESH = True
    try:
        yield
    finally:
        units._FRESH = False


class Block(Part):
    """A box `size` (mm) with its corner at `corner` (mm), in its own frame."""

    process = "none"
    material = "aluminium_6061"
    size = (10.0, 10.0, 10.0)
    corner = (0.0, 0.0, 0.0)

    def build(self):
        sx, sy, sz = self.size
        cx, cy, cz = self.corner
        self.body = Box(sx * mm, sy * mm, sz * mm).at((cx + sx / 2) * mm, (cy + sy / 2) * mm, (cz + sz / 2) * mm)


def _block(size, corner):
    return type("B", (Block,), {"size": tuple(size), "corner": tuple(corner)})()


@st.composite
def rigs(draw):
    """The head (10mm cube, its corner at the origin) over a rail along x `gap` below it; a post of `size` placed
    about the head's way along x (`along`, at Y's position `y`), raised `lift` (0: level with the head, so the head
    meets it; more: over it), still or carried by Y; X and Y each `reach` either way."""
    return {
        "gap": draw(st.sampled_from((0.3, 0.65, 1.0, 2.5))),
        "along": round(draw(st.floats(-40, 40)), 3),
        "y": round(draw(st.floats(-25, 25)), 3),
        "lift": draw(st.sampled_from((0.0, 0.0, 10.4, 11.0, 14.0))),
        "size": draw(st.sampled_from((0.5, 2.0, 6.0))),
        "reach": draw(st.sampled_from((30.0, 50.0))),
        "carried": draw(st.booleans()),  # Y carries the post too: the head and the post moved alike along Y
    }


def _rig(spec: dict) -> Assembly:
    class Rig(Assembly):
        def build(self):
            r = spec["reach"]
            self.gantry = _block((10, 10, 10), (0, 0, 300))
            self.head = _block((10, 10, 10), (0, 0, 0))
            self.rail = _block((2 * r + 60, 8, 6), (-r - 30, 1, -6 - spec["gap"]))
            s = spec["size"]
            self.post = _block((s, s, s), (spec["along"], spec["y"], spec["lift"]))
            carried = [self.head, self.post] if spec.get("carried") else [self.head]
            self.y = mech.Slide(self.gantry, along="+y", range=(-r * mm, r * mm), at=0 * mm, carried=carried)
            self.x = mech.Slide(self.head, along="+x", range=(-r * mm, r * mm), at=0 * mm)

        def checks(self):
            yield mech.turns_ok(self, [self.x, self.y])
            yield mech.turns_ok(self, self.x)
            yield mech.turns_ok(self, self.y)

    return Rig()


def _said(result) -> list:
    return [(c.name, c.status, c.code, c.message, None if c.measured is None else c.measured.value)
            for c in result.checks]


# the post level with the head, met between two of X's steps; and the post just over the head's top, never met
MET_BETWEEN_STEPS = {"gap": 0.65, "along": 17.0, "y": 2.0, "lift": 0.0, "size": 0.5, "reach": 30.0}
JUST_OVER = {"gap": 0.3, "along": 3.0, "y": 0.0, "lift": 10.4, "size": 2.0, "reach": 50.0}


@given(rigs())
@example(MET_BETWEEN_STEPS)
@example(JUST_OVER)
@examples(ci=3)
def test_every_turns_check_says_what_it_says_without_the_swept_bound(spec):
    bounded = _said(build(_rig(spec)))
    with _fresh():
        plain = _said(build(_rig(spec)))
    assert len(bounded) == 3
    assert bounded == plain


def test_the_swept_bound_saves_the_rails_probes():
    """A head riding its rail 0.65mm over it: the bound proves each interval of X's stroke at once, where the
    Lipschitz bound bisects it down to about the gap (the router's carriages: 140 probes a line)."""
    from aicad.kernel import measure

    calls = []
    original = measure._probe

    def counting(*args, **kwargs):
        at = original(*args, **kwargs)

        def probe(t):
            calls.append(t)
            return at(t)

        if hasattr(at, "swept"):
            probe.swept = at.swept
        return probe

    spec = {**JUST_OVER, "lift": 40.0}  # the post out of the way
    measure.sweep._probe = counting
    try:
        build(_rig(spec))
        bounded = len(calls)
        calls.clear()
        with _fresh():
            build(_rig(spec))
        plain = len(calls)
    finally:
        measure.sweep._probe = original
    assert bounded * 10 < plain, (bounded, plain)


def _box(corner, size):
    return BRepPrimAPI_MakeBox(gp_Pnt(*corner), *size).Shape()


def _shift(v):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(*v))
    return t


vec = st.tuples(*(st.floats(-20, 20) for _ in range(3)))
boxes = st.lists(st.tuples(vec, st.tuples(*(st.floats(0.5, 15) for _ in range(3)))), min_size=1, max_size=3)


def _unit(parts):
    """A `_Unit` of the boxes `parts` (`(corner, size)`: an L, a notch, or apart), its faces and boxes as `_Unit`
    makes them (whole faces: a unit's are divided, each in a box all the same)."""
    from aicad.kernel.faces import faces_of
    from aicad.kernel.measure import _compound, _Unit

    u = _Unit.__new__(_Unit)
    u.shape = _compound(_box(c, s) for c, s in parts)
    u.faces = []
    for face in faces_of(u.shape):
        b = Bnd_Box()
        BRepBndLib.Add_s(face, b, False)
        u.faces.append((face, b))
    return u


@given(boxes, boxes, vec, vec, vec, vec, st.floats(0, 1))
@settings(deadline=None)
def test_the_swept_bound_is_a_lower_bound(xs, ys, ax0, ax1, ay0, ay1, f):
    from aicad.kernel.measure import _swept_gap

    ux, uy = _unit(xs), _unit(ys)

    def at(t):
        a = tuple(p + t * (q - p) for p, q in zip(ax0, ax1))
        b = tuple(p + t * (q - p) for p, q in zip(ay0, ay1))
        return BRepExtrema_DistShapeShape(ux.shape.Moved(TopLoc_Location(_shift(a))),
                                          uy.shape.Moved(TopLoc_Location(_shift(b)))).Value()

    d0, d1, dt = at(0.0), at(1.0), at(f)
    least = _swept_gap(ux, uy, _shift(ax0), _shift(ay0), _shift(ax1), _shift(ay1), d0, d1)
    assert least is not None
    assert least <= dt + 1e-9, (least, dt)


def test_a_face_left_out_by_the_near_faces_still_bounds():
    """Review finding: the faces near the other's whole box first, the nearest pair among those left out must still
    bound it (x's low box against y's far one, 1.5mm, not the 9mm of the pairs kept)."""
    from aicad.kernel.measure import SWEPT_MARGIN, _swept_gap

    ux = _unit((((0, 0, 0), (1, 1, 1)), ((0, 20, 0), (1, 1, 1))))
    uy = _unit((((1, 10, 0), (1, 1, 1)), ((2.5, 0, 0), (1, 1, 1))))
    least = _swept_gap(ux, uy, None, None, None, None, 0.0, 0.0)
    assert least <= 1.5 - SWEPT_MARGIN + 1e-9


def test_a_face_with_no_box_leaves_the_motions_bound():
    """A face whose box is void (no box holds it): the faces' bound is not read, the pair's own motion's is."""
    from aicad.kernel.measure import SWEPT_MARGIN, _swept_gap

    ux, uy = _unit((((0, 0, 0), (1, 1, 1)),)), _unit((((5, 0, 0), (1, 1, 1)),))
    ux.faces.append((ux.faces[0][0], Bnd_Box()))
    least = _swept_gap(ux, uy, _shift((0, 0, 0)), None, _shift((1, 0, 0)), None, 4.0, 3.0)
    assert least == (4.0 + 3.0 - 1.0) / 2 - SWEPT_MARGIN

"""W3 speed pass fuzz: `turns`' caches (`kernel.measure`: a cable box's poses, points, bodies and readings shared
across its pairs; a sweep's pipes by (piece, radius), its moves per t, its points per pose, its step moves; the run's
memo of paths and units, `kernel.units._MEMO`) never change a reading. A cable from a fixed port to a head that X and
Y both move (the soundness-1 plotter, `tests/mech/test_w1_sweep_fixes.py`), a post somewhere about the cable and a
bracket the head carries, at random:

- every `turns` check (the box of both slides, and each slide's own stroke) says word for word, figure for figure,
  what it says with the caches bypassed (`kernel.units._FRESH`, a test hook);
- at random poses, some asked again and from two sweeps sharing one store, the cable's solve, its points and its
  pieces' and drawn body's distances to the post equal a fresh solve's and reading's.

`ci` runs a few examples; the `fuzz` profile `FUZZ_EXAMPLES` (`AICAD_FUZZ_W3_CACHES` overrides it), e.g.

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_w3_turns_caches.py --hypothesis-profile=fuzz
"""
import contextlib
import os

import numpy as np
from hypothesis import Phase, example, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Part, build, evaluate, mm
from aicad.kits import mech
from aicad.parts.cables import Cable
from tests.mech.test_w1_sweep_fixes import C0, CARRIED, POST, Bracket, Cube, FrameEnd, Head

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_W3_CACHES", "30"))


def examples(ci: int) -> settings:
    """`ci` examples under the `ci` profile; `FUZZ_EXAMPLES` under `fuzz`. No explain phase (it re-runs builds)."""
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, phases=[p for p in Phase if p is not Phase.explain])


@contextlib.contextmanager
def _fresh():
    """The W3 caches bypassed (the test hook), restored however the block ends."""
    from aicad.kernel import units

    units._FRESH = True
    try:
        yield
    finally:
        units._FRESH = False


SPAN0 = (-60.0, 0.0, 0.0)  # midway along the span from the frame to the anchor's clip (`clip`), when there is one


class Anchor(Part):
    """A clip's part 120mm along -x from the frame's port: the cable runs to it and on to the head. On the frame, its
    span never moves; carried by Y (`clip="y"`), that span is the same at every pose of one Y, whatever X does."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(0 * mm, 0 * mm, -15 * mm)
        self.clip_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-x")
        self.port("clip", self.clip_frame)


@st.composite
def rigs(draw):
    """A post 1mm to 12mm about the cable's way (the soundness-1 rig's `POST`, one of `CARRIED`, or over or under
    `SPAN0`), still or carried by X, Y or both; a bracket beside the head's exit `gap` off the cable (`OnTheHead`'s);
    the cable to a clip first (on the frame or carried by Y) or not: near enough that a box proves them apart, or
    meets them, cell by cell, and reads a piece the same against a part placed alike, or not, at many poses."""
    clip = draw(st.sampled_from((None, "still", "y")))
    at = SPAN0 if clip and draw(st.booleans()) else draw(st.sampled_from((POST, *CARRIED.values())))
    size = draw(st.sampled_from((1.0, 4.0, 12.0)))
    if at is SPAN0:  # over or under the span, clear of it however the slides carry either
        d = 3.25 + size / 2 + draw(st.floats(0.3, 6))
        off = (draw(st.floats(-25, 25)), draw(st.floats(-3, 3)), d * draw(st.sampled_from((-1, 1))))
    else:
        off = tuple(draw(st.floats(-15, 15)) for _ in range(3))
    gap = draw(st.floats(0.5, 8))
    return {
        "post": tuple(round(c + o, 3) for c, o in zip(at, off)),
        "carried": draw(st.sampled_from(("", "x", "y", "xy"))),
        "clip": clip,
        "size": size,
        "bracket": (round(C0[0] - 3.25 - gap - 5, 3), round(C0[1] + draw(st.floats(-5, 5)), 3),
                    round(C0[2] + 15.5 + draw(st.floats(-3, 6)), 3)),
        "reach": (draw(st.sampled_from((30.0, 50.0))), draw(st.sampled_from((30.0, 50.0)))),
        "y_at": draw(st.floats(-1, 1)),
    }


def _rig(spec: dict) -> Assembly:
    class Rig(Assembly):
        def build(self):
            rx, ry = spec["reach"]
            self.frame = FrameEnd()
            self.gantry = Cube(size=10 * mm).at(400 * mm, 400 * mm, 400 * mm)
            self.head = Head().at(*(c * mm for c in C0))
            self.post = Cube(size=spec["size"] * mm).at(*(c * mm for c in spec["post"]))
            self.bracket = Bracket().at(*(c * mm for c in spec["bracket"]))
            self.anchor = Anchor().at(-120 * mm, 0 * mm, 0 * mm)
            by_y = [self.post] if "y" in spec["carried"] else []
            by_y += [self.anchor] if spec["clip"] == "y" else []
            self.y = mech.Slide(self.gantry, along="+y", range=(-ry * mm, ry * mm), at=round(spec["y_at"] * ry, 3) * mm,
                                carried=[self.head, self.bracket, *by_y])
            self.x = mech.Slide(self.head, along="+x", range=(-rx * mm, rx * mm), at=0 * mm,
                                carried=[self.bracket, *([self.post] if "x" in spec["carried"] else [])])
            via = [self.anchor.clip] if spec["clip"] else []
            self.cable = Cable("CF130UL_4G05", ends=(self.frame.out, self.head.end), via=via)

        def checks(self):
            yield mech.turns(self, [self.x, self.y])
            yield mech.turns(self, self.x)
            yield mech.turns(self, self.y)

    return Rig()


def _said(result) -> list:
    return [(c.name, c.status, c.code, c.message, None if c.measured is None else c.measured.value)
            for c in result.checks]


# a post X carries under the span to the clip Y carries: that span's readings asked again at each Y, the post placed
# anew (a box reading kept without the other's transform in its key reads it where it was)
UNDER_THE_CLIPS_SPAN = {"post": (-60.0, 0.0, -7.591), "carried": "x", "clip": "y", "size": 1.0,
                        "bracket": (-192.125, -220.0, -134.5), "reach": (30.0, 30.0), "y_at": 0.0}


@given(rigs())
@example(UNDER_THE_CLIPS_SPAN)
@examples(ci=3)
def test_every_turns_check_says_what_it_says_read_afresh(spec):
    cached = _said(build(_rig(spec)))
    with _fresh():
        fresh = _said(build(_rig(spec)))
    assert len(cached) == 3
    assert cached == fresh


def _readings(part, built, poses, share: bool):
    """Per pose: the cable's drawn pieces, its points, and its pieces' and body's distances to the post and the
    bracket. `share`: two sweeps on one store take turns (a grid's lines share theirs: the caches on), else each pose
    is read by a sweep of its own on a store of its own."""
    from aicad.kernel.cables import drawn
    from aicad.kernel.measure import RigidSweep, _Bands, _node_axis, _placed_points, _step_moves, _unit_of, _Unit
    from aicad.kits.mech.checks import _grid_step

    decl = next(d for d in mech.turns(part, [part.x, part.y]).sweeps if d.grid is not None)  # the box's
    grid = decl.grid
    slides = (*grid.slides, *grid.others)
    line = RigidSweep(steps=(), pairs=((part.cable, part.post),), between=None, belts=(part.cable,), fix=decl.fix,
                      source=decl.source, name=decl.name, allow=decl.allow)
    axis = _node_axis(built)
    others = {k: _Unit(_unit_of(built, p, decl)) for k, p in (("post", part.post), ("bracket", part.bracket))}
    moved: dict = {}  # pose -> its moves, kept as a sweep keeps them (`_between`): a pose asked again, the same dict
    shared: dict = {}
    pair = [_Bands(built, line, shared), _Bands(built, line, shared)]
    out = []
    for k, p in enumerate(poses):
        if p not in moved:
            moved[p] = _step_moves(built, decl, _grid_step(slides, (*p, *(o.at for o in grid.others)))[1])
        moves = moved[p]
        b = pair[k % 2] if share else _Bands(built, line, {})
        key = ("p", p)
        solved = b.solved("cable", moves, key)
        pieces = [(tag, piece) for tag, piece in drawn(solved, free_only=True)]
        idx, counts, pts = _placed_points(b, "cable", moves, key, "motion")
        unit, trsf = b.placed("cable", moves, key)
        gaps = [(name, round(u.distance(other, trsf, moves.get(name), axis, [])[0], 12))
                for name, other in others.items() for u in (unit, *unit.parts)]
        out.append((p, pieces, idx, counts, [np.asarray(a).tolist() for a in pts], gaps))
    return out


@given(rigs(), st.lists(st.tuples(st.sampled_from((-30.0, -12.5, 0.0, 7.5, 30.0)),
                                  st.sampled_from((-30.0, -5.0, 0.0, 20.0, 30.0))), min_size=2, max_size=8))
@examples(ci=6)
def test_a_cables_solve_points_and_readings_at_random_poses_equal_fresh_ones(spec, poses):
    from aicad.kernel import units

    spec = {**spec, "reach": (30.0, 30.0)}
    part = _rig(spec)
    built = evaluate(part)
    token = units._MEMO.set({})  # as in a run (`run_checks`): paths and units kept
    try:
        cached = _readings(part, built, poses, True)
    finally:
        units._MEMO.reset(token)
    with _fresh():
        fresh = _readings(part, built, poses, False)
    assert cached == fresh

"""A rect or circle add-extrude is built as the OCCT box or cylinder
primitive (`ops._primitive_prism`, M2a Task 4, spec §5.2) so a `Box` or
`Cylinder` keeps its 1d topology. That route must give exactly what the
prism route (`ops._prism`, `BRepPrimAPI_MakePrism` history) gives: the same
faces, tags and frames, in any frame, before and after the M0 operations."""
import dataclasses
import math

import pytest

from aicad.kernel.frames import WORLD, Frame
from aicad.kernel.ops import extrude
from aicad.kernel.sketch import sketch_face
from tests.kernel.test_prism_histories import M0_OPS, describe

SKETCHES = {"rect": {"du": 30, "dv": 20}, "circle": {"r": 8}}


def tilted(deg: float) -> Frame:
    """WORLD tipped `deg` about x, then moved; n is no longer z."""
    a = math.radians(deg)
    return Frame((1.5, -2.0, 0.5), (1.0, 0.0, 0.0), (0.0, math.cos(a), math.sin(a)),
                 (0.0, -math.sin(a), math.cos(a)))


FRAMES = {
    "world": WORLD,
    "turned30": WORLD.turned(30),
    "turned90": WORLD.turned(90),
    "turned135": WORLD.turned(135),
    "tilted40": tilted(40),
    "tilted_turned": tilted(-25).turned(60),
}


def _route(kind: str, frame: Frame, primitive: bool):
    def make(feature="p", x=0.0):
        f = Frame(frame.point(x if kind == "rect" else x * 0.4, 0.0), frame.u, frame.v, frame.n)
        sf = sketch_face(kind, SKETCHES[kind], f)
        assert sf.primitive is not None
        if not primitive:
            sf = dataclasses.replace(sf, primitive=None)
        return extrude(feature, sf, 10)
    return make


def _frames(ts) -> dict:
    return {str(t): tuple(round(c, 7) + 0.0 for v in (f.origin, f.u, f.v, f.n) for c in v)
            for t, f in ts.frames.items()}


@pytest.mark.parametrize("frame", FRAMES)
@pytest.mark.parametrize("kind", SKETCHES)
def test_the_primitive_route_equals_the_prism_route(kind, frame):
    prim, prism = _route(kind, FRAMES[frame], True)(), _route(kind, FRAMES[frame], False)()
    assert describe(prim) == describe(prism)
    assert prim.table.all_tags() == prism.table.all_tags()
    assert _frames(prim) == _frames(prism)


@pytest.mark.parametrize("op", M0_OPS)
@pytest.mark.parametrize("kind", SKETCHES)
def test_the_routes_agree_after_each_m0_op(kind, op):
    for frame in ("world", "turned30"):
        a, b = _route(kind, FRAMES[frame], True), _route(kind, FRAMES[frame], False)
        prim, prism = M0_OPS[op](a(), a), M0_OPS[op](b(), b)
        assert describe(prim) == describe(prism), frame
        assert _frames(prim) == _frames(prism), frame
        assert dict(prim.table.last_change) == dict(prism.table.last_change), frame

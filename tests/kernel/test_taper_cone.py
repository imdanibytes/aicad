"""A tapered circle is the OCCT cone primitive (`ops._primitive_cone`, M2
decision 2026-09-29), as an untapered one is the cylinder primitive. That
route must give what the draft route (the straight prism plus one
`DraftAngle`, `sweeps.tapered_prism` with the sketch's `primitive`
cleared) gives: the same volume, faces, tags and frames, add and cut
tool, narrowing and widening, in any frame."""
import dataclasses

import pytest

from aicad.kernel import sweeps
from aicad.kernel.frames import WORLD
from aicad.kernel.sketch import sketch_face
from tests.kernel.test_primitive_prism import FRAMES
from tests.kernel.test_prism_histories import describe


def _frames(ts) -> dict:
    return {str(t): tuple(round(c, 7) + 0.0 for v in (f.origin, f.u, f.v, f.n) for c in v)
            for t, f in ts.frames.items()}


def _routes(frame, taper, direction):
    sf = sketch_face("circle", {"r": 8}, frame)
    assert sf.primitive is not None
    cone = sweeps.tapered_prism("p", sf, 10, taper, direction=direction, index=2)
    drafted = sweeps.tapered_prism("p", dataclasses.replace(sf, primitive=None), 10, taper, direction=direction, index=2)
    return cone, drafted


@pytest.mark.parametrize("direction", [1, -1], ids=["add", "cut_tool"])
@pytest.mark.parametrize("taper", [10, -10, 0.5])
@pytest.mark.parametrize("frame", FRAMES)
def test_the_cone_route_equals_the_draft_route(frame, taper, direction):
    cone, drafted = _routes(FRAMES[frame], taper, direction)
    assert describe(cone) == describe(drafted)
    assert cone.table.all_tags() == drafted.table.all_tags()
    assert _frames(cone) == _frames(drafted)
    assert {t.role for t in cone.frames} == {"start", "end"}  # the cone side is curved: no frame


def test_the_cone_is_the_builders_own_three_faces():
    cone, _ = _routes(WORLD, 10, 1)
    assert sorted(str(t) for t in cone.table.all_tags()) == ["p[2].end", "p[2].side", "p[2].start"]


@pytest.mark.parametrize("direction", [1, -1], ids=["add", "cut_tool"])
@pytest.mark.parametrize("frame", ["turned30", "tilted_turned"])
def test_the_cones_seam_is_at_the_frames_u(frame, direction):
    """As the cylinder primitive's is (where the sketch circle starts)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line

    from aicad.kernel.faces import edges_of
    from aicad.refs.tags import Tag

    f = FRAMES[frame]
    cone, _ = _routes(f, 10, direction)
    (side,) = cone.table.faces_with(Tag("p", "side", index=2))
    seams = [e for e in edges_of(side.face) if BRepAdaptor_Curve(e).GetType() == GeomAbs_Line]
    assert seams
    c = BRepAdaptor_Curve(seams[0])
    p = c.Value((c.FirstParameter() + c.LastParameter()) / 2)
    rel = tuple(a - o for a, o in zip((p.X(), p.Y(), p.Z()), f.origin))
    along_u = sum(a * b for a, b in zip(rel, f.u))
    along_v = sum(a * b for a, b in zip(rel, f.v))
    assert along_u > 0 and along_v == pytest.approx(0, abs=1e-9)

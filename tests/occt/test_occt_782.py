"""OCCT-782: `BRepFilletAPI_MakeFillet` along a boss's root fails where the root's edges end on a crease of the face
the boss stands on: a 40 wide boss's fillet is done but invalid, a 50 wide one's is not done.

What: an engine block's skirt, a prism along x on a section in (y, z) whose outer side is two planes meeting at a
crease at z = 0 (the polygon's corner at (92.5, 0)); a drafted boss (40 or 50 along x, 20 along y, 1.5deg) from z
= -45 up to z = `top` fused on the skirt's side, its two sides' root edges (where they meet the skirt) filleted R4.
With `top` = 0 the boss's top lies on the crease, so each root edge ends on it.
Expected: one valid solid, like `top` = 6 (the boss past the crease: each root edge runs on over both planes).
Actual: `top` = 0: the 40 wide boss's fillet is done but `BRepCheck_Analyzer` refuses it; the 50 wide one's is not
done. The input it was found on: the engine's block casting, its mount bosses' root fillets
(`examples/engine/model/block/block_casting.py`), 2026-11-24; aicad's way round there runs each boss 6mm past the
crease.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Vec
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-782"
GUARD = "examples/engine/model/block/block_casting.py (the mount bosses run 6mm past the skirt's crease)"
SKIRT = ((90.5, -55.0), (92.5, 0.0), (91.5, 45.0), (60.0, 85.0), (57.5, 198.3))   # (y, z), mirrored for -y
X = 100.0           # the boss's middle along x (the skirt runs x 0..200)
Y = (86.0, 106.0)   # the boss from inside the skirt's wall out
Z0 = -45.0          # its foot
DRAFT = 1.5         # deg, toward its foot
R = 4.0


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _wire(pts):
    m = BRepBuilderAPI_MakePolygon()
    for p in pts:
        m.Add(gp_Pnt(*p))
    m.Close()
    return m.Wire()


def _skirt():
    yz = list(SKIRT) + [(-y, z) for y, z in reversed(SKIRT)]
    face = BRepBuilderAPI_MakeFace(_wire([(0.0, y, z) for y, z in yz])).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(200, 0, 0)).Shape()


def _boss(top, w):
    d = (top - Z0) * math.tan(math.radians(DRAFT))
    (y0, y1), a, b = Y, X - w / 2, X + w / 2
    loft = BRepOffsetAPI_ThruSections(True, True)
    loft.AddWire(_wire([(a, y0, top), (b, y0, top), (b, y1, top), (a, y1, top)]))
    loft.AddWire(_wire([(a + d, y0, Z0), (b - d, y0, Z0), (b - d, y1 - d, Z0), (a + d, y1 - d, Z0)]))
    loft.Build()
    return loft.Shape()


def _root_fillet(top, w):
    """(root edges filleted, done, valid): the fillet of the boss's two sides' root edges on the fused body."""
    fused = BRepAlgoAPI_Fuse(_skirt(), _boss(top, w)).Shape()
    assert BRepCheck_Analyzer(fused).IsValid()
    fillet = BRepFilletAPI_MakeFillet(fused)
    seen, n = [], 0
    ex = TopExp_Explorer(fused, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge(ex.Current())
        ex.Next()
        if any(e.IsSame(o) for o in seen):
            continue
        seen.append(e)
        c = BRepAdaptor_Curve(e)
        p = c.Value((c.FirstParameter() + c.LastParameter()) / 2)
        # a side's root: on the skirt's outside (y 85..93), at a side of the boss (x = X -+ w/2), up its height
        if 85.0 < p.Y() < 93.0 and abs(abs(p.X() - X) - w / 2) < 2.0 and Z0 + 1 < p.Z() < top - 0.5:
            fillet.Add(R, e)
            n += 1
    fillet.Build()
    done = fillet.IsDone()
    return n, done, done and BRepCheck_Analyzer(fillet.Shape()).IsValid()


@pytest.mark.parametrize("w", (40.0, 50.0))
def test_a_root_fillet_past_the_crease_is_valid(w):
    n, done, valid = _root_fillet(6.0, w)
    assert n == 4 and done and valid   # each side's root in two edges, one on each plane of the crease


def test_a_root_fillet_ending_on_the_crease_is_done_but_invalid_at_40_wide():
    n, done, valid = _root_fillet(0.0, 40.0)
    assert n == 2 and done
    assert not valid, _fixed("the 40 wide boss's root fillet ending on the crease is one valid solid")


def test_a_root_fillet_ending_on_the_crease_is_not_done_at_50_wide():
    n, done, valid = _root_fillet(0.0, 50.0)
    assert n == 2
    assert not done, _fixed("the 50 wide boss's root fillet ending on the crease is done" +
                            (" and valid" if valid else ", but invalid"))

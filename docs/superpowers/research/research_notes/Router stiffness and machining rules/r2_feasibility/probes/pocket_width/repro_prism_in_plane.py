"""Pure-OCP repro: BRepPrimAPI_MakePrism of a planar face swept along a vector lying in the face's own plane reports
done and returns a TopAbs_SOLID of zero volume that BRepCheck_Analyzer calls valid; BRepAlgoAPI_Common of a pocketed
box with it is then not done (with the plain box it is done).

What: a box 60 x 40 x 15 less a 30 x 16 x 6 pocket from its top (BRepAlgoAPI_Cut); a 30 x 6 face standing in the
plane y = -7.99 (0.01 in front of the pocket's -y wall, inside the pocket), swept along +z by 80.
Expected: MakePrism refuses a sweep along the face's own plane (or returns a face); failing that, the boolean is done.
Actual (OCCT 8.0.1 via OCP): the prism is a SOLID, volume 0, valid; Common(pocketed box, prism).IsDone() False.
Common(plain box, prism) is done; the face on the wall itself (y = -8) or deep in the material (y = -10) is done. The
same sweep tilted 3deg toward the face's normal is a proper solid and the Common is done (the undercut probe's
workaround for walls parallel to a setup direction).

Run: cd <worktree> && uv run python "<probes>/pocket_width/repro_prism_in_plane.py"
"""
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt, gp_Vec


def wall(y, z0=9.0):
    p = BRepBuilderAPI_MakePolygon()
    for x, z in ((-15, z0), (15, z0), (15, z0 + 6), (-15, z0 + 6)):
        p.Add(gp_Pnt(x, y, z))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def volume(s):
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(s, g)
    return g.Mass()


box = BRepPrimAPI_MakeBox(gp_Pnt(-30, -20, 0), gp_Pnt(30, 20, 15)).Shape()
body = BRepAlgoAPI_Cut(box, BRepPrimAPI_MakeBox(gp_Pnt(-15, -8, 9), gp_Pnt(15, 8, 15)).Shape()).Shape()
for name, y, v in (("in plane, y=-7.99", -7.99, gp_Vec(0, 0, 80)),
                   ("in plane, y=-8 (on wall)", -8.0, gp_Vec(0, 0, 80)),
                   ("in plane, y=-10 (in material)", -10.0, gp_Vec(0, 0, 80)),
                   ("tilted 3deg, y=-7.99", -7.99, gp_Vec(0, 80 * math.tan(math.radians(3)), 80))):
    mp = BRepPrimAPI_MakePrism(wall(y), v)
    s = mp.Shape()
    print(f"{name:30s} prism done={mp.IsDone()} type={s.ShapeType()} volume={volume(s):.4f} "
          f"valid={BRepCheck_Analyzer(s).IsValid()} | Common(box) done={BRepAlgoAPI_Common(box, s).IsDone()} "
          f"Common(pocketed) done={BRepAlgoAPI_Common(body, s).IsDone()}")

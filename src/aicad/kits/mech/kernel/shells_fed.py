"""`mech.shells_fed`'s measurer (#46): each plain bearing shell with an oil hole in the checking assembly, its hole's
opening at the shell's back read against the parts round it. A probe, the hole's disc carried `PROBE` mm out from the
back along the hole's axis (where the housing's feed must be), is cut against every other part whose box it meets:
the share of the probe no part's metal fills is the hole's open fraction, and the point at its centre `PROBE / 2`
out is open or shut. It passes at `OPEN` or more open with the centre open; a probe that meets no part at all fails
(the shell sits in no housing there)."""
import math

from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.Bnd import Bnd_Box
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.checks import FAIL, PASS
from aicad.core.iso286 import num
from aicad.kernel.connections import _leaves
from aicad.kernel.evaluate import placed_direction
from aicad.kernel.faces import volume
from aicad.kernel.nondestructive import nd_common

PROBE = 0.5  # mm: how far past the shell's back the probe reaches, into the housing's feed
OPEN = 0.5  # the least open share of the hole's disc


def _box(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    return box


def _fed(shell, others) -> tuple[bool, str, tuple]:
    """`(ok, words, point)` of one shell's oil hole against `others` (Built leaves)."""
    spec = shell.part.spec
    a = math.radians(spec.oil_hole_at.value)
    r = spec.d.value / 2 + spec.wall.value
    out = (math.sin(a), math.cos(a), 0.0)
    back = shell.to_world((out[0] * r, out[1] * r, spec.width.value / 2))
    n = placed_direction(shell, out)
    rad = spec.oil_hole.value / 2
    probe = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*back), gp_Dir(*n)), rad, PROBE).Shape()
    full = math.pi * rad * rad * PROBE
    centre = gp_Pnt(*(back[k] + n[k] * PROBE / 2 for k in range(3)))
    pbox = _box(probe)
    filled, shut, names = 0.0, False, []
    for other in others:
        body = other.body
        if body is None or _box(body.shape).IsOut(pbox):
            continue
        common = nd_common(probe, body.shape)
        if not common.IsDone():
            continue
        v = volume(common.Shape())
        if v > 1e-9:
            filled += v
            names.append(other.part.path)
        cls = BRepClass3d_SolidClassifier(body.shape, centre, 1e-6)
        if cls.State() == TopAbs_IN:
            shut = True
    point = tuple(float(c) for c in back)
    what = f"{shell.part.path}'s oil hole ⌀{num(spec.oil_hole.value, 3)} at {num(spec.oil_hole_at.value, 2)}deg"
    if not names and not shut:
        near = [o for o in others if o.body is not None and not _box(o.body.shape).IsOut(pbox)]
        if not near:
            return False, f"{what} opens onto no part: is the shell in its housing?", point
    share = max(0.0, 1.0 - filled / full)
    ok = share >= OPEN - 1e-9 and not shut
    where = f" ({', '.join(sorted(set(names)))})" if names else ""
    state = "its centre open" if not shut else "its centre on metal"
    return ok, f"{what}: {num(share * 100, 0)}% open {num(PROBE, 2)}mm past its back, {state}{where}", point


def run_shells_fed(node, decl, call):
    """`mech.shells_fed`'s measurer (`aicad.checks.Measured`)."""
    from aicad.kernel.measure import _result
    from aicad.kits.mech.plain_bearing import BearingShell

    leaves = [leaf for kid in node.children.values() if kid.part.kind != "tool" for leaf in _leaves(kid)]
    shells = [x for x in leaves if isinstance(x.part, BearingShell) and x.part.spec.oil_hole is not None]
    if not shells:
        return _result(node, decl, FAIL, f"{decl.label}: no plain bearing shell with an oil hole among its parts")
    others = [x for x in leaves if not isinstance(x.part, BearingShell)]
    reads = [_fed(s, others) for s in shells]
    bad = [r for r in reads if not r[0]]
    measured = f"{len(reads) - len(bad)} of {len(reads)} fed"
    if bad:
        return _result(node, decl, FAIL, f"{decl.label}: {len(bad)} of {len(reads)} oil holes do not meet a feed: "
                                         + "; ".join(r[1] for r in bad)
                                         + "; turn the hole to the feed, BearingShellSpec(oil_hole_at=...)",
                       measured, f"{len(reads)} of {len(reads)}", location=bad[0][2])
    return _result(node, decl, PASS, f"{decl.label}: {len(reads)} oil holes meet their feeds: "
                                     + "; ".join(r[1] for r in reads), measured, f"{len(reads)} of {len(reads)}")

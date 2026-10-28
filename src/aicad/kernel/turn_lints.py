"""The turning lints, on each `turn` part's body as modelled (`local_body`): a part turned on a lathe about its turn
axis (`aicad.process.turn_axis_of`: its class's `turn_axis`, else +z, through its own origin), from round bar
(`aicad.turn_rules`). The drilled-hole lints (`cnc-hole-depth`, `cnc-small-hole`, `cnc-tap-depth`, `cnc-thread`)
and `cnc-thin-wall` run on a turned part as on a milled one; the milling ones that read a cutter coming down an axis
(`cnc-undercut`, `cnc-inside-corner`, `cnc-setups`, `cnc-stock`) do not: a lathe's tool works the part as it spins.

- `turn-stock` (info): the round bar the part is turned from: its diameter about the turn axis (twice the body's
  farthest reach from the axis) and its length along it, the next bar on `turn_rules.BAR_SIZES` at least
  `DIAMETER_ALLOWANCE` over it, the blank `LENGTH_ALLOWANCE` longer, and the part's mass against its blank's.
- `turn-off-axis` (info): the faces a lathe does not turn: a plane not square to the axis, a cylinder, cone, sphere
  or torus off it, a curve revolved about another axis, and any other surface but a modelled `Thread`'s on the axis
  (single-point cut): a cross hole, a flat, a keyway. Each is drilled or milled in a second setup; grouped by feature, so
  `allow('turn-off-axis', on=self.<feature>, reason=...)` scopes it. A `WrenchFlats`' faces are milled by their
  nature: their finding comes allowed already ("the wrench flats are milled, a second setup"). On a `gear` part (a
  turned blank) the teeth and the hub's keyways are left out: the gear lints read them (`aicad.kernel.gear_lints`)."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import (GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_SurfaceOfRevolution,
                         GeomAbs_Torus)
from OCP.gp import gp_Quaternion, gp_Trsf, gp_Vec

from aicad import turn_rules as rules
from aicad.diagnostics import INFO, Diagnostic
from aicad.kernel.faces import FaceKey, faces_of, plane_normal

CODES = ("turn-stock", "turn-off-axis")
PARALLEL = 1 - 1e-6  # |cos| of two directions this close: the same line's
ON_AXIS = 0.01  # mm: an axis or a centre this near the turn axis is on it


def findings(node, profile) -> list[Diagnostic]:
    """Every turning finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_turn_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_turn_findings"] = (profile, found)
    return found


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run


def _made(node, profile) -> list[Diagnostic]:
    from aicad.kernel.lint import _face_names, _face_sources
    from aicad.process import material_of, process_of, turn_axis_of

    part, shape = node.part, node.local_body.shape
    names, source = _face_names(node), _face_sources(node)
    axis = np.array(turn_axis_of(part, profile).value, float)
    axis = axis / float(np.linalg.norm(axis))
    out = []
    # turn-stock
    diameter, length = _envelope(shape, axis)
    bar = rules.bar_for(diameter)
    blank_length = length + rules.LENGTH_ALLOWANCE
    density = _density(material_of(part, profile).value)
    share = ""
    if density and bar is not None:
        from aicad.kernel.faces import volume

        mass = volume(shape) * density / 1000
        blank = math.pi * (bar / 2) ** 2 * blank_length * density / 1000
        share = f"; the part {mass:.0f}g of its blank's {blank:.0f}g ({100 * mass / blank:.0f}%)"
    stock = (f"from Ø{bar:g}mm round bar ({rules.ROUND_BAR.title}), a Ø{bar:g} x {blank_length:g}mm blank "
             f"({rules.AICAD_TURN_ALLOWANCE.title}: {rules.DIAMETER_ALLOWANCE:g}mm over its diameter, "
             f"{rules.LENGTH_ALLOWANCE:g}mm over its length){share}" if bar is not None else
             f"past the largest bar listed ({rules.BAR_SIZES[-1]}mm, {rules.ROUND_BAR.title}): a forged or cast "
             f"blank")
    out.append(Diagnostic(INFO, "turn-stock", part.path,
                          f"{part.path}: Ø{diameter:.4g} x {length:.4g}mm turned about {_direction(axis)}, {stock}",
                          source=part._source, measured=f"Ø{diameter:.4g}mm",
                          expected=f"Ø{bar:g}mm bar" if bar is not None else "a bar"))
    # turn-off-axis: a gear part's teeth and hub keyways are the gear lints' (`gear_lints.cut_faces`), not a second
    # setup's
    skip = set()
    if process_of(part, profile).value == "gear":
        from aicad.kernel.gear_lints import cut_faces

        skip = cut_faces(node, profile)
    groups: dict = {}
    for f in faces_of(shape):
        if FaceKey(f) in skip or turned(f, axis, node):
            continue
        key = source.flags(f)
        groups.setdefault(key, []).append(f)
    for faces in groups.values():
        text = " and ".join(dict.fromkeys(names(f) for f in faces))
        many = f" ({len(faces)} faces)" if len(faces) > 1 else ""
        milled = _milled(faces, node)  # a feature milled by its nature (wrench flats) allows itself
        out.append(Diagnostic(INFO, "turn-off-axis", part.path,
                              f"{text}{many}: not turned about the part's turn axis {_direction(axis)}: drilled or "
                              f"milled in a second setup (a drill press, a mill, or the lathe's live tooling); "
                              f"allow('turn-off-axis', on=..., reason=...) naming the setup",
                              source=source(*faces), flags=source.flags(*faces), measured="off the axis",
                              expected="turned", suppressed_reason=milled))
    return out


def _milled(faces, node) -> str | None:
    """The reason a group of off-axis faces is milled by its feature's nature: every face made by a `WrenchFlats`
    (its `MILLED`), else None."""
    from aicad.core.flats import WrenchFlats

    table = node.local_body.table.faces
    if all(any(isinstance(t.feature, WrenchFlats) for t in table.get(FaceKey(f), ())) for f in faces):
        return WrenchFlats.MILLED
    return None


def turned(face, axis, node) -> bool:
    """Whether a lathe turns `face` about `axis` (through the part's origin): a plane square to it, a cylinder or a
    cone on it, a sphere or a torus centred on it, a curve revolved about it (a `Revolve` of a spline: the COPV's
    domes), or a modelled `Thread`'s face (single-point cut on its axis). The winding lint reads it too."""
    from aicad.thread.feature import Thread

    if any(isinstance(t.feature, Thread) for t in node.local_body.table.faces.get(FaceKey(face), ())):
        return True  # its tooth's flanks and run-out ends: single-point cut as the part turns
    s = BRepAdaptor_Surface(face)
    kind = s.GetType()
    if kind == GeomAbs_Plane:
        return abs(float(np.array(plane_normal(face)) @ axis)) > PARALLEL
    if kind in (GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Torus):
        ax = (s.Cylinder() if kind == GeomAbs_Cylinder else s.Cone() if kind == GeomAbs_Cone else s.Torus()).Axis()
        d, o = ax.Direction(), ax.Location()
        return abs(float(np.array((d.X(), d.Y(), d.Z())) @ axis)) > PARALLEL and \
            _off(np.array((o.X(), o.Y(), o.Z())), axis) < ON_AXIS
    if kind == GeomAbs_Sphere:
        c = s.Sphere().Location()
        return _off(np.array((c.X(), c.Y(), c.Z())), axis) < ON_AXIS
    if kind == GeomAbs_SurfaceOfRevolution:
        ax = s.AxeOfRevolution()
        d, o = ax.Direction(), ax.Location()
        return abs(float(np.array((d.X(), d.Y(), d.Z())) @ axis)) > PARALLEL and \
            _off(np.array((o.X(), o.Y(), o.Z())), axis) < ON_AXIS
    return False


def _off(p, axis) -> float:
    """How far point `p` lies off the line through the origin along `axis`."""
    return float(np.linalg.norm(p - float(p @ axis) * axis))


def _envelope(shape, axis) -> tuple[float, float]:
    """`(diameter, length)`: twice the body's farthest reach from the turn axis and its extent along it, read from
    its box turned so the axis is z (a cylinder's box is tight)."""
    t = gp_Trsf()
    q = gp_Quaternion(gp_Vec(*axis), gp_Vec(0, 0, 1))
    t.SetRotation(q)
    turned = BRepBuilderAPI_Transform(shape, t, True).Shape()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(turned, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    x0, y0, z0, x1, y1, z1 = lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()
    return 2 * max(abs(x0), abs(x1), abs(y0), abs(y1)), z1 - z0


def _density(name) -> float | None:
    from aicad.process import MATERIALS

    return MATERIALS.get(name) if isinstance(name, str) else None


def _direction(axis) -> str:
    for name, d in (("+x", (1, 0, 0)), ("-x", (-1, 0, 0)), ("+y", (0, 1, 0)), ("-y", (0, -1, 0)),
                    ("+z", (0, 0, 1)), ("-z", (0, 0, -1))):
        if float(axis @ np.array(d, float)) > 1 - 1e-9:
            return name
    return "(" + ", ".join(f"{c:g}" for c in axis) + ")"


def blank(node, frame, text: str, material: str, profile) -> str:
    """A turned part's BOM blank (`aicad.process.Process.blank`): the round bar it is turned from, else a forged
    blank."""
    from aicad import turn_rules
    from aicad.process import turn_axis_of

    if frame is None:
        return text
    axis = np.array(turn_axis_of(node.part, None).value, float)
    diameter, length = _envelope(node.local_body.shape, axis / float(np.linalg.norm(axis)))
    bar = turn_rules.bar_for(diameter)
    return text + (f", turned from Ø{bar:g}mm round bar, {round(length + turn_rules.LENGTH_ALLOWANCE, 2):g}mm long"
                   if bar is not None else ", turned from a forged blank")

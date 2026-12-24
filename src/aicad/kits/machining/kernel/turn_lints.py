"""The turning lints, on each `turn` part's body as modelled (`local_body`): a part turned on a lathe about its turn
axis (`aicad.process.turn_axis_of`: its class's `turn_axis`, else +z, through its own origin), from round bar
(`aicad.kits.machining.turn_rules`). The drilled-hole lints (`cnc-hole-depth`, `cnc-small-hole`, `cnc-tap-depth`, `cnc-thread`)
and `cnc-thin-wall` run on a turned part as on a milled one; the milling ones that read a cutter coming down an axis
(`cnc-undercut`, `cnc-inside-corner`, `cnc-setups`, `cnc-stock`) do not: a lathe's tool works the part as it spins.

- `turn-stock` (info): the round bar the part is turned from: its diameter about the turn axis (twice the body's
  farthest reach from the axis) and its length along it, the next bar on `turn_rules.BAR_SIZES` at least
  `DIAMETER_ALLOWANCE` over it, the blank `LENGTH_ALLOWANCE` longer, and the part's mass against its blank's.
- `turn-size` (warning): that diameter or length past what the lathe takes (`[turn] swing` and `length`). A part with no
  round face about its turn axis was drawn somewhere else than it turns: its box is measured, any way round.
- `turn-slender` (a warning past 10 times its diameter, an error past 20): the longest stretch of the outside no wider
  than a diameter, over it: the tool pushes it away unless a steady rest holds it. The bar's own outside is not turned.
- `turn-off-axis` (info): the faces a lathe does not turn: a plane not square to the axis, a cylinder, cone, sphere
  or torus off it, a curve revolved about another axis, and any other surface but a modelled `Thread`'s on the axis
  (single-point cut): a cross hole, a flat, a keyway. Each is drilled or milled in a second setup; grouped by feature, so
  `allow('turn-off-axis', on=self.<feature>, reason=...)` scopes it. A `WrenchFlats`' faces are milled by their
  nature: their finding comes allowed already ("the wrench flats are milled, a second setup"). On a `gear` part (a
  turned blank) the teeth and the hub's keyways are left out: the gear lints read them (`aicad.kits.machining.kernel.gear_lints`)."""
import math

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import (GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_SurfaceOfRevolution,
                         GeomAbs_Torus)

from aicad.kits.machining import cnc_rules, turn_rules as rules
from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic
from aicad.kernel.faces import FaceKey, bounds, extent_along, faces_of, is_planar, plane_normal
from aicad.kernel.common import findings_lint
from aicad.kernel.triangulate import ANGLE, body_mesh

CODES = ("turn-stock", "turn-size", "turn-off-axis", "turn-slender")
PARALLEL = 1 - 1e-6  # |cos| of two directions this close: the same line's
ON_AXIS = 0.01  # mm: an axis or a centre this near the turn axis is on it
FARTHEST = 0.01  # mm: the chord error of the mesh that finds the point farthest from the turn axis


def findings(node, profile) -> list[Diagnostic]:
    """Every turning finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_turn_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_turn_findings"] = (profile, found)
    return found


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)


def _made(node, profile) -> list[Diagnostic]:
    from aicad.process import material_of, turn_axis_of

    part, shape = node.part, node.local_body.shape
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
    out += _size(node, profile, axis, diameter, length)
    # turn-slender
    longest, across, where = _slenderest(node, axis, diameter)
    steady, most = rules.SLENDER
    if longest > steady * across + 1e-6:
        ratio = longest / across
        out.append(Diagnostic(ERROR if ratio > most + 1e-9 else WARNING, "turn-slender", part.path,
                              f"{part.path}: {longest:.4g}mm of it is no wider than Ø{across:.4g}mm, {ratio:.1f} x as "
                              f"long as it is wide: past {steady:g} x it bends from the tool unless a steady rest "
                              f"holds it, and past {most:g} x with one too ({rules.STEADY.title}); fix: make it shorter or "
                              f"wider, or leave it the size of the bar it is cut from ({rules.ROUND_BAR.title}); or "
                              f"allow('turn-slender', reason=...) naming what holds it", source=part._source,
                              measured=f"{ratio:.1f} x its diameter", expected=f"<= {steady:g} x",
                              location=tuple(float(c) for c in where)))
    return out + _off_axis(node, profile, axis)


def step_findings(node, profile, made, step) -> list[Diagnostic]:
    """`turn-off-axis` on the faces a turning step of a part takes to size (`aicad.process.Process.later`), and `turn-size`
    of the whole part, which turns with them: the part's own process makes the blank, so there is no bar."""
    from aicad.process import turn_axis_of

    axis = np.array(turn_axis_of(node.part, profile).value, float)
    axis = axis / float(np.linalg.norm(axis))
    return _size(node, profile, axis, *_envelope(node.local_body.shape, axis)) +\
         _off_axis(node, profile, axis, made.faces(step))


def _size(node, profile, axis, diameter: float, length: float) -> list[Diagnostic]:
    """`turn-size`: `node`'s part, `diameter` about `axis` and `length` along it, against what the lathe takes (`[turn]`)."""
    lathe, part, shape = profile.settings("turn"), node.part, node.local_body.shape
    swing, longest = float(lathe.swing.value), float(lathe.length.value)
    if any(not is_planar(f) and turned(f, axis, node) for f in faces_of(shape)):
        said = f"Ø{diameter:.4g} x {length:.4g}mm"
        fits = diameter <= swing + 0.01 and length <= longest + 0.01
    else:
        low, high = np.reshape(bounds(shape), (2, 3))
        size = sorted(high - low)
        said, fits = " x ".join(f"{s:.4g}" for s in size) + "mm", cnc_rules.fits_in(size, (swing, swing, longest))
    if fits:
        return []
    return [Diagnostic(WARNING, "turn-size", part.path,
                       f"{part.path}: {said}, larger than the lathe takes, Ø{swing:g} x "
                       f"{longest:g}mm ([turn] swing and length; their defaults {rules.HUBS_TURNING.title}); fix: split it "
                       f"into parts that join, or allow('turn-size', reason=...) naming the machine", source=part._source,
                       measured=said, expected=f"within Ø{swing:g} x {longest:g}mm")]


def _off_axis(node, profile, axis, only=None) -> list[Diagnostic]:
    """`turn-off-axis` over `node`'s faces, or `only` those of a step."""
    from aicad.kernel.lint_common import _face_names, _face_sources
    from aicad.process import process_of

    part, out = node.part, []
    names, source = _face_names(node), _face_sources(node)
    # a gear part's teeth and hub keyways are the gear lints' (`gear_lints.cut_faces`), not a second
    # setup's
    skip = set()
    if process_of(part, profile).value == "gear":
        from aicad.kits.machining.kernel.gear_lints import cut_faces

        skip = cut_faces(node, profile)
    groups: dict = {}
    for f in faces_of(node.local_body.shape):
        if FaceKey(f) in skip or only is not None and FaceKey(f) not in only or turned(f, axis, node):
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


def _slenderest(node, axis, diameter: float) -> tuple[float, float, np.ndarray]:
    """`(length, diameter, middle)` of the most slender stretch a lathe turns: the longest run of the outside no wider
    than each diameter it has, over that diameter. A stretch at the bar's own size (a plain cylinder as wide as the
    part, on `BAR_SIZES`) is the bar as it comes, turned by nobody, and ends a run."""
    from aicad.thread.feature import Thread

    as_bar = any(abs(diameter - d) < 1e-6 for d in rules.BAR_SIZES)
    pieces = []  # (from, to, widest radius, turned) along the axis, of each face round it
    for f in faces_of(node.local_body.shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Plane or not turned(f, axis, node):
            continue
        u, v0, v1 = s.FirstUParameter(), s.FirstVParameter(), s.LastVParameter()
        pts = [np.array((p.X(), p.Y(), p.Z())) for p in (s.Value(u, v0 + (v1 - v0) * i / 16) for i in range(17))]
        z, r = [float(p @ axis) for p in pts], [_off(p, axis) for p in pts]
        bar = as_bar and s.GetType() == GeomAbs_Cylinder and abs(2 * r[0] - diameter) < 1e-6 and not any(
            isinstance(t.feature, Thread) for t in node.local_body.table.faces.get(FaceKey(f), ()))
        steps = 1 if s.GetType() == GeomAbs_Cylinder else 16
        for i in range(0, 16, 16 // steps):
            j = i + 16 // steps
            pieces.append((min(z[i], z[j]), max(z[i], z[j]), max(r[i], r[j]), not bar))
    cuts = sorted({round(c, 6) for p in pieces for c in p[:2]})
    outside = []
    for a, b in zip(cuts, cuts[1:]):
        over = [p for p in pieces if p[0] < (a + b) / 2 < p[1]]
        if over:
            widest = max(over, key=lambda p: p[2])
            outside.append((a, b, widest[2] if widest[3] else math.inf))
    best = (0.0, math.inf, 0.0)
    for limit in {round(r, 6) for *_, r in outside if 1e-6 < r < math.inf}:
        run = 0.0
        for a, b, r in outside:
            run = run + b - a if r <= limit + 1e-6 else 0.0
            if run / (2 * limit) > best[0] / best[1]:
                best = (run, 2 * limit, b - run / 2)
    return best[0], best[1], best[2] * axis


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
    """`(diameter, length)`: twice the body's farthest reach from the turn axis, whichever way it lies, and its extent
    along it. A mesh says which way the farthest point lies, the body's own geometry how far it reaches that way."""
    lo, hi = extent_along(shape, (0.0, 0.0, 0.0), axis)
    nodes, _, _ = body_mesh(shape, FARTHEST, ANGLE)
    radial = nodes - np.outer(nodes @ axis, axis)
    far = radial[int(np.argmax(np.einsum("ij,ij->i", radial, radial)))]
    return 2 * extent_along(shape, (0.0, 0.0, 0.0), far / float(np.linalg.norm(far)))[1], hi - lo


def _density(name) -> float | None:
    from aicad.materials import density

    return density(name)


def _direction(axis) -> str:
    for name, d in (("+x", (1, 0, 0)), ("-x", (-1, 0, 0)), ("+y", (0, 1, 0)), ("-y", (0, -1, 0)),
                    ("+z", (0, 0, 1)), ("-z", (0, 0, -1))):
        if float(axis @ np.array(d, float)) > 1 - 1e-9:
            return name
    return "(" + ", ".join(f"{c:g}" for c in axis) + ")"


def blank(node, frame, text: str, material: str, profile) -> str:
    """A turned part's BOM blank (`aicad.process.Process.blank`): the round bar it is turned from, else a forged
    blank."""
    from aicad.kits.machining import turn_rules
    from aicad.process import turn_axis_of

    if frame is None:
        return text
    axis = np.array(turn_axis_of(node.part, None).value, float)
    diameter, length = _envelope(node.local_body.shape, axis / float(np.linalg.norm(axis)))
    bar = turn_rules.bar_for(diameter)
    return text + (f", turned from Ø{bar:g}mm round bar, {round(length + turn_rules.LENGTH_ALLOWANCE, 2):g}mm long"
                   if bar is not None else ", turned from a forged blank")

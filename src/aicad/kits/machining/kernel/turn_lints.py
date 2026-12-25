"""The turning lints, on each `turn` part's body as modelled (`local_body`): a part turned on a lathe about its turn
axis (`aicad.process.turn_axis_of`: its class's `turn_axis`, else +z, through its own origin), from round bar
(`aicad.kits.machining.turn_rules`). The drilled-hole lints (`cnc-hole-depth`, `cnc-small-hole`, `cnc-tap-depth`, `cnc-thread`)
and `cnc-thin-wall` run on a turned part as on a milled one; the milling ones that read a cutter coming down an axis
(`cnc-undercut`, `cnc-inside-corner`, `cnc-setups`, `cnc-stock`) do not: a lathe's tool works the part as it spins.

- `turn-stock` (info): the round bar the part is turned from: its diameter about the turn axis (twice the body's
  farthest reach from the axis) and its length along it, the next bar on `turn_rules.BAR_SIZES` at least
  `DIAMETER_ALLOWANCE` over it, the blank `LENGTH_ALLOWANCE` longer, and the part's mass against its blank's.
- `turn-size` (warning): that diameter or length past what the lathe takes (`[turn] swing` and `length`). A part with no
  round face about its turn axis has its box measured, any way round.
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
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane

from aicad.kits.machining import cnc_rules, turn_rules as rules
from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic
from aicad.kernel.faces import FaceKey, bounds, extent_along, faces_of, is_planar
from aicad.kernel.common import findings_lint
from aicad.kernel.triangulate import ANGLE, body_mesh
from aicad.kernel.turning import turn_line, turned

CODES = ("turn-stock", "turn-size", "turn-off-axis", "turn-slender")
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
    from aicad.process import material_of

    part, shape = node.part, node.local_body.shape
    line = turn_line(node, profile)
    out = []
    # turn-stock
    diameter, length = _envelope(shape, line)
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
                          f"{part.path}: Ø{diameter:.4g} x {length:.4g}mm turned about {line}, {stock}",
                          source=part._source, measured=f"Ø{diameter:.4g}mm",
                          expected=f"Ø{bar:g}mm bar" if bar is not None else "a bar"))
    out += _size(node, profile, line, diameter, length)
    # turn-slender
    longest, across, where = _slenderest(node, line, diameter)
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
    return out + _off_axis(node, profile, line)


def step_findings(node, profile, made, step) -> list[Diagnostic]:
    """`turn-off-axis` on the faces a turning step of a part takes to size (`aicad.process.Process.later`), and `turn-size`
    of the whole part, which turns with them: the part's own process makes the blank, so there is no bar."""
    line = turn_line(node, profile)
    return _size(node, profile, line, *_envelope(node.local_body.shape, line)) +\
         _off_axis(node, profile, line, made.faces(step))


def _size(node, profile, line, diameter: float, length: float) -> list[Diagnostic]:
    """`turn-size`: `node`'s part, `diameter` about `line` and `length` along it, against what the lathe takes (`[turn]`)."""
    lathe, part, shape = profile.settings("turn"), node.part, node.local_body.shape
    swing, longest = float(lathe.swing.value), float(lathe.length.value)
    if any(not is_planar(f) and turned(f, line, node) for f in faces_of(shape)):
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


def _off_axis(node, profile, line, only=None) -> list[Diagnostic]:
    """`turn-off-axis` over `node`'s faces, or `only` those of a step."""
    from aicad.kernel.lint_common import face_names, face_sources
    from aicad.process import process_of

    part, out = node.part, []
    names, source = face_names(node), face_sources(node)
    # a gear part's teeth and hub keyways are the gear lints' (`gear_lints.cut_faces`), not a second
    # setup's
    skip = set()
    if process_of(part, profile).value == "gear":
        from aicad.kits.machining.kernel.gear_lints import cut_faces

        skip = cut_faces(node, profile)
    groups: dict = {}
    for f in faces_of(node.local_body.shape):
        if FaceKey(f) in skip or only is not None and FaceKey(f) not in only or turned(f, line, node):
            continue
        key = source.flags(f)
        groups.setdefault(key, []).append(f)
    for faces in groups.values():
        text = " and ".join(dict.fromkeys(names(f) for f in faces))
        many = f" ({len(faces)} faces)" if len(faces) > 1 else ""
        milled = _milled(faces, node)  # a feature milled by its nature (wrench flats) allows itself
        out.append(Diagnostic(INFO, "turn-off-axis", part.path,
                              f"{text}{many}: not turned about the part's turn axis {line}: drilled or "
                              f"milled in a second setup (a drill press, a mill, or the lathe's live tooling); "
                              f"allow('turn-off-axis', on=..., reason=...) naming the setup",
                              source=source(*faces), flags=source.flags(*faces), measured="off the axis",
                              expected="turned", suppressed_reason=milled))
    return out


def _slenderest(node, line, diameter: float) -> tuple[float, float, np.ndarray]:
    """`(length, diameter, middle)` of the most slender stretch a lathe turns: the longest run of the outside no wider
    than each diameter it has, over that diameter. A stretch at the bar's own size (a plain cylinder as wide as the
    part, on `BAR_SIZES`) is the bar as it comes, turned by nobody, and ends a run."""
    from aicad.thread import Thread

    as_bar = any(abs(diameter - d) < 1e-6 for d in rules.BAR_SIZES)
    pieces = []  # (from, to, widest radius, turned) along the axis, of each face round it
    for f in faces_of(node.local_body.shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Plane or not turned(f, line, node):
            continue
        u, v0, v1 = s.FirstUParameter(), s.FirstVParameter(), s.LastVParameter()
        pts = [np.array((p.X(), p.Y(), p.Z())) for p in (s.Value(u, v0 + (v1 - v0) * i / 16) for i in range(17))]
        z, r = [float(p @ line.d) for p in pts], [line.off(p) for p in pts]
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
    return best[0], best[1], line.o + best[2] * line.d


def _milled(faces, node) -> str | None:
    """The reason a group of off-axis faces is milled by its feature's nature: every face made by a `WrenchFlats`
    (its `MILLED`), else None."""
    from aicad.core.flats import WrenchFlats

    table = node.local_body.table.faces
    if all(any(isinstance(t.feature, WrenchFlats) for t in table.get(FaceKey(f), ())) for f in faces):
        return WrenchFlats.MILLED
    return None


def _envelope(shape, line) -> tuple[float, float]:
    """`(diameter, length)`: twice the body's farthest reach from the turn axis, whichever way it lies, and its extent
    along it. A mesh says which way the farthest point lies, the body's own geometry how far it reaches that way."""
    lo, hi = extent_along(shape, line.o, line.d)
    nodes, _, _ = body_mesh(shape, FARTHEST, ANGLE)
    radial = line.out(nodes)
    far = radial[int(np.argmax(np.einsum("ij,ij->i", radial, radial)))]
    return 2 * extent_along(shape, line.o, far / float(np.linalg.norm(far)))[1], hi - lo


def _density(name) -> float | None:
    from aicad.materials import density

    return density(name)


def blank(node, frame, text: str, material: str, profile) -> str:
    """A turned part's BOM blank (`aicad.process.Process.blank`): the round bar it is turned from, else a forged
    blank."""
    from aicad.kits.machining import turn_rules

    if frame is None:
        return text
    diameter, length = _envelope(node.local_body.shape, turn_line(node, profile))
    bar = turn_rules.bar_for(diameter)
    return text + (f", turned from Ø{bar:g}mm round bar, {round(length + turn_rules.LENGTH_ALLOWANCE, 2):g}mm long"
                   if bar is not None else ", turned from a forged blank")

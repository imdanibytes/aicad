"""The gear-cutting lints, on each `gear` part's body as modelled (`local_body`): a blank turned about the part's turn
axis (`aicad.process.turn_axis_of`, +z by default), its teeth then hobbed or shaped (its class's `gear_method`,
`aicad.kits.machining.gear_rules`). The turned part's lints run on it too (`turn-stock`, `turn-off-axis` and the drilled-hole ones);
`turn-off-axis` leaves out the faces these lints read: the teeth and the hub's keyways (`cut_faces`).

**The teeth are read from the body, not from a spec.** Of the faces a lathe does not turn (`turn_lints.turned`), a
toothed band is a set of at least `MIN_FACES` faces spanning the same stretch of the axis and one ring of radii,
spread all round it (each of `SECTORS` sectors holds some of them): a hobbed or shaped gear's flanks, fillets and
(helical) lands. A keyway shares a wheel's stretch but lies on a ring of its own, nearer the axis, and has too few
faces; a cross hole or a flat is neither all round nor many. The band's radii are the teeth's root and tip, its
stretch the face width; the teeth are counted where the flanks' edges on an end of the band cross the circle half
way up them, two to a tooth (`_count`). A part's `spec` (a
`mech.GearSpec`: `SpurGear`'s, or a shaft's with its pinion cut on it) gives the module, the teeth and the helix
exactly; without one the module is read as the tooth depth over 2.25 (ISO 53's basic rack) and the helix as none.

- `gear-runout` (error, allowable): a shoulder wider than a band's root closer along the axis to the teeth's end than
  the cutter needs: a hob's run-out (`gear_rules.hob_runout`: its outside diameter by module, `hob_for`, or the
  class's `hob_d`, the tooth depth and the helix), or a shaper's over-travel into a relief groove below the root
  (`gear_rules.shaper_overtravel`). It flags the shoulder's faces, so `allow('gear-runout', on=self.collar, ...)`
  scopes it.
- `gear-keyway` (warning, allowable): a hub keyway (faces neither turned nor teeth that meet a bore, an inside
  cylinder on the axis) that does not run the bore's whole length or is not parallel to the axis: a broach can't
  cut it, it is slotted (a slotting machine or a shaper) or the hub is designed otherwise.
- `gear-teeth` (info): each band's method, module, teeth and helix where the spec or the body gives them, its face
  width, root and tip, and the room its cutter needs past each end."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt, gp_Vec

from aicad.kits.machining import gear_rules as rules
from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic
from aicad.kernel.faces import FaceKey, faces_of, plane_normal
from aicad.kits.machining.kernel.turn_lints import PARALLEL, _direction, turned
from aicad.kernel.common import findings_lint
from aicad.core.part_fields import optional

CODES = ("gear-runout", "gear-keyway", "gear-teeth")
MIN_FACES = 12  # a band has at least this many faces: six teeth's two flanks (a hex is six faces)
SECTORS = 12  # and some of them in each of this many sectors round the axis
TOL = 0.01  # mm: two stretches or rings this close are one; a shoulder this far over the root is wider
EDGE_SAMPLES = 9  # points along each edge a face's stretch and ring are read from


@dataclass(frozen=True)
class _Band:
    """A toothed band: its stretch `z0` to `z1` along the axis, its `root` and `tip` radii (mm), its faces (`keys`,
    FaceKeys), the teeth counted round it (`teeth`, None where the count found none) and whether they are `internal`
    (a ring's: their tips point at the axis, so the root is the band's outer radius and the tip its inner)."""

    z0: float
    z1: float
    root: float
    tip: float
    keys: frozenset
    teeth: int | None
    internal: bool = False

    @property
    def depth(self) -> float:
        return abs(self.tip - self.root)

    def inside(self, r: float) -> bool:
        """Whether radius `r` is on the cutter's side of the root (below an external band's, above an internal's)
        by more than `TOL`: material there is no shoulder."""
        return r <= self.root + TOL if not self.internal else r >= self.root - TOL


@dataclass(frozen=True)
class Keyway:
    """A hub keyway: its faces (`faces`), its stretch (`z0`, `z1`), the bore's it meets (`b0`, `b1`), the bore's
    radius and whether every face runs parallel to the axis (`parallel`)."""

    faces: tuple
    z0: float
    z1: float
    b0: float
    b1: float
    r: float
    parallel: bool

    @property
    def through(self) -> bool:
        return self.z0 <= self.b0 + TOL and self.z1 >= self.b1 - TOL


def findings(node, profile) -> list[Diagnostic]:
    """Every gear-cutting finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_gear_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_gear_findings"] = (profile, found)
    return found


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)


# --- reading the body -------------------------------------------------------------------------------------------


class _Body:
    """One part's body read about its turn axis: each face's edge samples as (z along the axis, r off it, angle
    round it), made once per edge."""

    def __init__(self, node, axis):
        self.node, self.shape, self.axis = node, node.local_body.shape, axis
        e1 = np.cross(axis, (1.0, 0.0, 0.0) if abs(axis[0]) < 0.9 else (0.0, 1.0, 0.0))
        self.e1 = e1 / float(np.linalg.norm(e1))
        self.e2 = np.cross(axis, self.e1)
        self.faces = faces_of(self.shape)
        self._edges: dict = {}
        self._samples: dict = {}
        self._turned: dict = {}

    def turned(self, f) -> bool:
        key = FaceKey(f)
        if key not in self._turned:
            self._turned[key] = turned(f, self.axis, self.node)
        return self._turned[key]

    def cyl(self, p) -> tuple:
        p = np.asarray(p, float)
        z = float(p @ self.axis)
        q = p - z * self.axis
        return z, float(np.linalg.norm(q)), math.atan2(float(q @ self.e2), float(q @ self.e1))

    def edges(self, f) -> list:
        out = []
        ex = TopExp_Explorer(f, TopAbs_EDGE)
        while ex.More():
            out.append(TopoDS.Edge(ex.Current()))
            ex.Next()
        return out

    def _edge(self, e) -> list:
        for known, pts in self._edges.get(hash(e), ()):
            if known.IsSame(e):
                return pts
        pts = []
        if not BRep_Tool.Degenerated_s(e):
            c = BRepAdaptor_Curve(e)
            t0, t1 = c.FirstParameter(), c.LastParameter()
            for k in range(EDGE_SAMPLES):
                p = c.Value(t0 + (t1 - t0) * k / (EDGE_SAMPLES - 1))
                pts.append(self.cyl((p.X(), p.Y(), p.Z())))
        self._edges.setdefault(hash(e), []).append((e, pts))
        return pts

    def samples(self, f) -> list:
        key = FaceKey(f)
        if key not in self._samples:
            self._samples[key] = [s for e in self.edges(f) for s in self._edge(e)]
        return self._samples[key]

    def span(self, f) -> tuple:
        """`(z0, z1, r0, r1)` of face `f`'s edges."""
        s = self.samples(f)
        if not s:
            return 0.0, 0.0, 0.0, 0.0
        zs, rs = [p[0] for p in s], [p[1] for p in s]
        return min(zs), max(zs), min(rs), max(rs)


def _merge(items, lo, hi) -> list:
    """`items` grouped where their `[lo(item), hi(item)]` intervals overlap within `TOL` (sorted by `lo`)."""
    groups: list = []
    for it in sorted(items, key=lo):
        if groups and lo(it) <= groups[-1][1] + TOL:
            groups[-1][0].append(it)
            groups[-1][1] = max(groups[-1][1], hi(it))
        else:
            groups.append([[it], hi(it)])
    return [g[0] for g in groups]


def _same_stretch(items) -> list:
    """`items` (`(face, span)`) grouped by the same stretch along the axis, both ends within `TOL`."""
    groups: list = []
    for it in sorted(items, key=lambda x: (x[1][0], x[1][1])):
        for g in groups:
            if abs(g[0][1][0] - it[1][0]) <= TOL and abs(g[0][1][1] - it[1][1]) <= TOL:
                g.append(it)
                break
        else:
            groups.append([it])
    return groups


def bands(body: _Body) -> list[_Band]:
    """The body's toothed bands (the module docstring), by their stretch along the axis."""
    memo = body.node.__dict__.get("_gear_bands")
    if memo is not None:
        return memo
    free = [(f, body.span(f)) for f in body.faces if not body.turned(f)]
    out = []
    for stretch in _same_stretch([it for it in free if it[1][1] - it[1][0] > TOL]):
        for ring in _merge(stretch, lambda x: x[1][2], lambda x: x[1][3]):
            if len(ring) < MIN_FACES:
                continue
            sectors = {int(((a + math.pi) / (2 * math.pi)) * SECTORS) % SECTORS
                       for f, _ in ring for (_, r, a) in body.samples(f) if r > 1e-6}
            if len(sectors) < SECTORS:
                continue
            z0, z1 = min(s[0] for _, s in ring), max(s[1] for _, s in ring)
            lo, hi = min(s[2] for _, s in ring), max(s[3] for _, s in ring)
            if hi - lo <= TOL:
                continue
            inner = _internal(body, z0, z1, lo, hi)
            root, tip = (hi, lo) if inner else (lo, hi)
            out.append(_Band(z0, z1, root, tip, frozenset(FaceKey(f) for f, _ in ring),
                            _count(body, [f for f, _ in ring], z0, z1, (lo + hi) / 2), inner))
    out.sort(key=lambda b: b.z0)
    body.node.__dict__["_gear_bands"] = out
    return out


def _internal(body: _Body, z0: float, z1: float, lo: float, hi: float) -> bool:
    """Whether a band from radius `lo` to `hi` is of internal teeth: the part's spec says so where it has one (a
    `mech.GearSpec`), else the band's facing: material just outside its outer radius and none just inside its inner,
    all round (a ring), where an external gear's blank is inside its root."""
    spec = _spec(body.node.part)
    if spec is not None:
        return bool(spec.internal)
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN

    k = BRepClass3d_SolidClassifier(body.shape)
    z = (z0 + z1) / 2

    def solid(r, a) -> bool:
        p = z * body.axis + r * (math.cos(a) * body.e1 + math.sin(a) * body.e2)
        k.Perform(gp_Pnt(*(float(c) for c in p)), 1e-7)
        return k.State() == TopAbs_IN

    turns = [2 * math.pi * i / 8 for i in range(8)]
    return all(solid(hi + 4 * TOL, a) for a in turns) and not any(solid(max(lo - 4 * TOL, 0.0), a) for a in turns)


def _count(body: _Body, faces, z0: float, z1: float, r: float) -> int | None:
    """The teeth of a band of `faces`: its edges lying on one end of the band (at `z0`, else `z1`: the tooth profile
    there, a helical gear's too) crossing the circle of radius `r` half way up the teeth, two crossings to a tooth;
    None where neither end gives an even count over 0 (a chamfered or crowned end)."""
    for end in (z0, z1):
        seen: dict = {}
        crossings = 0
        for f in faces:
            for e in body.edges(f):
                bucket = seen.setdefault(hash(e), [])
                if any(e.IsSame(g) for g in bucket):
                    continue
                bucket.append(e)
                pts = body._edge(e)
                if not pts or any(abs(p[0] - end) > TOL for p in pts):
                    continue
                sides = [p[1] > r + TOL for p in pts]  # a point on the circle is inside it, in both edges that end there
                crossings += sum(a != b for a, b in zip(sides, sides[1:]))
        if crossings and crossings % 2 == 0:
            return crossings // 2
    return None


def _normal(f) -> np.ndarray | None:
    """`f`'s outward unit normal at the middle of its UV box (the face's orientation read), or None."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(f).Normal((u0 + u1) / 2, (v0 + v1) / 2, p, n)
    m = n.Magnitude()
    return None if m < 1e-12 else np.array((n.X(), n.Y(), n.Z())) / m


def _bore(body: _Body, f) -> bool:
    """Whether `f` is an inside cylinder on the axis (a bore: its outward normal points at the axis)."""
    s = BRepAdaptor_Surface(f)
    if s.GetType() != GeomAbs_Cylinder or not body.turned(f):
        return False
    u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
    p = s.Value((u0 + u1) / 2, (v0 + v1) / 2)
    q = np.array((p.X(), p.Y(), p.Z()))
    radial = q - float(q @ body.axis) * body.axis
    n = _normal(f)
    return n is not None and float(np.linalg.norm(radial)) > 1e-6 and float(n @ radial) < 0


def _parallel(body: _Body, f) -> bool:
    """Whether a broach drawn along the axis makes `f`: a plane or a cylinder whose generators run along it."""
    s = BRepAdaptor_Surface(f)
    kind = s.GetType()
    if kind == GeomAbs_Plane:
        return abs(float(np.array(plane_normal(f)) @ body.axis)) < 1 - PARALLEL
    if kind == GeomAbs_Cylinder:
        d = s.Cylinder().Axis().Direction()
        return abs(float(np.array((d.X(), d.Y(), d.Z())) @ body.axis)) > PARALLEL
    return False


def keyways(body: _Body, teeth: frozenset) -> list[Keyway]:
    """The hub keyways: each connected set of faces neither turned nor teeth that shares an edge with a bore."""
    free = [f for f in body.faces if not body.turned(f) and FaceKey(f) not in teeth]
    if not free:
        return []
    bores = [f for f in body.faces if _bore(body, f)]
    if not bores:
        return []

    def touch(a, b) -> bool:
        return any(e.IsSame(g) for e in body.edges(a) for g in body.edges(b))

    seen, out = set(), []
    for start in free:
        if FaceKey(start) in seen:
            continue
        group, todo = [], [start]
        seen.add(FaceKey(start))
        while todo:
            f = todo.pop()
            group.append(f)
            for g in free:
                if FaceKey(g) not in seen and touch(f, g):
                    seen.add(FaceKey(g))
                    todo.append(g)
        met = [b for b in bores if any(touch(f, b) for f in group)]
        if not met:
            continue  # a shaft's keyseat, a flat: milled, `turn-off-axis`'s
        spans = [body.span(f) for f in group]
        bspans = [body.span(b) for b in met]
        out.append(Keyway(tuple(group), min(s[0] for s in spans), max(s[1] for s in spans),
                          min(s[0] for s in bspans), max(s[1] for s in bspans), min(s[2] for s in bspans),
                          all(_parallel(body, f) for f in group)))
    return out


def _body(node, profile) -> _Body:
    from aicad.process import turn_axis_of

    memo = node.__dict__.get("_gear_body")
    if memo is not None:
        return memo
    axis = np.array(turn_axis_of(node.part, profile).value, float)
    body = _Body(node, axis / float(np.linalg.norm(axis)))
    node.__dict__["_gear_body"] = body
    return body


def cut_faces(node, profile) -> set:
    """The FaceKeys of the faces the gear lints read: every band's teeth and the hub keyways (`turn-off-axis` leaves
    them out on a gear part)."""
    body = _body(node, profile)
    teeth = frozenset().union(*(b.keys for b in bands(body)))
    return set(teeth) | {FaceKey(f) for k in keyways(body, teeth) for f in k.faces}


# --- the findings -----------------------------------------------------------------------------------------------


def _spec(part):
    """The part's `mech.GearSpec` (a `SpurGear`'s, or a shaft's `spec = P1`), or None."""
    from aicad.kits.mech.spec import GearSpec

    spec = optional(part, "spec")
    return spec if isinstance(spec, GearSpec) else None


def _reading(part, band: _Band) -> tuple:
    """`(module, teeth, helix deg, words)` of a band: from the part's spec where it has one whose teeth match the
    band's count (or no count was made), else read off the band."""
    spec = _spec(part)
    if spec is not None and (band.teeth is None or band.teeth == spec.teeth):
        helix = abs(float(spec.helix_angle.value)) if spec.helical else 0.0
        hand = f" {spec.hand}-hand" if spec.helical and getattr(spec, "hand", None) else ""
        words = (f"m{spec.module.value:g}, {spec.teeth} teeth" + (f", {helix:g}deg{hand} helix" if helix else ", spur")
                 + " (its spec)")
        return float(spec.module.value), spec.teeth, helix, words
    module = band.depth / 2.25
    teeth = f"{band.teeth} teeth" if band.teeth else "teeth not counted"
    return module, band.teeth, 0.0, (f"about m{module:.3g} (its depth {band.depth:.3g}mm over 2.25), {teeth}, "
                                     f"helix not read (taken as spur: give the part a mech.GearSpec as spec)")


def _method(part, band: _Band) -> str:
    """How `band`'s teeth are cut: the part's `gear_method`, but internal teeth are shaped (a hob cuts external teeth
    only: `_made` errs where the part says "hob" of teeth read internal off its body)."""
    return "shape" if band.internal else rules.method_of(part)


def _past(band: _Band) -> str:
    """Where the cutter's room is, from the teeth: below an external band's root, beyond an internal band's."""
    return "beyond" if band.internal else "below"


def room(part, band: _Band) -> tuple[float, str]:
    """`(mm, words)`: how far past each end of `band` its cutter needs the blank clear of the root (below an external
    band's, beyond an internal band's)."""
    method = _method(part, band)
    module, _, helix, _ = _reading(part, band)
    if method == "shape":
        need = rules.shaper_overtravel(module)
        return need, (f"a shaper's over-travel ({rules.SHAPER_RUN.title}: {rules.SHAPER_BASE:g}mm + "
                      f"{rules.SHAPER_PER_MODULE:g} x m{module:.3g}), into a relief groove {_past(band)} the root")
    own = rules.hob_d_of(part)
    hob = own if own is not None else rules.hob_for(module)
    hob_words = f"the part's hob_d Ø{hob:g}" if own is not None else f"a Ø{hob:g} hob for m{module:.3g} " \
                                                                      f"({rules.HOB_SIZES.title}, typical)"
    if band.depth > hob / 2:
        return float("inf"), f"{hob_words}, whose arbor the {band.depth:.3g}mm teeth would reach (over half its diameter)"
    need = rules.hob_runout(band.depth, hob, helix)
    cos = f" / cos {helix:g}deg" if helix else ""
    return need, f"{hob_words}'s run-out, sqrt({band.depth:.3g} x ({hob:g} - {band.depth:.3g})){cos}"


def _on_axis(body: _Body, f, z: float) -> bool:
    """Whether plane face `f` holds the axis's point `z` along it (a disc across the axis, not a ring round it)."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON

    if abs(abs(float(np.array(plane_normal(f)) @ body.axis)) - 1) > 1e-9:
        return False
    p = z * body.axis
    state = BRepClass_FaceClassifier(f, gp_Pnt(*(float(c) for c in p)), 1e-6).State()
    return state in (TopAbs_IN, TopAbs_ON)


def _shoulders(body: _Body, band: _Band) -> dict:
    """`{"below"/"above": (gap mm, faces, radius)}`: the nearest material past `band`'s root on each side along the
    axis (wider than an external band's root, narrower than an internal band's: in the cutter's way), from faces
    outside the band's stretch (a plane facing away from the teeth, the teeth's own end, is not a shoulder)."""
    near: dict = {}
    for f in body.faces:
        if FaceKey(f) in band.keys:
            continue
        z0, z1, r0, r1 = body.span(f)
        plane = BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane
        # a disc across the axis (a cup's web) reaches the axis though its edges don't: internal teeth's shoulder
        centre = band.internal and plane and _on_axis(body, f, z0)
        if band.inside(r1 if not band.internal else 0.0 if centre else r0):
            continue
        side = "below" if z1 <= band.z0 + TOL else "above" if z0 >= band.z1 - TOL else None
        if side is None:
            continue
        if plane:
            n = float(np.array(plane_normal(f)) @ body.axis)
            if (side == "below" and n < 0) or (side == "above" and n > 0):
                continue  # facing away from the teeth: their end, or a collar's far side
        pts = [p for p in body.samples(f) if not band.inside(p[1])] + ([(z0, 0.0, 0.0)] if centre else [])
        if not pts:
            continue
        gap = band.z0 - max(p[0] for p in pts) if side == "below" else min(p[0] for p in pts) - band.z1
        gap = max(gap, 0.0)
        r = (min if band.internal else max)(p[1] for p in pts)
        got = near.get(side)
        if got is None or gap < got[0] - TOL:
            near[side] = (gap, [f], r)
        elif abs(gap - got[0]) <= TOL:
            got[1].append(f)
            near[side] = (got[0], got[1], (min if band.internal else max)(got[2], r))
    return near


def _made(node, profile) -> list[Diagnostic]:
    from aicad.kernel.lint_common import face_names, face_sources

    part = node.part
    body = _body(node, profile)
    names, source = face_names(node), face_sources(node)
    method = rules.method_of(part)
    out = []
    found = bands(body)
    if not found:
        out.append(Diagnostic(INFO, "gear-teeth", part.path,
                              f"{part.path}: a gear part with no teeth found on its body (a band of faces all round "
                              f"its turn axis {_direction(body.axis)}, at least {MIN_FACES}): its process is turn "
                              f"if it is a plain turned part", source=part._source, measured="no teeth",
                              expected="teeth"))
    for band in found:
        _, _, _, words = _reading(part, band)
        need, how = room(part, band)
        cut = "hobbed" if _method(part, band) == "hob" else "shaped"
        kind = "internal teeth" if band.internal else "teeth"
        out.append(Diagnostic(INFO, "gear-teeth", part.path,
                              f"{part.path}: {kind} {cut}, {words}; {band.z1 - band.z0:.4g}mm face from "
                              f"{band.z0:.4g} to {band.z1:.4g}mm along {_direction(body.axis)}, root Ø"
                              f"{2 * band.root:.4g}, tip Ø{2 * band.tip:.4g}; {need:.3g}mm clear {_past(band)} the "
                              f"root past each end ({how})", source=part._source,
                              measured=f"Ø{2 * band.tip:.4g}mm tip", expected=_method(part, band)))
        # "hob" said of teeth read internal off the body (an internal spec refuses it earlier; unsaid, they are shaped)
        if band.internal and method == "hob" and rules.declared_value(part, "gear_method")[1] is not None:
            faces = [f for f in body.faces if FaceKey(f) in band.keys]
            out.append(Diagnostic(ERROR, "gear-runout", part.path,
                                  f"{part.path}: gear_method = \"hob\", but its teeth are internal (root Ø"
                                  f"{2 * band.root:.4g} outside tip Ø{2 * band.tip:.4g}): a hob cuts external teeth "
                                  f"only; shape them (gear_method = \"shape\"), or give the part its "
                                  f"mech.GearSpec(..., internal=True) as spec", source=source(*faces),
                                  flags=source.flags(*faces), measured="internal teeth", expected="shape"))
        for side, (gap, faces, r) in _shoulders(body, band).items():
            if gap >= need - 1e-6:
                continue
            text = " and ".join(dict.fromkeys(names(f) for f in faces))
            end = "start" if side == "below" else "end"
            clear = (f"bore it out past Ø{2 * band.root:.4g} there" if band.internal
                     else f"turn it below Ø{2 * band.root:.4g} there")
            fix = (f"move it {need:.3g}mm off the teeth (it is {gap:.3g}), {clear}, "
                   + ("or shape the teeth (gear_method = \"shape\") over a relief groove; "
                      if _method(part, band) == "hob" else f"or cut a relief groove that wide {_past(band)} the root; ")
                   + "or allow('gear-runout', on=..., reason=...) naming how they are cut")
            than = "narrower than the internal teeth's root" if band.internal else "wider than the teeth's root"
            out.append(Diagnostic(ERROR, "gear-runout", part.path,
                                  f"{text}: Ø{2 * r:.4g}, {than} Ø{2 * band.root:.4g}, "
                                  f"{gap:.3g}mm past the teeth's {end} along the axis: the {cut} teeth need "
                                  f"{need:.3g}mm ({how}): {fix}", source=source(*faces), flags=source.flags(*faces),
                                  measured=f"{gap:.3g}mm", expected=f">= {need:.3g}mm"))
    teeth = frozenset().union(*(b.keys for b in found))
    for k in keyways(body, teeth):
        if k.through and k.parallel:
            continue  # broached
        why = [] if k.through else [f"runs {k.z0:.4g} to {k.z1:.4g}mm of its bore's {k.b0:.4g} to {k.b1:.4g}"]
        if not k.parallel:
            why.append("is not parallel to the axis")
        text = " and ".join(dict.fromkeys(names(f) for f in k.faces))
        many = f" ({len(k.faces)} faces)" if len(k.faces) > 1 else ""
        out.append(Diagnostic(WARNING, "gear-keyway", part.path,
                              f"{text}{many}: a keyway in the Ø{2 * k.r:.4g} bore that {' and '.join(why)}: a broach "
                              f"is drawn right through the bore along its axis, so it can't cut this; slot it (a "
                              f"slotting machine or a shaper), run it through the bore, or allow('gear-keyway', "
                              f"on=..., reason=...) naming how it is cut", source=source(*k.faces),
                              flags=source.flags(*k.faces), measured="not through" if not k.through else "tilted",
                              expected="through the bore, along the axis"))
    return out


# --- the BOM and the drawing ------------------------------------------------------------------------------------


def blank(node, frame, text: str, material: str, profile) -> str:
    """A gear part's BOM blank (`aicad.process.Process.blank`): the round bar its blank is turned from, then how its
    teeth are cut."""
    from aicad.kits.machining.kernel.turn_lints import blank as turned_blank

    return turned_blank(node, frame, text, material, profile) + teeth_words(node, profile)


def teeth_words(node, profile) -> str:
    """`, its teeth hobbed (m1.5, 19 teeth)`: how a gear part's teeth are cut, "" for no body."""
    if node.local_body is None:
        return ""
    found = bands(_body(node, profile))
    method = "shape" if found and all(b.internal for b in found) else rules.method_of(node.part)
    cut = "hobbed" if method == "hob" else "shaped"
    if not found:
        return f", its teeth {cut}"
    read = []
    for b in found:
        module, teeth, _, _ = _reading(node.part, b)
        exact = _spec(node.part) is not None and (b.teeth is None or b.teeth == _spec(node.part).teeth)
        read.append(f"m{module:g}" if exact else f"about m{module:.2g}")
        read[-1] += f", {teeth} teeth" if teeth else ""
    return f", its teeth {cut} ({'; '.join(read)})"


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """The gear process's drawing hook (`aicad.process.Process.drawing`): `(notes, covered)`, a gear part's note on its
    drawing (none for any other part): how its teeth are cut. It covers no feature."""
    from aicad.process import process_of

    if node.local_body is None or process_of(node.part, profile).value != "gear":
        return [], set()
    words = teeth_words(node, profile).lstrip(", ")
    return [f"TEETH: {words[len('its teeth '):] if words.startswith('its teeth ') else words}; the blank turned, "
            f"then the teeth cut to the gear's data"], set()

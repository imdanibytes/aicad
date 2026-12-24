"""The fab pack's hole tables (F1 spec §3, the feasibility study §3, its `holes.py` ported): every hole of a machined
part at its mouth in the shop frame, read from the part's `Holes` features and its clips' mount holes, never from the
B-rep alone. The B-rep is read for one thing: a concave bore no feature or mount lists, a cored one's row or an
`unlisted-hole`.

- `hole_rows`: one part's rows (letters by feature in declaration order, numbers by face, x, y) and its findings.
- `pack_hole_rows`: every machined part below a root.
- `brep_holes`: the B-rep's holes, concave cylinder and cone faces of at least half a turn grouped coaxially and
  contiguously (a counterbore, a bore and a cone are one hole); at some radius a whole turn (W4: a slot end is not).
- `screw_hole_ids`: the hole instances each screw uses, with the BOM id of its fastener row (the `for` column)."""
import math
from dataclasses import dataclass, field, replace

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Pnt

from aicad.diagnostics import WARNING, Diagnostic
from aicad.fab.tables import HoleCall, HoleRow
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.lint_common import feature_faces
from aicad.kernel.made import Made, cored_test
from aicad.core.vec import dot as _dot
from aicad.kit.output_section import each
from aicad.traits import has

TOL = 0.01  # mm: a feature's axis lies on a B-rep hole's within this, and its mouth within it along the hole
FACE_ORDER = ("+Z", "-Z", "+X", "-X", "+Y", "-Y")  # the order holes on different faces are numbered in
KINDS = {"nut_trap": "nut trap", "belt_clamp": "belt clamp"}


@dataclass(frozen=True)
class BrepHole:
    """One hole in a body's B-rep: `origin` and unit `dir` of its axis, `lo` and `hi` its extent along `dir` from
    `origin` (mm), `radii` its distinct radii (bore, seat, cone), `walls` its faces."""

    origin: tuple
    dir: tuple
    lo: float
    hi: float
    radii: tuple
    walls: tuple = field(compare=False)

    @property
    def length(self) -> float:
        return self.hi - self.lo

    def at(self, t: float) -> tuple:
        return tuple(o + t * d for o, d in zip(self.origin, self.dir))


def _off_axis(p, origin, d) -> tuple[float, float]:
    """`(how far p is off the axis through origin along d, p's coordinate along d)`."""
    w = tuple(x - y for x, y in zip(p, origin))
    t = _dot(w, d)
    return math.sqrt(max(0.0, _dot(w, w) - t * t)), t


def brep_holes(shape, whole: bool = True) -> list[BrepHole]:
    """The holes in `shape`'s B-rep: its concave cylinder and cone faces that span at least half a turn (a fillet or
    a boss is not a hole) and, at some radius, a whole turn between them (W4: a slot's end is not), grouped coaxially (parallel within 1e-6, axes within 0.01mm) and contiguously (touching
    along the axis within 0.01mm), so a counterbore, its bore and its cone are one hole.

    `whole=False` (O2 T1) also keeps the bores a cut leaves open, a concave face of any part of a turn: a hole that
    breaks out of a face by design (a key channel, a nut pocket into a trench), a half-bore of a split clamp, a
    slot's round ends. Only a reader that matches a declared hole's axis and diameter should ask for them: a concave
    fillet is one too."""
    classifier = BRepClass3d_SolidClassifier(shape)
    found = []
    for f in faces_of(shape):
        s = BRepAdaptor_Surface(f)
        kind = s.GetType()
        if kind not in (GeomAbs_Cylinder, GeomAbs_Cone):
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
        if whole and u1 - u0 < math.pi - 1e-6:
            continue
        axis = s.Cylinder().Axis() if kind == GeomAbs_Cylinder else s.Cone().Axis()
        o, d = axis.Location(), axis.Direction()
        origin, direction = (o.X(), o.Y(), o.Z()), (d.X(), d.Y(), d.Z())
        um, vm = (u0 + u1) / 2, (v0 + v1) / 2
        p = s.Value(um, vm)
        dist = _off_axis((p.X(), p.Y(), p.Z()), origin, direction)[0]

        def solid_inside(u, v) -> bool:  # just toward the axis from (u, v): material there, a boss or a shaft
            q = s.Value(u, v)
            pt = (q.X(), q.Y(), q.Z())
            r, t = _off_axis(pt, origin, direction)
            foot = tuple(oo + t * dd for oo, dd in zip(origin, direction))
            radial = tuple((a - b) / r for a, b in zip(pt, foot)) if r > 1e-9 else (0, 0, 0)
            classifier.Perform(gp_Pnt(*(a - min(0.05, r / 4) * b for a, b in zip(pt, radial))), 1e-7)
            return classifier.State() == TopAbs_IN

        # probed at 4 x 3 points, not one: a cross hole through a shaft's head (the vise's handle bar) leaves air
        # just inside it at some of them, which read alone made the head a Ø30 hole
        if any(solid_inside(u0 + (u1 - u0) * (i + 0.5) / 4, v0 + (v1 - v0) * (j + 0.5) / 3)
               for i in range(4) for j in range(3)):
            continue
        ends = []
        for v in (v0, v1):
            q = s.Value(um, v)
            ends.append(_off_axis((q.X(), q.Y(), q.Z()), origin, direction)[1])
        found.append({"origin": origin, "dir": direction, "r": dist, "lo": min(ends), "hi": max(ends), "turn": u1 - u0, "face": f})
    groups: list = []
    for h in found:
        for g in groups:
            if abs(abs(_dot(g["dir"], h["dir"])) - 1) < 1e-6 and _off_axis(h["origin"], g["origin"], g["dir"])[0] < TOL:
                lo, hi = _along(g, h)
                if lo <= g["hi"] + TOL and hi >= g["lo"] - TOL:
                    g["faces"].append(h)
                    g["lo"], g["hi"] = min(g["lo"], lo), max(g["hi"], hi)
                    break
        else:
            groups.append({"origin": h["origin"], "dir": h["dir"], "faces": [h], "lo": h["lo"], "hi": h["hi"]})
    return [BrepHole(g["origin"], g["dir"], g["lo"], g["hi"], tuple(sorted({round(f["r"], 3) for f in g["faces"]})),
                     tuple(f["face"] for f in g["faces"])) for g in groups if not whole or _closes(g["faces"])]


def _closes(faces) -> bool:
    """W4: whether some radius of a hole's faces goes the whole way round (a drilled bore, often two half faces). A
    milled slot's round end, or a notch, is only half a turn at each radius: the cut's own, not a hole."""
    turns: dict = {}
    for f in faces:
        turns[round(f["r"], 3)] = turns.get(round(f["r"], 3), 0.0) + f["turn"]
    return max(turns.values()) > 2 * math.pi - 1e-3


def _along(g, h) -> tuple[float, float]:
    """`h`'s extent along `g`'s axis (from g's origin)."""
    ts = [_off_axis(tuple(o + t * d for o, d in zip(h["origin"], h["dir"])), g["origin"], g["dir"])[1]
          for t in (h["lo"], h["hi"])]
    return min(ts), max(ts)


# --- one part's rows --------------------------------------------------------------------------------------------


def letters(i: int) -> str:
    """A, B, ... Z, AA, AB, ... for feature number `i` from 0."""
    out = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        out = chr(65 + r) + out
    return out


def _g(x: float) -> str:
    return f"{round(x, 3) + 0.0:g}"


def _face_name(frame, n) -> str:
    """The shop-frame name ("+Z") of the face whose outward normal is `n` in the part's own axes."""
    v = np.array(frame.rotation, float) @ np.asarray(n, float)
    k = int(np.argmax(np.abs(v)))
    return ("+" if v[k] > 0 else "-") + "XYZ"[k]


LEAN = 0.05  # deg: a hole this near a shop axis is square to its face


def _lean(frame, d) -> str:
    """How far a hole drilled along `d` (part axes) leans from the shop axis it is called out along, and which way
    its drill runs as it goes in: `12° off square toward -X`, or between two axes `toward 30° from +X to +Y`; "" for
    one square to it (`LEAN`)."""
    v = np.array(frame.rotation, float) @ np.asarray(d, float)
    k = int(np.argmax(np.abs(v)))
    across = [(abs(float(v[j])), ("+" if v[j] > 0 else "-") + "XYZ"[j]) for j in range(3) if j != k]
    side = math.hypot(*(c for c, _ in across))
    angle = math.degrees(math.atan2(side, abs(float(v[k]))))
    if angle < LEAN:
        return ""
    turn = math.degrees(math.atan2(across[1][0], across[0][0]))
    way = across[0][1] if turn < LEAN else across[1][1] if turn > 90 - LEAN else \
        f"{round(turn, 2):g}° from {across[0][1]} to {across[1][1]}"
    return f"{round(angle, 2):g}° off square toward {way}"


def _setups(node, frame, profile) -> tuple:
    """`(body, cover)`: the part's `cnc_brep` body and its setup cover (indices into `cnc_brep.AXES`), the shop
    frame's up axis first (`shop_frame.setup_cover_of` makes both once per node)."""
    from aicad.kernel import cnc_brep as brep
    from aicad.kernel.shop_frame import setup_cover_of

    body, cover = setup_cover_of(node, profile)
    return body, tuple(sorted(cover, key=lambda k: (brep.AXIS_NAMES[k] != frame.up, k)))


def _setup_of(node, frame, profile, n, point) -> str:
    """The setup that cuts a hole drilled from `n` at `point` (part axes): the cover's axis along `n`, else the first
    cover axis reaching the hole's wall (a bore from the other side of a through hole)."""
    from aicad.kernel import cnc_brep as brep

    body, cover = _setups(node, frame, profile)
    n = np.asarray(n, float)
    for i, k in enumerate(cover):
        if float(np.array(brep.AXES[k]) @ n) > 0.999:
            return f"setup {i + 1}"
    walls = [f for f in body.faces if f.kind == "cyl" and f.concave and f.axis is not None
             and abs(abs(float(f.axis @ n)) - 1) < 1e-6
             and _off_axis(tuple(point), tuple(f.centre), tuple(f.axis))[0] < TOL]
    for i, k in enumerate(cover):
        if any(k in brep.reached(body, f) for f in walls):
            return f"setup {i + 1}"
    return ""


def _call_of(holes, resolved, spec) -> HoleCall:
    """The `HoleCall` of a `Holes` feature's hole as the part's process builds it (`resolved`; `spec` None: a plain
    `Holes(d)`): the one source of its table cells (`_cells_of`) and of its drawing callout (M9b)."""
    from aicad.hole.checks import size_name

    drill = holes.depth
    if spec is None:
        return HoleCall("plain", "plain", 2 * holes.r, drill, feature=holes.path)
    wall = resolved.segments[-1]
    kind = spec.seat if spec.purpose == "clearance" and spec.seat in ("counterbore", "countersink") else \
        KINDS.get(spec.purpose, spec.purpose)
    thread = thread_depth = None
    if spec.purpose == "tapped":
        tl = getattr(spec, "thread_length", None)
        thread, thread_depth = spec.thread, (tl.value if tl is not None else drill)
    item = ""
    if spec.purpose == "clearance":
        item = size_name(spec.item)
    elif spec.purpose == "insert":
        item = spec.item.name
    elif spec.purpose == "pilot":
        item = size_name(spec.item) if hasattr(spec.item, "d") else str(spec.item)
    seats = tuple((s.shape, s.d, s.length, s.angle) for s in resolved.segments[:-1])
    fit = resolved.fit_class or (spec.fit if spec.purpose == "bore" else None)
    return HoleCall(spec.purpose, kind, wall.d, drill, thread, thread_depth, seats, fit,
                    str(spec.fit) if spec.purpose == "clearance" else None, item, feature=holes.path,
                    nominal=float(spec.segments[0].d.value) if spec.purpose == "bore" else None)  # a shouldered
    # bore's fit is its bearing seat's (the first segment), never the lip's under it


def _slot_call(call: HoleCall, resolved, spec, axis: str) -> HoleCall:
    """`call` as a slotted clearance hole: its slot's `(width, free length, axis)` along the shop
    frame's `axis`, its kind `slot` (and its seat's)."""
    kind = f"slot, {spec.seat}" if spec.seat else "slot"
    return replace(call, kind=kind, fit=None, slot=(resolved.segments[-1].d, resolved.slot[0], axis))


def _cells_of(call: HoleCall) -> tuple:
    """`(kind, size, depth, seat, fit)`: the hole table's cells of `call`."""
    d = _g(call.d)
    if call.thread_depth is not None:  # a tap's thread and drill depths apart
        depth = f"thread {_g(call.thread_depth)}, drill {'thru' if call.depth is None else _g(call.depth)}"
    else:
        depth = "thru" if call.depth is None else _g(call.depth)
    if call.lean:
        depth += f", drilled {call.lean}"
    if call.slot is not None:
        w, free, axis = call.slot
        size = (f"slot {_g(w)} wide x {_g(w + free)} long along {axis} ({_g(free)} free), {call.clear_fit} fit for "
                f"{call.item}")
        seat = "; ".join(f"slot {_g(sd)} wide x {_g(sd + free)} long x {_g(length)} deep"
                         for _, sd, length, _ in call.seats)
        return call.kind, size, depth, seat, ""
    if call.purpose == "tapped":
        size = f"{call.thread}, tap drill Ø{d}"
    elif call.purpose == "clearance":
        size = f"Ø{d}, {call.clear_fit} fit for {call.item}" if call.clear_fit is not None else f"Ø{d} for {call.item}"
    elif call.purpose == "insert":
        size = f"Ø{d} for {call.item}"
    elif call.purpose == "pilot":
        size = f"Ø{d} pilot for {call.item}"
    else:
        size = f"Ø{d}" if call.cast is None else f"Ø{d}, cast Ø{_g(call.cast)}"
    seat = []
    for shape, sd, length, angle in call.seats:
        if shape == "cone":
            seat.append(f"Ø{_g(sd)} x {_g(angle)}°")
        elif shape == "hex":
            seat.append(f"hex {_g(sd)} across flats x {_g(length)} deep")
        else:
            seat.append(f"Ø{_g(sd)} x {_g(length)} deep")
    fit = str(call.fit).partition(":")[0].strip() if call.fit else ""  # `press: give ...`: its name alone
    on = " on the seat" if fit and call.purpose == "bore" and call.seats else ""  # a shouldered bearing bore's
    return call.kind, size, depth, "; ".join(seat), (f"{fit} fit{on}" if fit else "")


def _measure_path(holes, a) -> str:
    """The `measure` path of hole `a` of `holes` alone, "" where none names it (one of several offsets of a pattern
    instance)."""
    if a.index is None:
        return holes.path if len(holes.at) == 1 else f"{holes.path}[{a.number}]"
    return f"{holes.path}[{a.index}]" if len(holes.at) == 1 else ""


def _rows_of(node, frame, profile, screw_ids, holes) -> list:
    """The rows of one `Holes` feature (no letters yet), sorted by face, x, y."""
    from aicad.hole.kernel.drill_entry import entries
    from aicad.hole.kernel.hole_checks import Rays, hole_axes
    from aicad.hole.kernel.holes import slot_vector
    from aicad.process import process_of

    spec = holes.spec
    resolved = spec.resolve(process_of(node.part, profile).value, profile) if spec is not None else None
    base = _call_of(holes, resolved, spec)
    if base.purpose in ("bore", "plain"):  # hardware-fits §1: a bore's class declared on it (`Part.fit`) is drawn
        made = node.part.declared_fit(holes, shaft=False)  # its class or Tolerance, and its grades
        if made is not None:
            base = replace(base, purpose="bore", fit=made.cls, grades=made.grades,
                           nominal=base.nominal if base.nominal is not None else base.d)
    if base.purpose in ("bore", "plain") and any(t is holes for t, _, _ in node.part.cored_faces):
        base = replace(base, kind="cored", cast=_cast_size(Made(node, profile), feature_faces(node.local_body.table.faces, holes)))
    out, rays = [], None
    for a in hole_axes(node, holes):
        n = tuple(-c + 0.0 for c in a.direction)
        slot = slot_vector(a, spec) if spec is not None else None
        call = base if slot is None else _slot_call(base, resolved, spec, _face_name(frame, slot[0])[1])
        point, lean = a.point, _lean(frame, a.direction)
        if lean:  # where its axis meets the face: a datum it is drilled from may stand clear of it
            rays = rays or Rays(node.local_body.shape)
            call = replace(call, lean=lean)
            point = next((e.point for e in entries(rays, a, call.d / 2, holes.depth)), point)
        kind, size, depth, seat, fit = _cells_of(call)
        x, y, z = frame.apply(point)
        name = holes.name if a.index is None else f"{holes.name}[{a.index}]"
        feature = f"{name}[{a.number}]" if a.index is None else (
            name if len(holes.at) == 1 else f"{name} #{a.number}")
        screw = screw_ids.get((node.part.path, holes.path, a.index, a.number), "")
        out.append(HoleRow("", feature, _face_name(frame, n), _setup_of(node, frame, profile, n, a.point), x, y, z, kind, size,
                           depth, seat, screw or fit, _measure_path(holes, a), call))
    return out


def _mount_row(node, frame, profile, assembly, clip, screw_ids):
    """The row of `clip`'s mount hole in `node`'s part, or None where its mount cuts none."""
    from aicad.hole.checks import size_name
    from aicad.cables.kernel.clip_bodies import mount_hole, plan_of_mount, seat_of

    mount = mount_hole(assembly, clip)
    if mount is None:
        return None
    plan = plan_of_mount(assembly, clip)
    # a hole whose cylinder reaches the wall's back runs through it: THRU, by the test
    # `mount_solid` cuts it by (the plan's cylinder's bottom at or past -wall)
    cyl = next((s for s in plan.shapes if hasattr(s, "d")), None)
    through = cyl is not None and cyl.bottom <= -seat_of(assembly, clip).wall + 1e-9
    depth = None if through else mount.depth
    n = tuple(-c + 0.0 for c in mount.axis)
    x, y, z = frame.apply(mount.point)
    name, feature = size_name(mount.screw), f"{clip.path} mount"
    insert = plan.extra.get("insert")
    if insert is not None:
        call = HoleCall("insert", "insert", mount.drill, depth, item=insert.name, feature=feature)
    elif plan.engagement is not None:
        pitch = mount.screw.pitch.value if getattr(mount.screw, "pitch", None) is not None else None
        thread = f"{name}x{_g(pitch)}" if pitch is not None else name
        # its thread (the plan's engagement) apart from its drill, which runs 0.5·D past it (`clip_rules`); a tap
        # through all of the wall is threaded through
        tapped = None if through and plan.engagement >= seat_of(assembly, clip).wall - 1e-9 else plan.engagement
        call = HoleCall("tapped", "tapped", mount.drill, depth, thread, tapped, feature=feature)
    else:
        call = HoleCall("clearance", "clearance", mount.drill, depth, item=name, feature=feature)
    kind, size, deep, seat, _ = _cells_of(call)
    return HoleRow("", f"{clip.name} mount", _face_name(frame, n), _setup_of(node, frame, profile, n, mount.point), x, y, z,
                   kind, size, deep, seat, screw_ids.get((node.part.path, clip.path), ""), "", call), mount


def _numbered(rows_by_feature) -> list:
    """Letters per feature in order, numbers by (face, x, y) within it."""
    out = []
    for i, rows in enumerate(rows_by_feature):
        letter = letters(i)
        ordered = sorted(rows, key=lambda r: (FACE_ORDER.index(r.face), round(r.x, 3), round(r.y, 3), round(r.z, 3)))
        out += [HoleRow(f"{letter}{k + 1}", *_rest(r)) for k, r in enumerate(ordered)]
    return out


def _rest(r) -> tuple:
    return (r.feature, r.face, r.setup, r.x, r.y, r.z, r.kind, r.size, r.depth, r.seat, r.for_, r.path, r.call)


def hole_rows(node, frame, profile, screw_ids, assembly=None) -> tuple[list[HoleRow], list[Diagnostic]]:
    """`(rows, findings)` for one machined part `node` (a `Built`) in its shop `frame`: a row for each hole of each of
    its `Holes` features in declaration order, then of the mounts of the clips screwed to it (`assembly`, the
    `Built` that holds the part and its clips; `kernel.clips.mount_hole`), then what each kit says the
    assembly bored in it (`Kit(bored_holes=...)`: a split bore's half, "bored with <other> bolted on"); the
    positions are the mouths in the shop frame. `screw_ids` maps a hole instance to its screw's BOM id (`screw_hole_ids`). A hole in the B-rep that no
    feature or mount lists is a row where a core forms it (`_found`), else an `unlisted-hole` warning."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import hole_axes
    from aicad.hole.kernel.holes import slot_vector

    groups, axes = [], []
    for holes in node.part.features:
        if isinstance(holes, Holes):
            groups.append(_rows_of(node, frame, profile, screw_ids, holes))
            for a in hole_axes(node, holes):
                axes.append((a.point, a.direction))
                slot = slot_vector(a, holes.spec) if holes.spec is not None else None
                if slot is not None:  # a slot's round ends are its own
                    axes += [(tuple(p + k * slot[1] * v for p, v in zip(a.point, slot[0])), a.direction)
                             for k in (-1.0, 1.0)]
    if assembly is not None:
        for child in assembly.children.values():
            clip = child.part
            if has(clip, "clip") and clip.host.path == node.part.path:
                got = _mount_row(node, frame, profile, assembly, clip, screw_ids)
                if got is not None:
                    groups.append([got[0]])
                    axes.append((got[1].point, got[1].axis))
        for bored in each("bored_holes"):  # what a kit's call in the assembly bored in it
            for name, call, mouth, n in bored(node, assembly):
                x, y, z = frame.apply(mouth)
                kind, size, depth, seat, fit = _cells_of(call)
                groups.append([HoleRow("", name, _face_name(frame, n), _setup_of(node, frame, profile, n, mouth), x, y, z,
                                       kind, size, depth, seat, ", ".join(t for t in (fit, call.shared) if t), "", call)])
                axes.append((mouth, tuple(-c for c in n)))
    axes += _turned_axes(node)  # a bore a cutting Revolve turned on its axis: its drawing dimensions it (round two)
    from aicad.process import process_of, processes

    if not processes()[process_of(node.part, profile).value].unlisted_holes:  # its pack lists them (a tube's welds.md)
        return _numbered(groups), []
    rows, found = _found(node, frame, profile, axes)
    return _numbered([*groups, *rows]), found


def _turned_axes(node) -> list:
    """`[(point, direction)]` in the part's own axes: each cylinder a cutting `Revolve` of `node`'s part made, on its
    axis at the middle of its extent (a turned bore, which a lathe bores and the drawing dimensions as the turned
    profile's: `kernel.drawing_auto._turned`, never a `Holes` feature)."""
    from aicad.core.features import Revolve
    from aicad.kernel.lint_common import tight_bounds

    body = node.local_body
    cuts = [f for f in node.part.features if isinstance(f, Revolve) and getattr(f, "cut", False)]
    if body is None or not cuts:
        return []
    out = []
    for key, tags in body.table.faces.items():
        if not any(t.feature in cuts for t in tags):
            continue
        face = key.face
        srf = BRepAdaptor_Surface(face)
        if srf.GetType() != GeomAbs_Cylinder:
            continue
        ax = srf.Cylinder().Axis()
        o, d = ax.Location(), ax.Direction()
        o, d = (o.X(), o.Y(), o.Z()), (d.X(), d.Y(), d.Z())
        b = tight_bounds(face)
        mid = tuple((b[i] + b[i + 3]) / 2 for i in range(3))
        t = _dot(tuple(m - c for m, c in zip(mid, o)), d)
        out.append((tuple(c + t * e for c, e in zip(o, d)), d))
    return out


def _unlisted(node, axes) -> list:
    """`[(hole, mouth, way, through)]`: each hole of `node`'s body (`BrepHole`) on none of `axes`, the listed ones', its
    open end where it has one, the way out of it there, and whether both ends are open."""
    shape = node.local_body.shape
    classifier = BRepClass3d_SolidClassifier(shape)
    out = []

    def air(p) -> bool:
        classifier.Perform(gp_Pnt(*p), 1e-7)
        return classifier.State() != TopAbs_IN

    def crossed(p, d, gap) -> bool:  # from the mouth `p` along `d` to `gap` mm, air all along (a bore between)
        n = max(2, int(gap / 0.5))
        return all(air(tuple(c + gap * k / n * e for c, e in zip(p, d))) for k in range(1, n))

    for g in brep_holes(shape):
        def listed(p, d):
            off, t = _off_axis(p, g.origin, g.dir)
            if abs(abs(_dot(d, g.dir)) - 1) >= 1e-6 or off >= TOL:
                return False
            if g.lo - TOL <= t <= g.hi + TOL:
                return True
            # the far side of a hole drilled across a bore (the vise collar's pin hole): ahead of the mouth, on its line
            ahead = [(e - t) * _dot(d, g.dir) for e in (g.lo, g.hi)]
            return min(ahead) > -TOL and crossed(p, d, min(ahead))

        if any(listed(p, d) for p, d in axes):
            continue
        ends = [(g.at(g.hi), g.dir), (g.at(g.lo), tuple(-c for c in g.dir))]  # an end and its way out of the hole
        open_ = [(p, way) for p, way in ends if air(tuple(c + 0.05 * o for c, o in zip(p, way)))]
        out.append((g, open_ or ends[:1], len(open_) == 2))
    return out


def _found(node, frame, profile, axes) -> tuple[list, list[Diagnostic]]:
    """`(rows, findings)` of the holes of `node`'s body no feature lists: a row for each one a core forms
    (`Part.cored()`), its size as cast, for the pattern maker; an `unlisted-hole` for any other."""
    made, rows, out = Made(node, profile), [], []
    cored = cored_test(node)
    for g, ends, through in _unlisted(node, axes):
        p, way = min(ends, key=lambda e: FACE_ORDER.index(_face_name(frame, e[1])))
        x, y, z = frame.apply(p)
        face = _face_name(frame, way)
        if all(cored(f) for f in g.walls):
            path = next(iter(node.local_body.table.faces[FaceKey(g.walls[0])])).feature.path
            call = HoleCall("cored", "cored", 2 * min(g.radii), None if through else g.length, feature=path,
                            cast=_cast_size(made, g.walls))
            rows.append([HoleRow("", path.removeprefix(node.part.path + "."), face,
                                 _setup_of(node, frame, profile, way, p), x, y, z, *_cells_of(call)[:4], "", "", call)])
            continue
        d = _g(2 * min(g.radii))
        message = (f"{node.part.path}: a Ø{d} x {_g(g.length)} hole at ({_g(x)}, {_g(y)}, {_g(z)}) in the shop frame, "
                   f"from {face}, is in no Holes feature: make it one (Holes({d}*mm).through(...)) so the shop's "
                   f"table lists it, or allow('unlisted-hole', reason=...) to leave it out")
        out.append(Diagnostic(WARNING, "unlisted-hole", node.part.path, message, source=node.part._source,
                              location=tuple(node.to_world(p))))
    return rows, out


def _cast_size(made, walls) -> float | None:
    """The diameter a core leaves a hole of `walls` at, for a later step to bore: None where none does."""
    sizes = [(BRepAdaptor_Surface(f).Cylinder().Radius(), made.stock(f)) for f in walls
             if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
    r, stock = min(sizes, default=(0.0, None))
    return max(0.0, 2 * (r - stock)) if stock else None


# --- the whole pack ---------------------------------------------------------------------------------------------


def pack_hole_rows(root, profile, screw_ids, frames=None, only=None) -> tuple[dict, list[Diagnostic]]:
    """`({part path: rows}, findings)` for every machined part below `root` (`process.machined`, as
    `shop_frame.write_parts` picks them), in tree order. `frames` maps a part path to its `ShopFrame`
    (`shop_frame.shop_frame`; made here where absent). `only` (a set of part paths) leaves out the rest: the pack
    reads one table per BOM row, from its first instance."""
    from aicad.kernel.export import _with_bodies
    from aicad.kernel.shop_frame import shop_frame
    from aicad.process import machined

    parents = {}

    def walk(node):
        for child in node.children.values():
            parents[child.part.path] = node
            walk(child)

    walk(root)
    tables, found = {}, []
    for node in _with_bodies(root):
        path = node.part.path
        if path in tables or (only is not None and path not in only) or not machined(node.part, profile):
            continue
        frame = (frames or {}).get(path) or shop_frame(node, profile)
        tables[path], diags = hole_rows(node, frame, profile, screw_ids, assembly=parents.get(path))
        found += diags
    return tables, found


def screw_hole_ids(rows, clips, ids, members=()) -> dict:
    """Each hole instance a screw uses, mapped to that screw's BOM id: `rows` (`fab_screws.screw_rows`) and `clips`
    (`clip_screws`), `ids` a fastener designation's id ("ISO 4762 M5x16" to "F3"). The key is `(part path, Holes
    path, pattern index, number)` for a graph screw's holes, `(host path, clip path)` for a clip's mount. `members`:
    the paths of the parts each made BOM row covers, whose one hole table is the first's, so each of its holes gets
    the ids of every alike part's hole in the same place, joined ("F1, F2")."""
    from aicad.kernel.fab_screws import designation_of

    out: dict = {}
    at: dict = {}  # part path -> {a hole's place in it: its key}; the place is the same in every alike part
    for r in rows:
        ident = ids.get(designation_of(r))
        for key in r.holes if ident is not None else ():
            path, holes, *which = key
            out[key] = ident
            at.setdefault(path, {})[(holes.removeprefix(path), *which)] = key
    for c in clips:
        ident = ids.get(designation_of(c))
        if ident is not None and c.hole is not None:
            key = (c.hole.host, c.path_a)
            out[key] = ident
            at.setdefault(c.hole.host, {})[tuple(round(x, 3) + 0.0 for x in c.hole.point)] = key
    each = dict(out)
    for first, *others in members:
        places = dict(at.get(first, {}))
        for m in others:
            for place, (path, *key) in at.get(m, {}).items():
                if isinstance(place[0], str):  # a Holes of its own: the first part has the same one, its screw or not
                    places.setdefault(place, (first, first + place[0], *key[1:]))
        for place, key in places.items():
            found = dict.fromkeys(each[at[m][place]] for m in (first, *others) if place in at.get(m, {}))
            out[key] = ", ".join(found)
    return out

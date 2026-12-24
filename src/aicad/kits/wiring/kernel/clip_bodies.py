"""Clips in the kernel (W2 spec §2, §3): where a `Clip` sits (`ClipMount.frame`: its host's planar face whose outward normal
is the clip's `face`, under its `at`, read from the host's own body once the host is placed) and the solid of its
mount (`ClipMount.solid`: `parts.clip_rules.mount_plan`'s holes, pockets and slots, for the host's process and its wall
at the clip), which `kernel.boolean.apply_cut` cuts from the host in place of the clip's body.

All lengths mm. A frame is in the clip's assembly's frame; a host's local geometry in its own."""
import math
from dataclasses import dataclass

from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_OUT
from OCP.gp import gp_Ax2, gp_Dir, gp_Lin, gp_Pnt

from aicad.kernel.nondestructive import nd_fuse
from aicad.core.part import Port
from aicad.core.xyz import PartPoint
from aicad.kernel.faces import faces_of, is_planar, plane_normal
from aicad.kernel.evaluate import Frame
from aicad.kernel.lint_common import _to_local, tight_bounds
from aicad.fab.tables import HoleCall
from aicad.kernel.mounted_body import MountedBody, MountHole
from aicad.errors import AicadError
from aicad.kits.wiring.clips import ClipError
from aicad.traits import capable
from aicad.core.vec import cross as _cross
from aicad.core.vec import dot as _dot

FAR = 1e5  # mm: a projection starts this far out along the face's normal when `at` leaves that coordinate out
SKIN = 1e-4  # mm: the wall is read from this far inside the face
FACE_TOL = 1e-6  # a planar face's normal this close to the clip's face direction is that face
OVERSHOOT = 0.5  # mm: a through feature runs this far past both faces (no coincident faces in the cut)


@dataclass(frozen=True)
class Seat:
    """A clip as placed on its host (`ClipMount.frame`), in the host's own frame: `origin`, `u` (along the run), `v`, `n`
    (out of the face); `face` the planar face it sits on, `wall` the host's thickness under it along −n (inf: none
    behind)."""

    origin: tuple
    u: tuple
    v: tuple
    n: tuple
    face: object
    wall: float


def _local(host_built, point) -> tuple:
    return host_built.to_local(point)


def _start(clip, built, host_built) -> tuple:
    """`(point, given)`: where the projection starts, in the host's own frame, and the coordinate along the face's
    normal `at` gives (None: left out, the outermost face is taken)."""
    n, at = clip.face, clip.at
    if isinstance(at, PartPoint):
        coords = [at.x, at.y, at.z]
        given = None
        axis = next((i for i in range(3) if abs(abs(n[i]) - 1) < 1e-12), None)
        if axis is not None and coords[axis] is not None:
            given = coords[axis] * n[axis]
        p = tuple(0.0 if c is None else c for c in coords)
        return p, given
    if isinstance(at, Port):
        from aicad.kernel.evaluate import port_frame

        p = _local(host_built, port_frame(built, at).origin)
        return p, _dot(p, n)
    try:
        point = slot_way(built, at).point  # a chain's slot (`DragChain.slot`): its point in the assembly's frame
    except AicadError as err:
        raise ClipError(f"{clip.path}'s at, {at}: {err}", source=clip.source) from None
    p = _local(host_built, point)
    return p, _dot(p, n)


def seat_of(built, clip) -> Seat:
    """Where `clip` sits on its host, read from the host's own body (before any cut) as placed in `built` (the clip's
    assembly, evaluated so far): its planar face whose outward normal is the clip's `face`, crossed by the line through
    `at` along that normal (the one `at` names along it, else the outermost), and the host's wall under it.
    `bad-clip` at the clip's line when no such face is there, naming the faces that face that way."""
    store = built.__dict__.setdefault("_seats", {})
    if id(clip) in store:
        return store[id(clip)]
    host_built = built.children[clip.host.name]
    shape = host_built.own.shape if host_built.own is not None else None
    if shape is None:
        raise ClipError(f"{clip.host.path} has no body for {clip.path} to sit on: put the clip on a part with one",
                        source=clip.source)
    n = clip.face
    p, given = _start(clip, built, host_built)
    seat, facing = _seat_on(shape, n, p, given, clip.along)
    if seat is None:
        raise ClipError(_no_face(clip, facing, p, given), source=clip.source)
    store[id(clip)] = seat
    return seat


def _seat_on(shape, n, p, given, u) -> tuple:
    """`(seat or None, the planar faces facing n)`: a clip at `p` on `shape` (in its own axes), on its planar face whose
    outward normal is `n`, crossed by the line through `p` along `n` (the one at `given` along it, else the outermost),
    running along `u`; None when no such face is there. `seat_of`'s reading, and a proposal's (`seat_at`)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    base = tuple(c - _dot(p, n) * k for c, k in zip(p, n))  # the line's point on the plane through the origin
    hits, facing = [], []
    for face in faces_of(shape):
        if not is_planar(face):
            continue
        normal = plane_normal(face)
        if _dot(normal, n) < 1 - FACE_TOL:
            continue
        facing.append(face)
        location = BRepAdaptor_Surface(face).Plane().Location()
        height = _dot((location.X(), location.Y(), location.Z()), n)
        q = tuple(b + height * k for b, k in zip(base, n))
        if BRepClass_FaceClassifier(face, gp_Pnt(*q), 1e-6).State() != TopAbs_OUT:
            hits.append((height, q, face))
    if not hits:
        return None, facing
    height, q, face = (min(hits, key=lambda h: abs(h[0] - given)) if given is not None else max(hits,
                                                                                               key=lambda h: h[0]))
    return Seat(q, tuple(u), _cross(n, u), tuple(n), face, _wall(shape, q, n)), facing


def seat_at(shape, n, p, u, given=None):
    """Where a clip declared at `p` (the host's own axes; `given` its coordinate along `n`, None: left out, the
    outermost face) on the face of `shape` (the host's own body, before any cut) facing `n`, running along `u`, would
    sit (`Seat`), as `seat_of` reads it once declared; None when no such face lies under it (W2 spec §8: a span's
    proposal is read where its pasted line puts it)."""
    return _seat_on(shape, n, p, given, u)[0]


def _wall(shape, q, n) -> float:
    """The host's thickness from `q` (on its face) along −n: the nearest face the line meets inside it."""
    start = gp_Pnt(*(c - SKIN * k for c, k in zip(q, n)))
    found = IntCurvesFace_ShapeIntersector()
    found.Load(shape, 1e-7)
    found.Perform(gp_Lin(start, gp_Dir(*(-k for k in n))), 0.0, FAR)
    if not found.IsDone() or found.NbPnt() == 0:
        return math.inf
    return min(found.WParameter(i) for i in range(1, found.NbPnt() + 1)) + SKIN


def _no_face(clip, facing, p, given) -> str:
    from aicad.core.directions import direction_name

    name = direction_name(clip.face)
    where = ", ".join(f"{c:g}" for c in p)
    if not facing:
        return (f"{clip.host.path} has no planar face facing {name}: name one of its faces by its outward normal "
                f"(face=\"+z\"), in its own axes")
    return (f"no planar face of {clip.host.path} facing {name} lies under at ({where} in its axes): move at onto one "
            f"of its {len(facing)} faces facing {name}, or name another face")


def face_extent(seat) -> tuple:
    """`(across, along)`: the seat's face's extent along v and u (an edge's thickness and its straight length), bounded
    in the seat's own axes: a box in the host's is wider than a face that lies askew in them."""
    x0, y0, _, x1, y1, _ = tight_bounds(seat.face, _to_local(seat.n, seat.u))
    return y1 - y0, x1 - x0


def footprint_off(seat, along: float, across: float) -> str | None:
    """Where a footprint `along` x `across` mm centred on the seat leaves its planar face (a corner, in the host's own
    axes), or None: inside."""
    a, b = along / 2, across / 2
    for su, sv in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        p = tuple(o + su * a * u + sv * b * v for o, u, v in zip(seat.origin, seat.u, seat.v))
        if BRepClass_FaceClassifier(seat.face, gp_Pnt(*p), 1e-6).State() == TopAbs_OUT:
            return "a corner at (" + ", ".join(f"{round(c, 1) + 0.0:g}" for c in p) + ")"
    return None


def case_of(built, clip, **more):
    """What `clip` meets where it sits in `built` (`parts.clip_rules.ClipCase`): its host's process, its wall under the
    clip, a T-slot extrusion's slot, the printed-hole allowance, whether the face prints up, the bundle's D, the face's
    extent across and along the run (an edge's thickness and straight length) and where a footprint at the seat leaves
    the face (`footprint_off`); `more` replaces or adds a field (a temperature, a load, another bundle)."""
    from dataclasses import replace

    from aicad.kits.wiring.clip_rules import UPRIGHT, ClipCase
    from aicad.kits.wiring.clips import clip_bundle
    from aicad.process import print_direction_of, process_of
    from aicad.profile import active_profile

    profile = active_profile()
    host = clip.host
    seat = seat_of(built, clip)
    up = print_direction_of(host, profile).value
    norm = math.sqrt(sum(c * c for c in up)) or 1.0
    across, along = face_extent(seat)
    case = ClipCase(process_of(host, profile).value, seat.wall,
                host.spec.slot.value if capable(host, "t-slot") else None, profile.hole_allowance.value,
                abs(_dot(seat.n, up)) / norm > UPRIGHT.value, clip_bundle(clip), edge=across, edge_along=along,
                off_face=lambda along, across: footprint_off(seat, along, across))
    return replace(case, **more) if more else case


def plan_of_mount(built, clip):
    """`clip`'s `Mount` in its host as placed in `built` (`parts.clip_rules.mount_plan`) for what it meets there
    (`case_of`: the host's process, its wall under the clip, a T-slot extrusion's slot, the printed-hole allowance,
    whether the face prints up, and the bundle's D: a tie slot's slots sit that far apart)."""
    from aicad.kits.wiring.clip_rules import mount_plan

    store = built.__dict__.setdefault("_mounts", {})
    if id(clip) in store:
        return store[id(clip)]
    c = case_of(built, clip)
    plan = mount_plan(clip.spec, clip.fix, clip.tie, c.process, c.wall, slot=c.slot, allowance=c.allowance,
                      across_layers=c.across_layers, bundle=c.bundle, case=c)
    store[id(clip)] = plan
    return plan


def _graph_name(kind: str, item: str, plan) -> str:
    """A clip's nut or insert under the name `_derive` gives the same item in the graph, so one item is one BOM row
    (`M3 nut` is `ISO 4032 M3 nut`, `M3_HEATSET` is `M3_HEATSET heat-set insert`); a T-nut keeps its catalogue name."""
    from aicad import catalog
    from aicad.hole.checks import size_name
    from aicad.kernel.fab_screws import NUT

    if kind == "nut":
        return f"{NUT} {size_name(getattr(catalog, plan.screw))} nut"
    if kind == "insert":
        return f"{item} heat-set insert"
    return item


class ClipMount(MountedBody):
    """A clip on its host (`aicad.kernel.mounted_body`): its seat (`seat_of`) and its mount's plan (`plan_of_mount`)."""

    def frame(self):
        """Its seat, its u along the run, its n out of the face, placed by its host's placement."""
        built, clip = self.built, self.part
        seat = seat_of(built, clip)
        host_built = built.children[clip.host.name]
        trsf = host_built.placement
        if trsf is None:
            return Frame(seat.origin, seat.u, seat.v, seat.n)
        o = gp_Pnt(*seat.origin).Transformed(trsf)
        axes = [gp_Dir(*a).Transformed(trsf) for a in (seat.u, seat.v, seat.n)]
        return Frame((o.X(), o.Y(), o.Z()), *((d.X(), d.Y(), d.Z()) for d in axes))

    def solid(self):
        """None: no feature (an adhesive mount, a T-slot clip). `bad-clip` at the clip's line when its host's process
        refuses its family."""
        built, clip = self.built, self.part
        plan = plan_of_mount(built, clip)
        if plan.refused:
            raise ClipError(plan.refused, source=clip.source)
        wall = seat_of(built, clip).wall
        solids = []
        for s in plan.shapes:
            if hasattr(s, "d"):
                top = s.top + (OVERSHOOT if s.top >= -1e-9 else 0.0)  # open at the face: past it
                bottom = s.bottom - (OVERSHOOT if s.bottom <= -wall + 1e-9 else 0.0)  # through the wall: past its back
                solids.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, bottom), gp_Dir(0, 0, 1)), s.d / 2,
                                                       top - bottom).Shape())
            else:
                (cx, cy, cz), (dx, dy, dz) = s.centre, s.size
                if cz + dz / 2 >= -1e-9:  # a slot open at the face: past it
                    dz += OVERSHOOT
                solids.append(BRepPrimAPI_MakeBox(gp_Pnt(cx - s.size[0] / 2, cy - dy / 2, cz - s.size[2] / 2), dx, dy,
                                                  dz).Shape())
        if not solids:
            return None
        shape = solids[0]
        for other in solids[1:]:
            shape = nd_fuse(shape, other).Shape()
        return shape

    def key(self) -> str:
        """Its row, its fixing and tie, and what `mount_plan` made of the host's process, its wall, the printed-hole
        allowance and the bundle (a tie slot): its shapes by value, each float exact (its words print them rounded), and
        the wall the through features overshoot."""
        built, clip = self.built, self.part
        plan = plan_of_mount(built, clip)
        shapes = ";".join(f"cyl({s.d!r},{s.top!r},{s.bottom!r})" if hasattr(s, "d") else f"block({s.centre!r},{s.size!r})"
                          for s in plan.shapes)
        wall = seat_of(built, clip).wall
        return f"{clip.spec.name}:{clip.fix}:{getattr(clip.tie, 'name', None)}:{wall!r}:{shapes}:{plan.words}"

    def hole(self) -> MountHole | None:
        """The mouth at the seat's origin, along −n into the host, both in the host's own frame, the hole the plan's first
        cylinder; None where the plan drives no screw into a hole it cuts (an adhesive or T-slot mount, a T-nut, a push
        mount). It is per build, never written into the recorded `MountCut`."""
        built, clip = self.built, self.part
        from aicad import catalog

        plan = plan_of_mount(built, clip)
        cyl = next((s for s in plan.shapes if hasattr(s, "d")), None)
        if plan.refused or plan.screw is None or cyl is None:
            return None
        seat = seat_of(built, clip)
        return MountHole(tuple(seat.origin), tuple(-c + 0.0 for c in seat.n), getattr(catalog, plan.screw), cyl.d,
                         cyl.top - cyl.bottom, clip.host.path)

    def call(self, hole):
        """A hole whose cylinder reaches the wall's back runs through it: THRU, by the test `solid` cuts it by."""
        from aicad.hole.checks import size_name

        plan, wall = plan_of_mount(self.built, self.part), seat_of(self.built, self.part).wall
        through = next(s for s in plan.shapes if hasattr(s, "d")).bottom <= -wall + 1e-9
        depth = None if through else hole.depth
        name, feature = size_name(hole.screw), f"{self.part.path} mount"
        insert = plan.extra.get("insert")
        if insert is not None:
            return HoleCall("insert", "insert", hole.drill, depth, item=insert.name, feature=feature)
        if plan.engagement is None:
            return HoleCall("clearance", "clearance", hole.drill, depth, item=name, feature=feature)
        pitch = getattr(hole.screw, "pitch", None)
        thread = name if pitch is None else f"{name}x{round(pitch.value, 3) + 0.0:g}"
        # its thread (the plan's engagement) apart from its drill, which runs 0.5·D past it (`clip_rules`); a tap
        # through all of the wall is threaded through
        tapped = None if through and plan.engagement >= wall - 1e-9 else plan.engagement
        return HoleCall("tapped", "tapped", hole.drill, depth, thread, tapped, feature=feature)

    def screws(self) -> list:
        """Its screw (`clip_rules.bought`) with the nut, insert or T-nut it goes into: "length to suit" (length None) where
        the clip's base is unpublished (`ClipSpec(base=)` fills it by rule C)."""
        from aicad import catalog
        from aicad.kits.wiring.clip_rules import bought
        from aicad.kernel.fab_screws import ScrewRow

        built, clip = self.built, self.part
        plan = plan_of_mount(built, clip)
        if plan.refused:
            return []
        items = bought(clip.spec, plan)
        others = tuple((kind, _graph_name(kind, item, plan), n) for kind, item, n, _ in items if kind != "screw")
        base = clip.spec.base.value if clip.spec.base is not None else None
        out = []
        for _, item, n, why in (i for i in items if i[0] == "screw"):
            rest = item.partition("x")[2]
            bolt = getattr(catalog, plan.screw)
            length = float(rest) if rest and rest.replace(".", "", 1).isdigit() else None
            out.append(ScrewRow(bolt, length, bolt.head, clip.path, clip.host.path, n, base,
                                None if length is None or base is None else length - base,
                                "derived" if length is not None and base is not None else "clip", why, others,
                                self.hole()))
        return out

    def roof_fix(self, cut, span: float, most: float) -> str:
        """A push mount's back pocket roofs wide wherever its host is thicker than the mount's panel; the one `allow` that
        silences it is the mount's, not the clip's."""
        from aicad.kits.wiring.clip_catalogue import BEHIND_LENGTH
        from aicad.kits.wiring.clip_rules import blind_walls

        clip = self.part.name
        walls = blind_walls()
        fir = min(walls, key=walls.get)  # the shallowest wall a fir tree takes a blind hole in
        return (f"over {clip}'s mount's roof, {span:.1f}mm across the print, more than the {most:g}mm a printed "
                f"bridge spans (typical: the fdm guide's about 10mm; a push mount's back pocket roofs this wide wherever its "
                f"host is thicker than the mount's panel, up to {walls[fir]:g}mm): use a fir tree in a wall over "
                f"{walls[fir]:g}mm ({fir}: its panel's maximum plus the {BEHIND_LENGTH:g}mm behind it; it takes a blind "
                f"hole, no pocket), a TIE_SLOT, or print the host with this face up; to keep it, "
                f"allow('potential-overhang', on=self.{cut.name}, reason=\"{span:.1f}mm bridge\") (on=self.{clip} does "
                f"not cover it; heuristic: ignores bridges/supports)")


def slot_way(node, slot):
    """A chain's slot (`DragChain.slot`) in `node`'s frame, as built: its bracket's port origin offset across the
    chain's width by the cable's place in the layout (`kernel.cable_checks.chain_layout`), n out of the chain along
    the run (the bracket's n)."""
    from aicad.kits.wiring.kernel.measured import chain_layout
    from aicad.kits.wiring.kernel.solve import clamp_way
    from aicad.kernel.evaluate import port_frame
    from aicad.kits.wiring.path import Way

    chain = slot.chain
    cable = slot.resolved()
    lay = chain_layout(chain)
    offset = lay.offsets[lay.names.index(cable.path)]
    port = chain.ports[slot.end]
    frame = port_frame(node, port)
    way = clamp_way(node, chain, port, offset)
    return Way(way.point, tuple(frame.n))

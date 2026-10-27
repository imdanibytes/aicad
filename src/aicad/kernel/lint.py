"""Geometric lints (spec §4.2): heuristic manufacturability checks over
every body in an evaluated part tree, returned as `Diagnostic`s.

v1 lints: `thin-wall`, `potential-overhang`, `exceeds-build-volume` (all
warnings, FDM only) and `unused-port` (info, every process). M2d adds the
port and assembly lints (`port-obstructed`, `load-on-brace`,
`load-across-layers`, `opening-too-small`); `aicad.lints.LINTS` lists them
all with what each measures and its fix, and `IMPLEMENTED` here is held
equal to it. Each diagnostic carries `flags` (what it flagged, for
`allow(..., on=)`): a body lint's face tags, a port lint's port. Each part's
body gets the body lints of its own effective process
(`aicad.process.process_of`): `PROCESSES[kind].lints` names them and
`BODY_LINTS` runs them, so a part whose process is `"none"`, `"sls"` or
`"cnc"` gets none yet, while an FDM sibling of the same shape gets all
three. A body lint's `path` is the part that
owns the body. Its `source` is the line that created the feature behind the
flagged face(s), e.g. `self.lip = Box(...)`: of every tag on those faces, the
feature latest in the part's timeline (so a shell's thin walls point at the
shell). Without a tagged face (`exceeds-build-volume`) it is the part's
class. An `unused-port` diagnostic points at the port itself (`part.port`
and the line of its `self.port(...)` call).

There is no `fragile-reference` lint yet: it flags query selectors used
where a tagged reference exists, and query selectors don't exist yet.

Printed as modelled: every part is printed in the pose its own `build()`
modelled it in, never in the pose a mate puts it in. So the body lints run
on each part's `local_body`, before any mate moved it: a lid mated upside
down onto its case is checked for overhangs the way it was modelled (and
printed), and `exceeds-build-volume` measures that same body. Only
`location`s are mapped into world coordinates, for highlighting in the
assembly.

All lengths are in mm, all reported points in world coordinates."""
import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from typing import NamedTuple

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
from OCP.BRepClass3d import BRepClass3d, BRepClass3d_SolidClassifier
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepTools import BRepTools
from OCP.ElSLib import ElSLib
from OCP.GeomAbs import (GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_SurfaceOfExtrusion,
                          GeomAbs_Torus)
from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Lin, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.IntTools import IntTools_FClass2d
from OCP.collections import List_TopoDS_Shape
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT, TopAbs_REVERSED, TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from aicad.kernel.nondestructive import nd_common, nd_fuse
from aicad.core.boolean import approach_of, cuts_of
from aicad.core.datums import Datum
from aicad.core.directions import direction_name
from aicad.core.graph import FeatureInstance, Ref
from aicad.core.part import FlagSets, Part, Port, _made_at, kit_class, relative_name
from aicad.core.units import Bound, Quantity, deg, mm
from aicad.diagnostics import INFO, INFO_NOTES, WARNING, Diagnostic
from aicad.errors import AicadError
from aicad.kernel import cast_lints as _cast
from aicad.kernel import turn_lints as _turn
from aicad.kernel import tube_lints as _tube
from aicad.kernel import cnc_lints as _cnc
from aicad.kernel import mould_lints as _mould
from aicad.kernel import sheet_lints as _sheet
from aicad.kernel import hole_edge as _hole_edge
from aicad.kernel import overlaps as _overlaps
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, area, centroid, faces_of, is_planar, plane_normal, solids_of, volume_props
from aicad.kernel.ops import _done, _kernel_errors, _noise
from aicad.process import PROCESSES, print_direction_of, process_of
from aicad.profile import Profile
from aicad.refs.faceset import resolve
from aicad.refs.tags import Tag, face_label
from aicad.timing import span
from aicad.traits import has

Vec = tuple[float, float, float]

_EPS = 1e-6  # mm: float noise; separations, overlaps and length excesses below this are zero
_OPPOSITE_BINS = 1e4  # normals are grouped after rounding to 1e-4


def lint(built: Built, profile: Profile) -> list[Diagnostic]:
    """Run every v1 lint over `built` and its children, in tree order: each
    body gets its own process's body lints (`BODY_LINTS`), and the whole
    tree the process-independent ones (`unused-port`). Each body is linted
    as modelled (`local_body`); locations are world points. A part with an
    unknown process raises `unknown-process`."""
    diags: list[Diagnostic] = []
    for node in _walk(built):
        if node.local_body is None or node.part.kind == "tool":  # a Tool only cuts: no lints (M2d Task 1)
            continue
        codes = PROCESSES[process_of(node.part, profile).value].lints
        if not codes:
            continue
        shape, part = node.local_body.shape, node.part
        names, sources = _face_names(node), _face_sources(node)
        found = []
        for code in codes:
            with span(f"lint.{code}"):
                found += BODY_LINTS[code](shape, part, names, sources, profile)
        diags += [_placed(d, node) for d in found]
    for name, tree_lint, *args in (("port", _port_lints, profile), ("unsupported-loads", _unsupported_loads),
                                   ("unstated-loads", _unstated_loads), ("openings", _openings, profile),
                                   ("internal-voids", _internal_voids), ("unused-ports", _unused_ports),
                                   ("evaluation-notes", _evaluation_notes), ("load-path", _nut_flange_loads),
                                   ("rail-datum", _rail_datums, profile), ("parts-overlap", _overlaps.lint)):
        with span(f"lint.{name}"):
            diags += tree_lint(built, *args)
    return diags


def _rail_datums(built: Built, profile: Profile) -> list[Diagnostic]:
    """R2 `rail-datum` (info): in each assembly, each cnc child's planes an `aicad.parts.Rail` child stands on, flush
    (`kernel.connections.contacts`): skim them flat to Hiwin's 0.05mm per 200mm, halved where two rails stand on one
    plane. At the part's line, its world point the contact's centre."""
    from aicad import cnc_rules as rules
    from aicad.kernel.connections import contacts

    out = []
    for node in _walk(built):
        rails = [(k, c) for k, c in node.children.items() if has(c.part, "rail") and c.solids()]
        if not rails:
            continue
        for kid in node.children.values():
            if kid.local_body is None or has(kid.part, "rail") or kid.part.kind == "tool":
                continue
            if process_of(kid.part, profile).value != "cnc":
                continue
            planes: dict = {}
            for name, rail in rails:
                for c in contacts(rail, kid):
                    key = (tuple(round(x, 6) + 0.0 for x in c.normal), round(_dot(c.normal, c.centre), 4))
                    planes.setdefault(key, []).append((name, c))
            for found in planes.values():
                names = sorted({name for name, _ in found})
                two = len(names) > 1
                flat = rules.RAIL_FLAT.value / (2 if two else 1)
                why = "two rails on one plane: halved" if two else "Z0/ZF preload; halve it for Z1"
                out.append(Diagnostic(
                    INFO, "rail-datum", kid.part.path,
                    f"{kid.part.path}: {' and '.join(names)} stand on one of its planes: skim it flat to {flat:g}mm "
                    f"per {rules.RAIL_SPAN.value:g}mm ({rules.HIWIN_MG.title}: {why}), a datum face on the drawing, "
                    f"skimmed after roughing",
                    source=kid.part._source, measured="rail face", expected=f"flat to {flat:g}mm per 200mm",
                    location=found[0][1].centre))
    return out


def _evaluation_notes(built: Built) -> list[Diagnostic]:
    """The warnings evaluation found (`Built.notes`: a `draft-reduces`, M2b
    Task 6 fix round 1), each at its feature's path and line, in tree order;
    an `INFO_NOTES` code (a spec hole's, M6a) at info level."""
    return [Diagnostic(INFO if code in INFO_NOTES else WARNING, code, str(feature), message,
                       source=getattr(feature, "_source", None))
            for node in _walk(built) for feature, code, message in node.notes]


_HANGS = math.cos(math.radians(45.0))  # a flange face looking within 45deg of down carries its part hanging


def _nut_flange_loads(built: Built) -> list[Diagnostic]:
    """`load-path` (D1 spec §4): each joint, anywhere in the tree, of an `aicad.parts.FlangeNut`'s `flange` port
    whose face, as placed, looks down: the part on the other end hangs from the nut's screws."""
    diags = []
    for node in _walk(built):
        for j in node.part.joints:
            for nut, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if not (isinstance(nut, Port) and nut.name == "flange" and has(nut.owner, "flange-nut")):
                    continue
                n = port_frame(built, nut).n
                if n[2] > -_HANGS:
                    continue
                carried = other.owner.path.removeprefix(f"{node.part.path}.") if isinstance(other, Port) else "it"
                message = (f"{nut} faces down: {carried} hangs from the nut's screws, in tension; put the flange under "
                           f"the carriage so the load bears on it (turn the nut over, its body up through {carried})")
                diags.append(Diagnostic(INFO, "load-path", str(nut), message, source=getattr(j, "_source", None),
                                        flags=frozenset({j.anchor, j.moving})))
    return diags


def _placed(d: Diagnostic, node: Built) -> Diagnostic:
    """`d` with its (local) location mapped into world coordinates."""
    return d if d.location is None else replace(d, location=node.to_world(d.location))


def _walk(built: Built):
    yield built
    for child in built.children.values():
        yield from _walk(child)


def _face_names(built: Built):
    """`face -> display name` from the body's tag table ("deck.bottom")."""
    table = built.local_body.table.faces

    def name(face) -> str:
        return face_label(table.get(FaceKey(face), ())) or "a face"

    return name


def _face_sources(built: Built):
    """`(*faces) -> source`: the `_source` of the feature, among every tag
    on `faces`, that comes latest in the part's timeline, its parent's cuts
    into it last; the part's own source if none of the tags is one of its
    features or cuts."""
    table = built.local_body.table.faces
    # L1: the cuts of the part's parent made faces of this body too, after its own features (`allow(on=<a Cut>)`)
    timeline = [*built.part.features, *cuts_of(built.part)]
    order = {id(f): i for i, f in enumerate(timeline)}

    def source(*faces) -> str | None:
        best: tuple[int, str] | None = None
        for face in faces:
            for tag in table.get(FaceKey(face), ()):
                i, src = order.get(id(tag.feature)), getattr(tag.feature, "_source", None)
                if i is not None and src and (best is None or i > best[0]):
                    best = (i, src)
        return best[1] if best is not None else built.part._source

    owns = len(built.part.features)  # timeline indices below it are the part's own features, the rest its cuts

    def flags(*faces) -> frozenset:
        """What `allow(..., on=)` and `min_wall(on=)` match a body lint by.
        For each face, the tag of the part's own feature latest in its
        timeline among its tags (as before cuts were read), and the tag of
        the latest cut into it among them (L1). When the faces are flagged
        by both kinds, one `FlagSets` (an allow covering either set covers
        it); else the tags of the one kind."""
        own, cut = set(), set()
        for face in faces:
            best: dict[bool, tuple[int, Tag]] = {}  # is a cut -> (timeline index, tag)
            for tag in table.get(FaceKey(face), ()):
                i = order.get(id(tag.feature))
                if i is None:
                    continue
                is_cut = i >= owns
                if is_cut not in best or i > best[is_cut][0]:
                    best[is_cut] = (i, tag)
            for is_cut, (_, tag) in best.items():
                (cut if is_cut else own).add(tag)
        if own and cut:
            return frozenset({FlagSets(frozenset(own), frozenset(cut))})
        return frozenset(own or cut)

    source.flags = flags
    source.table = table  # the local body's face tags (`_is_clip_face`)
    source.node = built  # R2: the placed part, for the CNC lints that read its features (`kernel.cnc_lints`)
    return source


def _is_clip_face(source, face) -> bool:
    """Whether `face` is a teardrop's clip (`kernel.holes.is_clip`), read from the body's face tags."""
    from aicad.kernel.holes import is_clip

    table = getattr(source, "table", None)
    return table is not None and any(is_clip(t) for t in table.get(FaceKey(face), ()))


def _mount_cut_of(source, face):
    """The `parts.clips.MountCut` whose faces include `face` (W2: a clip's mount in its host, read from the body's face
    tags), or None."""
    from aicad.parts.clips import MountCut

    table = getattr(source, "table", None)
    for tag in table.get(FaceKey(face), ()) if table is not None else ():
        if isinstance(getattr(tag, "feature", None), MountCut):
            return tag.feature
    return None


def _wide_roof_text(mount, span: float) -> str:
    """The `potential-overhang` text for a mount's roof wider than a short bridge (fix batch F, fix D re-review m7): the
    span, the clip, the fixes, and the one `allow` that silences it (the mount's, not the clip's)."""
    from aicad.kernel.holes import CLIP_BRIDGE_MAX
    from aicad.parts.clip_data import BEHIND_LENGTH
    from aicad.parts.clip_rules import blind_walls

    clip = mount.tools[0].name
    walls = blind_walls()
    fir = min(walls, key=walls.get)  # the shallowest wall a fir tree takes a blind hole in
    return (f"over {clip}'s mount's roof, {span:.1f}mm across the print, more than the {CLIP_BRIDGE_MAX:g}mm a printed "
            f"bridge spans (typical: the fdm guide's about 10mm; a push mount's back pocket roofs this wide wherever its "
            f"host is thicker than the mount's panel, up to {walls[fir]:g}mm): use a fir tree in a wall over "
            f"{walls[fir]:g}mm ({fir}: its panel's maximum plus the {BEHIND_LENGTH:g}mm behind it; it takes a blind "
            f"hole, no pocket), a TIE_SLOT, or print the host with this face up; to keep it, "
            f"allow('potential-overhang', on=self.{mount.name}, reason=\"{span:.1f}mm bridge\") (on=self.{clip} does "
            f"not cover it; heuristic: ignores bridges/supports)")


def _roof_span(face, d) -> float:
    """mm: a roof's narrowest width across the print plane (normal to `d`), the span a bridge crosses: its extent
    along each direction in that plane, every 5deg, the least (a round pocket's diameter, a slot's width)."""
    u, v = _basis(d)
    best = math.inf
    for k in range(36):
        a = math.radians(5 * k)
        w = tuple(math.cos(a) * x + math.sin(a) * y for x, y in zip(u, v))
        lo, _, _, hi, _, _ = _tight_bounds(face, _to_local(d, w))
        best = min(best, hi - lo)
    return best


def _is_bridge_layer(source, a, b) -> bool:
    """Whether faces `a` and `b` bound a nut trap's sacrificial bridge (`kernel.holes.is_bridge_layer`, D1): one
    layer on purpose, drilled out after printing; read from the body's face tags."""
    from aicad.kernel.holes import is_bridge_layer

    table = getattr(source, "table", None)
    return table is not None and is_bridge_layer(table.get(FaceKey(a), ()), table.get(FaceKey(b), ()))


def _is_clamp_tooth(source, a, b) -> bool:
    """Whether faces `a` and `b` bound a belt clamp's ridge (`kernel.holes.is_clamp_tooth`, G2b)."""
    from aicad.kernel.holes import is_clamp_tooth

    table = getattr(source, "table", None)
    return table is not None and is_clamp_tooth(table.get(FaceKey(a), ()), table.get(FaceKey(b), ()))


def _flags_of(source, *faces) -> frozenset:
    """A body lint's `flags` for `faces` (`_face_sources`' `flags`), or
    none when `source` is not one of its closures."""
    flags = getattr(source, "flags", None)
    return flags(*faces) if flags is not None else frozenset()


def _diag(level: str, code: str, part: Part, message: str, source: str | None = None, **kw) -> Diagnostic:
    return Diagnostic(level, code, part.path, message, source=source or part._source, **kw)


# --- vector helpers ----------------------------------------------------------


def _dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a) -> Vec:
    n = math.sqrt(sum(float(x) * float(x) for x in a))
    if n == 0:
        raise AicadError("print_direction must be a non-zero vector", code="bad-profile")
    return tuple(float(x) / n for x in a)


def _basis(axis: Vec) -> tuple[Vec, Vec]:
    """(u, v) with u, v, axis right-handed and orthonormal."""
    up = (0.0, 1.0, 0.0) if abs(axis[2]) > 0.9 else (0.0, 0.0, 1.0)
    u = _unit(_cross(up, axis))
    return u, _cross(axis, u)


def _to_local(axis: Vec, u: Vec) -> TopLoc_Location:
    """Location that re-expresses world coordinates in the frame (u, axis x u,
    axis) at the world origin: local x = p.u, y = p.v, z = p.axis."""
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*axis), gp_Dir(*u)))
    return TopLoc_Location(trsf)


def _tight_bounds(shape, loc: TopLoc_Location | None = None):
    """Tight bounds (no tolerance gap, no triangulation) of `shape`, optionally
    after moving it by `loc`: (xmin, ymin, zmin, xmax, ymax, zmax)."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.Moved(loc) if loc is not None else shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


# --- thin-wall ------------------------------------------------------------------


def thin_walls(shape, limit: float):
    """Yield `(thickness_mm, face_a, face_b, midpoint)` for every wall of
    `shape` thinner than `limit` mm (`math.inf` finds every wall).

    Heuristic: two planar faces with opposite outward normals that face
    *away* from each other (so the material lies between them), closer than
    `limit` along the normal, whose projections onto the shared plane
    overlap. Faces facing each other across a gap are a slot, not a wall.

    Limits (v1): the overlap test uses each face's axis-aligned 2D bounding
    box in the plane's (u, v) frame, not the true face outlines, so an
    L-shaped or holed face can overlap on paper only; a point halfway between
    the planes at the centre of the overlap must lie inside the solid, which
    filters most of those. Curved walls (tubes, fillets) are not checked.

    Cost: faces are grouped by normal and, within an opposite pair of
    groups, matched through a sorted plane offset, so only faces already
    within `limit` of each other are compared: O(n log n + k). One solid
    classifier is loaded for every midpoint (loading one per wall cost 12s
    over a 12 x 12 grid of pockets measured with `math.inf`)."""
    classifier = None
    groups: dict[tuple, list] = {}
    for face in faces_of(shape):
        if not is_planar(face) or area(face) <= _EPS:
            continue
        n = plane_normal(face)
        key = tuple(round(c * _OPPOSITE_BINS) for c in n)
        groups.setdefault(key, []).append((face, n))

    for key in sorted(groups):
        opposite = tuple(-k for k in key)
        if key <= opposite or opposite not in groups:
            continue  # handle each opposite pair once, from its "larger" side
        axis = _unit(groups[key][0][1])
        u, v = _basis(axis)
        loc = _to_local(axis, u)

        def local(entries):
            out = []
            for face, _ in entries:
                x0, y0, _z0, x1, y1, _z1 = _tight_bounds(face, loc)
                out.append((_dot(centroid(face), axis), (x0, y0, x1, y1), face))
            return sorted(out, key=lambda e: e[0])

        outward, inward = local(groups[key]), local(groups[opposite])
        offsets = [w for w, _, _ in inward]
        for w_a, (ax0, ay0, ax1, ay1), face_a in outward:
            # an inward face below face_a by (0, limit): material in between
            lo, hi = bisect_left(offsets, w_a - limit + _EPS), bisect_right(offsets, w_a - _EPS)
            for w_b, (bx0, by0, bx1, by1), face_b in inward[lo:hi]:
                ox0, ox1, oy0, oy1 = max(ax0, bx0), min(ax1, bx1), max(ay0, by0), min(ay1, by1)
                if ox1 - ox0 <= _EPS or oy1 - oy0 <= _EPS:
                    continue
                mu, mv, mw = (ox0 + ox1) / 2, (oy0 + oy1) / 2, (w_a + w_b) / 2
                mid = tuple(mu * a + mv * b + mw * c for a, b, c in zip(u, v, axis))
                if classifier is None:
                    classifier = _Classifier(shape)
                if not classifier.inside(mid):
                    continue
                yield w_a - w_b, face_a, face_b, mid


def _thin_wall(shape, part: Part, name, source, profile: Profile) -> list[Diagnostic]:
    """`thin-wall` warnings: every wall `thin_walls` finds under `min_wall`, but a nut trap's sacrificial bridge
    (D1) and a belt clamp's ridge (G2b)."""
    diags = []
    for thickness, face_a, face_b, mid in thin_walls(shape, profile.min_wall.value):
        if _is_bridge_layer(source, face_a, face_b) or _is_clamp_tooth(source, face_a, face_b):
            continue  # D1: a nut trap's sacrificial bridge is one layer on purpose; G2b: a clamp's ridge a tooth's size
        sep = thickness * mm
        diags.append(_diag(
            WARNING, "thin-wall", part,
            f"wall between {name(face_a)} and {name(face_b)} is {sep} thick "
            f"(min {profile.min_wall}; heuristic: opposite flat faces)",
            source(face_a, face_b), measured=sep, expected=Bound(">=", profile.min_wall), location=mid,
            flags=_flags_of(source, face_a, face_b),
        ))
    return diags


# --- potential-overhang ------------------------------------------------------------

# deg: a face overhangs only where it is steeper than max_overhang by more than this. The lint and the
# max_overhang() check share it, so they cannot disagree at the limit; a teardrop's arc, which ends
# exactly at 45deg, is not flagged on sampling noise.
OVERHANG_MARGIN = 1e-3
_GRID = 17  # samples along each of a sampled face's u and v
_BISECT = 40  # halvings to find where a sampled face's downward part ends
_DOWN_EPS = 1e-9  # a normal this close to horizontal does not face down
# The build plate. Heights are measured along the print direction from the body's lowest point.
# - `plate` (an `overhangs` argument, the profile's `[fdm] layer_height`): a planar or freeform face
#   lying all within it of the plate is skipped, being squashed into the first layer (a 0.2mm-tall
#   bottom chamfer). A face rising higher from the plate, at a tilt, is judged.
# - `_PLATE_EPS`: float noise. A sampled curved face's point this close to the plate is held up by it.
#   Tiny, so that a round resting on the plate reads its true steepest angle (90deg) and width just
#   above it: the angle off the plate goes as the square root of the height (an 8mm round at 1e-6mm
#   reads 89.97deg and 7.996mm across).
# - A convex round underside is exempt only when it reaches the plate (its lowest steep point within
#   `plate` of it) and every steep point of it lies within its own radius of the plate (`_judged`).
_PLATE_EPS = 1e-12
_FLAT_CURVATURE = 1e-6  # 1/mm: a face curving less than this has no round top: it is judged as a plane

# Surfaces measured analytically. A cylinder and a cone turn their normal with u alone (`_turning`);
# a cylinder, a sphere and a torus's tube curve the same all round, so they are rounds. A cone is a
# straight-line overhang: judged by its angle alone, never a round top.
_KINDS = {GeomAbs_Cylinder: "cylinder", GeomAbs_Cone: "cone", GeomAbs_Sphere: "sphere", GeomAbs_Torus: "torus"}


@dataclass(frozen=True)
class Overhang:
    """A face found by `overhangs`: its steepest `angle` from vertical (deg),
    and where (`location`: the steepest point of a curved face, a planar
    face's centroid). A round's `width` is its width across its
    downward-facing part (mm), `concave` whether it is a round top (a hole's
    roof, True) or a round underside (a ball's, False), and, for a round
    underside, `on_plate` whether it rises from the build plate, like a
    bottom edge's round: its lowest steep point within the first layer
    (`plate`) of the plate, and every steep point of it within its radius
    of the plate.
    All None for a face that is not a round: a planar face, a cone, or a
    freeform face too flat or not curving one way."""

    angle: float
    face: object
    location: Vec
    width: float | None = None
    concave: bool | None = None
    on_plate: bool | None = None


class _Steep(NamedTuple):
    """A curved face's steepest point, and what measuring its round needs."""

    angle: float  # deg from vertical at its steepest point
    face: object
    u: float  # the steepest point's parameters
    v: float
    point: Vec  # the steepest point
    sampler: "_Sampler"
    kind: str  # "cylinder", "cone", "sphere", "torus", or "free"
    points: list | None  # points spanning its steep downward-facing parts; None: none sampled
    curvatures: list  # a freeform face's signed curvature across, at each steep sample
    steep: list  # its points steeper than the limit: samples, the climbed point, closed-form extremes


class _Sampler:
    """A curved face's outward normal and down component at (u, v), over
    its UV bounds. `normal` reads the surface anywhere; `at` only on the
    face and off the build plate (at most `floor` along `d`: a point the
    plate holds up never overhangs)."""

    def __init__(self, face, adaptor, d: Vec, floor: float):
        self.face, self.adaptor, self.d, self.floor = face, adaptor, d, floor
        self.u0, self.u1, self.v0, self.v1 = BRepTools.UVBounds_s(face)
        self._classifier = None  # built on first use: the analytic paths rarely need it
        self.sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        a = adaptor
        self.wrap_u = a.IsUPeriodic() and abs(self.u1 - self.u0 - a.UPeriod()) < 1e-9
        self.wrap_v = a.IsVPeriodic() and abs(self.v1 - self.v0 - a.VPeriod()) < 1e-9
        self._p, self._du, self._dv = gp_Pnt(), gp_Vec(), gp_Vec()

    def on_face(self, u: float, v: float) -> bool:
        if self._classifier is None:
            self._classifier = IntTools_FClass2d(self.face, _EPS)
        return self._classifier.Perform(gp_Pnt2d(u, v)) != TopAbs_OUT

    def normal(self, u: float, v: float):
        """`(down, angle_deg, point, n)` at (u, v) on the surface, None where
        the normal is undefined (a sphere's pole). `down` is -n.d; the angle
        from vertical is taken from n's down and horizontal parts, so it
        stays exact near 90deg."""
        p, du, dv = self._p, self._du, self._dv
        self.adaptor.D1(u, v, p, du, dv)
        n = du.Crossed(dv)
        size = n.Magnitude()
        if size < 1e-12:
            return None
        k = self.sign / size
        n = (n.X() * k, n.Y() * k, n.Z() * k)
        down = -_dot(n, self.d)
        h = tuple(c + down * e for c, e in zip(n, self.d))  # n's horizontal part
        return down, math.degrees(math.atan2(down, math.sqrt(_dot(h, h)))), (p.X(), p.Y(), p.Z()), n

    def height(self, point: Vec) -> float:
        return _dot(point, self.d) - self.floor

    def at(self, u: float, v: float):
        """`normal(u, v)`, or None off the face or on the plate."""
        if not self.on_face(u, v):
            return None
        s = self.normal(u, v)
        if s is None or self.height(s[2]) <= _PLATE_EPS:
            return None
        return s

    def grid(self) -> dict:
        """`{(i, j): (u, v, sample or None)}` over a `_GRID` x `_GRID` grid
        of the UV bounds, ends included."""
        n = _GRID - 1
        out = {}
        for i in range(_GRID):
            u = self.u0 + (self.u1 - self.u0) * i / n
            for j in range(_GRID):
                v = self.v0 + (self.v1 - self.v0) * j / n
                out[i, j] = (u, v, self.at(u, v))
        return out

    def neighbours(self, i: int, j: int):
        """Grid neighbours of (i, j), across the seam of a closed face."""
        n = _GRID - 1
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if self.wrap_u:
                a = (a - 1) % n + 1 if a > n else (n - 1 if a < 0 else a)  # column n is column 0
            if self.wrap_v:
                b = (b - 1) % n + 1 if b > n else (n - 1 if b < 0 else b)
            if 0 <= a <= n and 0 <= b <= n:
                yield a, b

    def climb(self, u: float, v: float, sample):
        """The steepest point uphill of (u, v): a pattern search over UV,
        halving its step down to 1e-12 of the bounds. `(u, v, sample)`."""
        su, sv = (self.u1 - self.u0) / (_GRID - 1), (self.v1 - self.v0) / (_GRID - 1)
        tiny_u, tiny_v = max(su, 1e-9) * 1e-12, max(sv, 1e-9) * 1e-12
        while su > tiny_u or sv > tiny_v:
            for du, dv in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                uu = min(max(u + du * su, self.u0), self.u1)
                vv = min(max(v + dv * sv, self.v0), self.v1)
                s = self.at(uu, vv)
                if s is not None and s[0] > sample[0]:
                    u, v, sample = uu, vv, s
                    break
            else:
                su, sv = su / 2, sv / 2
        return u, v, sample

    def edge_point(self, inside: tuple, outside: tuple):
        """The point where the downward part ends between grid points
        `inside` (downward) and `outside` (not, or off the face): bisected."""
        (ua, va), (ub, vb) = inside, outside
        best = None
        for _ in range(_BISECT):
            um, vm = (ua + ub) / 2, (va + vb) / 2
            s = self.at(um, vm)
            if s is not None and s[0] > _DOWN_EPS:
                ua, va, best = um, vm, s
            else:
                ub, vb = um, vm
        return best

    def steep_edge(self, inside: tuple, outside: tuple, steep_from: float):
        """The point where the steep part (steeper than `steep_from`) ends
        between grid points `inside` (steep) and `outside` (not, or off the
        face): bisected on the angle, like `edge_point`."""
        (ua, va), (ub, vb) = inside, outside
        best = None
        for _ in range(_BISECT):
            um, vm = (ua + ub) / 2, (va + vb) / 2
            s = self.at(um, vm)
            if s is not None and s[1] > steep_from:
                ua, va, best = um, vm, s
            else:
                ub, vb = um, vm
        return best

    def steep_edges(self, grid: dict, steep: set, steep_from: float) -> list:
        """The points where the steep part ends between each steep grid key
        in `steep` and its non-steep grid neighbours (across the seam of a
        closed face, from the seam's other copy): a steep region's highest
        point can lie between samples."""
        n = _GRID - 1
        out = []
        for i, j in steep:
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                si, sj = i, j
                if self.wrap_u and not 0 <= i + di <= n:
                    si = n - i  # column 0 is column n
                if self.wrap_v and not 0 <= j + dj <= n:
                    sj = n - j
                a, b = si + di, sj + dj
                if not (0 <= a <= n and 0 <= b <= n):
                    continue
                g = grid[a, b][2]
                if g is not None and g[1] > steep_from:
                    continue
                edge = self.steep_edge(grid[si, sj][:2], grid[a, b][:2], steep_from)
                if edge is not None:
                    out.append(edge[2])
        return out

    def curvature(self, u: float, v: float) -> float | None:
        """The principal curvature of larger size at (u, v), signed positive
        when the face bends toward its outward normal (concave: a hole's
        roof); None where it is undefined."""
        props = BRepLProp_SLProps(self.adaptor, u, v, 2, _EPS)
        if not props.IsCurvatureDefined():
            return None
        kmax, kmin = props.MaxCurvature(), props.MinCurvature()
        return self.sign * (kmax if abs(kmax) >= abs(kmin) else kmin)


def _components(sampler: _Sampler, grid: dict) -> list[list]:
    """The face's downward-facing parts: connected groups of grid keys whose
    sample faces down."""
    down = {key for key, (_u, _v, s) in grid.items() if s is not None and s[0] > _DOWN_EPS}
    seen, parts = set(), []
    for start in sorted(down):
        if start in seen:
            continue
        seen.add(start)
        stack, part = [start], []
        while stack:
            key = stack.pop()
            part.append(key)
            for nb in sampler.neighbours(*key):
                if nb in down and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        parts.append(part)
    return parts


def _canonical(d: Vec) -> Vec:
    """`d` or `-d`, whichever has its first non-zero coordinate positive."""
    return d if next(c for c in d if abs(c) > 1e-9) > 0 else tuple(-c for c in d)


def _axis(ax) -> tuple[Vec, Vec]:
    o, dd = ax.Location(), ax.Direction()
    return (o.X(), o.Y(), o.Z()), (dd.X(), dd.Y(), dd.Z())


def _surface_key(sampler: _Sampler):
    """Faces on one analytic surface (a hole's wall split in two by a later
    cut) share a key, so they are measured as one round; any other face is
    its own."""
    a = sampler.adaptor
    kind = a.GetType()

    def r(*xs):
        return tuple(round(x, 5) + 0.0 for x in xs)

    def line(ax):
        p, d = _axis(ax)
        d = _canonical(d)
        t = _dot(p, d)
        return r(*d), r(*(c - t * e for c, e in zip(p, d)))

    if kind == GeomAbs_Cylinder:
        c = a.Cylinder()
        return ("cylinder", *line(c.Axis()), r(c.Radius()))
    if kind == GeomAbs_Cone:
        c = a.Cone()
        apex = c.Apex()
        return ("cone", line(c.Axis())[0], r(apex.X(), apex.Y(), apex.Z()), r(c.SemiAngle()))
    if kind == GeomAbs_Sphere:
        s = a.Sphere()
        o = s.Location()
        return ("sphere", r(o.X(), o.Y(), o.Z()), r(s.Radius()))
    if kind == GeomAbs_Torus:
        t = a.Torus()
        o = t.Location()
        return ("torus", line(t.Axis())[0], r(o.X(), o.Y(), o.Z()), r(t.MajorRadius(), t.MinorRadius()))
    return FaceKey(sampler.face)


def _width(points: list, direction: Vec | None, d: Vec) -> float:
    """The extent of `points` across `direction` (horizontal), or, with no
    one direction (a ball), their greatest horizontal extent: the diameter
    of their convex hull seen along `d`."""
    if direction is not None:
        dots = [_dot(p, direction) for p in points]
        return max(dots) - min(dots)
    u, v = _basis(d)
    hull = _hull(sorted({(_dot(p, u), _dot(p, v)) for p in points}))
    return max((math.dist(a, b) for i, a in enumerate(hull) for b in hull[i + 1:]), default=0.0)


def _hull(pts: list) -> list:
    """The convex hull of sorted 2D points (Andrew's monotone chain)."""
    if len(pts) < 3:
        return pts

    def turn(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def overhangs(shape, direction, limit: float, max_round: float, everything: bool = False, *, plate: float):
    """Yield an `Overhang` for every face of `shape` that faces down
    (against `direction`) more than `limit` degrees (plus `OVERHANG_MARGIN`)
    from vertical somewhere off the build plate, unless it is a round small
    enough to print. With `everything`, also every face that faces down
    less steeply (the `max_overhang()` check's steepest face): the lint and
    the check read the same faces, rounds and verdicts.

    A planar or freeform face lying on the plate (all of it within `plate`,
    the first layer's height, of the body's lowest height) is skipped; a
    face rising higher from the plate at a tilt is judged. The angle is
    asin(-n.d): 0deg for a vertical wall, 90deg for a flat ceiling.

    A planar face has one normal. A cylinder's or cone's normal turns with
    u alone, so its steepest point is found in closed form: a vertical
    cylinder never faces down, and only a face holding a steep u is looked
    at further. Any other curved face is sampled on a grid over its UV
    bounds (points off the face skipped) and climbed to its steepest point.

    A curved face steeper than `limit` that curves the same all round is a
    round: a cylinder, a sphere, a torus (across its tube) or a freeform
    face read at its flattest steep sample. Its downward-facing parts that
    are steeper than `limit` (on every face of the same surface, so a
    hole's wall split by a later cut is one round) are measured across it,
    no wider than its diameter: a cylinder across its axis, a torus across
    its tube, a sphere through its centre (`_sphere_width`: a ball its
    diameter, a box corner's eighth of a sphere its radius), a freeform face
    over the hull of its downward parts. A round top (concave) at most
    `max_round` across prints; a round underside (convex) that narrow prints
    only when it reaches the plate (its lowest steep point within `plate`
    of it) and every steep point of it (samples, where the steep part ends
    between samples, the climbed point, and a cylinder's, sphere's or
    torus's steep region's extreme heights in closed form) lies within its
    radius of the plate: a bottom edge's round (steep within 0.29r of the
    plate), a small ball on the bed. Anything higher, or hanging off the
    plate however little (a rod across a step, a ball on a short post), is
    judged like a planar underside, whatever is under it: conservative on
    purpose (a ball on a post, a peg, a bead along a wall, a curved rod's
    arms rising from the plate), the author can allow() it. A freeform
    round's radius is its smallest over its steep samples. A cone is a
    straight-line overhang: judged by its angle alone.

    Limits: a sampled face's downward part narrower than the grid's spacing
    can pass unseen; closed-form extremes use the face's UV box, not its
    trim (a trimmed-away point can make a round underside read higher than
    it is); bridges (a flat roof), supports, and the body's
    orientation on the plate are not modelled; each body is checked on its
    own plate."""
    d = _unit(direction)
    loc = _to_local(d, _basis(d)[0])
    floor = _tight_bounds(shape, loc)[2]
    steep_from = limit + OVERHANG_MARGIN
    sin_steep = math.sin(math.radians(min(max(steep_from, -90.0), 90.0)))
    rounds: dict = {}  # surface key -> [_Steep]
    for face in faces_of(shape):
        adaptor = BRepAdaptor_Surface(face)
        kind = adaptor.GetType()
        if kind == GeomAbs_Plane:
            if _tight_bounds(face, loc)[5] - floor <= plate + _EPS:
                continue  # lying on the build plate, in the first layer (a face rising higher is judged)
            down = -_dot(plane_normal(face), d)
            if down <= 0:
                continue
            angle = math.degrees(math.asin(min(1.0, down)))
            if angle > steep_from or everything:
                yield Overhang(angle, face, centroid(face))
            continue
        if kind == GeomAbs_SurfaceOfExtrusion and _along(adaptor, d):
            continue  # swept along the print direction (a gear's flank): its normal is horizontal everywhere
        kind = _KINDS.get(kind, "free")
        if kind == "free" and _tight_bounds(face, loc)[5] - floor <= plate + _EPS:
            continue  # a freeform face lying on the build plate
        sampler = _Sampler(face, adaptor, d, floor)
        found = _turning(sampler, kind, sin_steep, everything) if kind in ("cylinder", "cone") else "sample"
        if found == "sample":
            found = _sampled(sampler, kind, steep_from, sin_steep, everything)
        if found is None:
            continue
        if found.angle > steep_from:
            rounds.setdefault(_surface_key(sampler), []).append(found)
        elif everything:
            yield Overhang(found.angle, face, found.point)
    # Faces on one surface are pooled under its key and judged as one round, even where the surface's
    # faces lie apart (a torus split into separate arcs): its steep points and width are taken over all of
    # them. Conservative by design: such a round may warn where each arc alone would pass.
    for parts in rounds.values():
        yield from _judged(parts, d, max_round, plate)


def _along(adaptor, d: Vec) -> bool:
    """Whether a surface of extrusion is swept along `d` (either way): its
    normal, across the sweep, is then perpendicular to `d` everywhere, so it
    never faces down (sampled, every point reads under `_DOWN_EPS`)."""
    sweep = adaptor.Direction()
    return abs(sweep.X() * d[0] + sweep.Y() * d[1] + sweep.Z() * d[2]) >= 1 - 1e-12


def _turning(s: _Sampler, kind: str, sin_steep: float, everything: bool):
    """A cylinder's or cone's steepest point in closed form, as a `_Steep`
    (with its steep downward arcs' ends as `points`); None if it never
    faces down (or, without `everything`, is nowhere steep); "sample" if its
    steepest column is not found on the face (an odd trim): sample it.

    Its unit normal is n(u) = c1 cos u + c2 sin u + c3 (the same along v),
    so its down, -n.d, is C + R cos(u - c): steepest at u = c, facing down
    within acos(-C/R) of it."""
    vm = (s.v0 + s.v1) / 2
    ns = [s.normal(u, vm) for u in (0.0, math.pi / 2, math.pi)]
    if any(x is None for x in ns):
        return "sample"
    n0, n1, n2 = (x[3] for x in ns)
    c3 = tuple((a + b) / 2 for a, b in zip(n0, n2))
    c1 = tuple((a - b) / 2 for a, b in zip(n0, n2))
    c2 = tuple(a - b for a, b in zip(n1, c3))
    big_a, big_b, big_c = -_dot(c1, s.d), -_dot(c2, s.d), -_dot(c3, s.d)
    reach = math.hypot(big_a, big_b)
    if big_c + reach <= _DOWN_EPS or (not everything and big_c + reach <= sin_steep):
        return None  # a vertical cylinder; or nowhere steep enough
    c = math.atan2(big_b, big_a) if reach > 1e-15 else 0.0
    turn = 2 * math.pi
    a = (s.u0 - c + math.pi) % turn - math.pi  # the face's u range is c + [a, a + span]
    span = s.u1 - s.u0

    def down(x: float) -> float:
        return big_c + reach * math.cos(x)

    # the steepest u on the face: the one nearest c (mod 2pi)
    x = min((min(max(k, a), a + span) for k in (0.0, turn)), key=lambda x: min(abs(x), abs(x - turn)))
    if down(x) <= _DOWN_EPS or (not everything and down(x) <= sin_steep):
        return None
    u = s.u0 + (x - a)
    vs = [vm] + [s.v0 + (s.v1 - s.v0) * j / (_GRID - 1) for j in range(_GRID)]
    v = next((v for v in vs if s.on_face(u, v)), None)
    if v is None:
        return "sample"
    top = s.normal(u, v)
    if top is None:
        return "sample"
    points, steep = None, []
    if kind == "cylinder":
        def arcs(above: float):  # the u ranges (as x) on the face where down > `above`, about each turn of c
            half = math.acos(min(1.0, max(-1.0, (above - big_c) / reach))) if reach > 0 else 0.0
            for k in (0.0, turn):
                lo, hi = max(a, k - half), min(a + span, k + half)
                if hi >= lo:
                    yield k, lo, hi

        points = []  # the ends of its steep downward arcs, along a line of the surface
        for k, lo, hi in arcs(0.0):
            if hi > lo and down(min(max(k, lo), hi)) > sin_steep:
                points += [_value(s.adaptor, s.u0 + (e - a), vm) for e in (lo, hi)]
        # Its steep region's extreme heights: along a line of the surface the height is highest at an end
        # (v0 or v1); round it, lowest at c and rising both ways, so the steep arcs' ends and their
        # steepest u. The face's UV box: a trim only removes points.
        for k, lo, hi in arcs(sin_steep):
            steep += [_value(s.adaptor, s.u0 + (e - a), ev)
                      for e in (lo, hi, min(max(k, lo), hi)) for ev in (s.v0, s.v1)]
    return _Steep(top[1], s.face, u, v, top[2], s, kind, points or None, [], steep)


def _value(adaptor, u: float, v: float) -> Vec:
    p = adaptor.Value(u, v)
    return (p.X(), p.Y(), p.Z())


def _sampled(s: _Sampler, kind: str, steep_from: float, sin_steep: float, everything: bool) -> _Steep | None:
    """A sampled curved face's steepest point (climbed from its steepest
    grid sample), as a `_Steep` with the points of its downward-facing
    parts that hold a sample steeper than `steep_from` (or the steepest
    one), their edges bisected, and its steep points (the climbed one, the
    steep samples, where the steep part ends between samples (bisected on
    the angle) and, on a sphere or torus, `_round_steep`'s closed-form
    extremes); None if it never faces down (or, without `everything`, is
    nowhere steeper)."""
    grid = s.grid()
    live = [(g[0], key) for key, (_u, _v, g) in grid.items() if g is not None]
    if not live:
        return None
    _, best = max(live)
    u, v, g = grid[best]
    for su, sv in _straight_down(s, kind):  # a closed-form steepest point: no plateau to stall the climb on
        seed = s.at(su, sv)
        if seed is not None and seed[0] > g[0]:
            u, v, g = su, sv, seed
    u, v, top = s.climb(u, v, g)
    if top[0] <= _DOWN_EPS or (top[1] <= steep_from and not everything):
        return None
    if top[1] <= steep_from:
        return _Steep(top[1], s.face, u, v, top[2], s, kind, None, [], [])
    steep = {key for key, (_u, _v, g) in grid.items() if g is not None and g[1] > steep_from}
    points = [top[2]]
    for part in _components(s, grid):
        if best not in part and steep.isdisjoint(part):
            continue
        inside = set(part)
        for key in part:
            gu, gv, g = grid[key]
            points.append(g[2])
            for nb in s.neighbours(*key):
                if nb not in inside:
                    edge = s.edge_point((gu, gv), grid[nb][:2])
                    if edge is not None:
                        points.append(edge[2])
    curvatures = []
    if kind == "free":  # read at every steep sample: the flattest one sets the round's width
        for gu, gv in [(u, v)] + [grid[key][:2] for key in steep]:
            k = s.curvature(gu, gv)
            if k is not None:
                curvatures.append(k)
    high = [top[2]] + [grid[key][2][2] for key in steep] + s.steep_edges(grid, steep, steep_from)
    if kind in ("sphere", "torus"):
        high += _round_steep(s, sin_steep)
    # No sample faces down (a sliver between grid points): its extent is
    # unknown, so `_judged` takes the round's diameter alone.
    return _Steep(top[1], s.face, u, v, top[2], s, kind, points if len(points) > 1 else None, curvatures, high)


def _straight_down(s: _Sampler, kind: str) -> list:
    """`(u, v)` of the points of a sphere or torus face whose outward normal
    is straight down (-d), when on the face, found in closed form: a
    sphere's one, or a torus's two (on the outer and inner sides of its
    tube, in the meridian plane holding d). None for a torus about the print
    axis, which faces straight down all round a circle, or for any other
    surface."""
    if kind == "sphere":
        sphere = s.adaptor.Sphere()
        o = sphere.Location()
        centres = [(o.X(), o.Y(), o.Z())]
        size = sphere.Radius()
    elif kind == "torus":
        torus = s.adaptor.Torus()
        o, axis = _axis(torus.Axis())
        w = tuple(-c + _dot(s.d, axis) * e for c, e in zip(s.d, axis))  # -d off the axis
        if math.sqrt(_dot(w, w)) <= 1e-9:
            return []
        w = _unit(w)
        centres = [tuple(c + side * torus.MajorRadius() * e for c, e in zip(o, w)) for side in (1.0, -1.0)]
        size = torus.MinorRadius()
    else:
        return []
    found = []
    for centre in centres:
        for side in (1.0, -1.0):  # convex: the point below the centre; concave: above it
            p = tuple(c - side * size * e for c, e in zip(centre, s.d))
            if kind == "sphere":
                u, v = ElSLib.Parameters_s(sphere, gp_Pnt(*p))
                if abs(abs(v) - math.pi / 2) < 1e-9:
                    # Its pole (a revolved ball's): every u is this one point, so it is tested on the face at
                    # the u's the face holds (`ElSLib` gives u = 0, which a partial sphere may not), and the
                    # climb starts just off it, where the normal is defined.
                    if not s.v0 - 1e-9 <= v <= s.v1 + 1e-9:
                        continue
                    u = next((x for x in ((s.u0 + s.u1) / 2, s.u0, s.u1) if s.on_face(x, v)), None)
                    if u is None:
                        continue
                    v -= math.copysign(1e-7, v)
                    g = s.normal(u, v)
                    if g is not None and g[0] >= 1 - 1e-9:
                        found.append((u, v))
                    continue
                u = _into(u, s.u0)
            else:
                u, v = ElSLib.Parameters_s(torus, gp_Pnt(*p))
                u, v = _into(u, s.u0), _into(v, s.v0)
            if not (s.u0 - 1e-9 <= u <= s.u1 + 1e-9 and s.v0 - 1e-9 <= v <= s.v1 + 1e-9) or not s.on_face(u, v):
                continue
            g = s.normal(u, v)
            if g is not None and g[0] >= 1 - 1e-9:
                found.append((u, v))
    return found


def _round_steep(s: _Sampler, sin_steep: float) -> list:
    """The extreme heights of a sphere's or torus's steep region (where its
    down exceeds `sin_steep`), in closed form over the face's UV box (a trim
    only removes points): so a partial arc cannot hide its highest steep
    point between grid samples.

    Both surfaces are O + (R + r cos v) e(u) + r sin v Z (a sphere: R = 0),
    with the unit normal +-(cos v e(u) + sin v Z), so down is
    A(u) cos v + B sin v, with A(u) = rho cos(u - phi). At each u its steep
    v's are an interval about atan2(B, A), the highest at its ends (down
    there is least). Over u the height is highest at the u range's ends,
    where e(u) lies along d (u = phi, phi + pi), where the steep region
    starts (hypot(A, B) = sin_steep), or where its interval meets the v
    range's ends: each a root of rho cos(u - phi) = b."""
    reads = [s.normal(u, v) for u, v in ((0.0, 0.0), (math.pi / 2, 0.0), (0.0, 0.5))]
    if any(x is None for x in reads):
        return []
    alpha, beta, mixed = (x[0] for x in reads)
    big_b = (mixed - alpha * math.cos(0.5)) / math.sin(0.5)
    rho, phi = math.hypot(alpha, beta), math.atan2(beta, alpha)

    def roots(b: float) -> list:
        if rho <= 1e-15 or abs(b) > rho:
            return []
        w = math.acos(b / rho)
        return [phi + w, phi - w]

    us = [s.u0, s.u1, phi, phi + math.pi]
    if sin_steep * sin_steep >= big_b * big_b:
        edge = math.sqrt(sin_steep * sin_steep - big_b * big_b)
        us += roots(edge) + roots(-edge)
    if not s.wrap_v:
        us += [x for ve in (s.v0, s.v1) if abs(math.cos(ve)) > 1e-12
               for x in roots((sin_steep - big_b * math.sin(ve)) / math.cos(ve))]
    turn = 2 * math.pi
    out = []
    for u in us:
        u = _into(u, s.u0)
        if u > s.u1 + 1e-9:
            continue
        u = min(u, s.u1)
        big_a = rho * math.cos(u - phi)
        reach = math.hypot(big_a, big_b)
        if reach < sin_steep - 1e-12 or reach <= 1e-15:
            continue
        centre, w = math.atan2(big_b, big_a), math.acos(min(1.0, sin_steep / reach))
        for k in range(-2, 3):
            lo, hi = max(s.v0, centre - w + k * turn), min(s.v1, centre + w + k * turn)
            if hi >= lo:
                out += [_value(s.adaptor, u, v) for v in (lo, hi, min(max(centre + k * turn, lo), hi))]
    return out


def _into(x: float, lo: float) -> float:
    """The angle `x` moved by whole turns to at least `lo` (just below it
    allowed), within a turn of it: a periodic parameter in a face's range."""
    turn = 2 * math.pi
    return x + turn * math.ceil((lo - 1e-9 - x) / turn)


def _sphere_width(points: list, centre: Vec, d: Vec) -> float:
    """A sphere's round measured through its centre, seen along `d`: the
    furthest its downward part reaches from the vertical line through the
    centre in some direction, plus how far it reaches the opposite way. A
    whole ball's or dome's underside is its diameter; a rounded box's corner
    (an eighth of a sphere, reaching out a quarter turn) its radius, like the
    edge rounds beside it."""
    u, v = _basis(d)
    flat = [(_dot(q, u), _dot(q, v)) for q in (tuple(a - b for a, b in zip(p, centre)) for p in points)]
    hull = _hull(sorted(set(flat)))
    best = 0.0
    for x, y in flat:
        reach = math.hypot(x, y)
        back = 0.0
        if reach > 1e-9:  # how far the part reaches the other way from the centre
            back = max(0.0, max((-(hx * x + hy * y) / reach for hx, hy in hull), default=0.0))
        best = max(best, reach + back)
    return best


def _judged(parts: list[_Steep], d: Vec, max_round: float, plate: float):
    """The steep curved faces of one surface, as `Overhang`s, unless they
    are a round that prints: at most `max_round` across, and a round top, or
    a round underside that reaches the plate (its lowest steep point within
    `plate`, the first layer, of it) and whose steep points (on every face)
    all lie within its radius of the plate."""
    steepest = max(parts, key=lambda p: p.angle)
    s, kind = steepest.sampler, steepest.kind
    a = s.adaptor
    width = concave = on_plate = radius = None
    known = all(part.points is not None for part in parts)
    points = [p for part in parts for p in (part.points or ())]
    n = s.normal(steepest.u, steepest.v)
    if kind == "cylinder":
        c = a.Cylinder()
        o, axis = _axis(c.Axis())
        across = _cross(_canonical(axis), d)
        radius = c.Radius()
        width = 2 * radius
        if known and math.sqrt(_dot(across, across)) > 1e-9:
            width = min(width, _width(points, _unit(across), d))
        concave = _concave(n, steepest.point, _on_line(steepest.point, o, axis))
    elif kind == "sphere":
        sphere = a.Sphere()
        o = sphere.Location()
        centre = (o.X(), o.Y(), o.Z())
        radius = sphere.Radius()
        width = 2 * radius
        if known:
            width = min(width, _sphere_width(points, centre, d))
        concave = _concave(n, steepest.point, centre)
    elif kind == "torus":
        torus = a.Torus()
        o, axis = _axis(torus.Axis())
        p = steepest.point
        radial = tuple(c - e for c, e in zip(p, _on_line(p, o, axis)))  # from the axis out to p
        ring = tuple(c + torus.MajorRadius() * e for c, e in zip(o, _unit(radial)))  # the tube's centre near p
        radius = torus.MinorRadius()
        width = 2 * radius
        out = _unit(radial)
        # Measured in p's meridian plane (out, axis), across d's part in it: the same tube reads the same
        # width whichever way d tilts.
        side = _cross(axis, out)
        dm = tuple(c - _dot(d, side) * e for c, e in zip(d, side))
        across = _cross(side, dm)
        if known:  # each point turned about the axis into p's meridian plane: measured across the tube
            meridian = []
            for q in points:
                rel = tuple(c - e for c, e in zip(q, o))
                h = _dot(rel, axis)
                rho = math.sqrt(max(0.0, _dot(rel, rel) - h * h))
                meridian.append(tuple(c + rho * e + h * f for c, e, f in zip(o, out, axis)))
            flat = math.sqrt(_dot(across, across)) > 1e-6
            if flat:  # and p's own arc in closed form, so the grid's alignment cannot shorten it
                meridian += _meridian_arc(s, steepest.u, _unit(across))
            width = min(width, _width(meridian, _unit(across) if flat else None, d))
        concave = _concave(n, p, ring)
    elif kind == "free" and all(part.curvatures for part in parts):
        ks = [k for part in parts for k in part.curvatures]
        flattest = min(abs(k) for k in ks)
        if flattest > _FLAT_CURVATURE and (all(k > 0 for k in ks) or all(k < 0 for k in ks)):
            width = 2 / flattest
            radius = 1 / max(abs(k) for k in ks)  # its smallest: conservative
            if known:
                width = min(width, _width(points, None, d))
            concave = ks[0] > 0
    if width is not None:
        if not concave:
            heights = [part.sampler.height(q) for part in parts for q in part.steep]
            on_plate = bool(heights) and min(heights) <= plate + _EPS and max(heights) <= radius + _EPS
        if width <= max_round + _EPS and (concave or on_plate):
            return
    for part in parts:
        yield Overhang(part.angle, part.face, part.point, width, concave, on_plate)


def _meridian_arc(s: _Sampler, u: float, across: Vec) -> list:
    """The points of a torus's tube circle at `u` that bound its downward
    arc's extent along `across` (a direction in that meridian plane): the
    arc's ends and its extremes along `across`, within the face's v range.
    Down there is A cos v + B sin v and the position along `across`
    K + a cos v + b sin v."""
    reads = [s.normal(u, v) for v in (0.0, math.pi / 2)]
    if any(x is None for x in reads):
        return []
    big_a, big_b = reads[0][0], reads[1][0]
    at = {v: _dot(_value(s.adaptor, u, v), across) for v in (0.0, math.pi / 2, math.pi, -math.pi / 2)}
    a, b = (at[0.0] - at[math.pi]) / 2, (at[math.pi / 2] - at[-math.pi / 2]) / 2
    centre, turn = math.atan2(big_b, big_a), 2 * math.pi
    out = []
    for k in range(-2, 3):
        lo = max(s.v0, centre - math.pi / 2 + k * turn)
        hi = min(s.v1, centre + math.pi / 2 + k * turn)
        if hi < lo:
            continue
        vs = [lo, hi]
        for x in (math.atan2(b, a), math.atan2(b, a) + math.pi):
            x = _into(x, lo)
            if x <= hi:
                vs.append(x)
        out += [_value(s.adaptor, u, v) for v in vs]
    return out


def _on_line(p: Vec, o: Vec, axis: Vec) -> Vec:
    """The foot of `p` on the line through `o` along `axis`."""
    t = _dot(tuple(a - b for a, b in zip(p, o)), axis)
    return tuple(a + t * e for a, e in zip(o, axis))


def _concave(n, p: Vec, centre: Vec) -> bool:
    """Whether the outward normal `n` (a `_Sampler.normal`) at `p` points
    toward the centre of its curvature `centre`: a round top."""
    return n is not None and _dot(n[3], tuple(a - b for a, b in zip(p, centre))) < 0


def _overhang(shape, part: Part, name, source, profile: Profile) -> list[Diagnostic]:
    """`potential-overhang` warnings: every face `overhangs` finds past
    `max_overhang` along the part's print direction (L1: its own, an
    ancestor's or the profile's, `print_direction_of`), a round saying how
    wide it is and what to do. A teardrop's clip (`kernel.holes.is_clip`),
    a short bridge, is left out (M6a)."""
    from aicad.kernel.holes import CLIP_BRIDGE_MAX

    diags = []
    limit, max_round = profile.max_overhang, profile.max_round_top
    direction = print_direction_of(part, profile).value
    for found in overhangs(shape, direction, limit.value, max_round.value,
                           plate=profile.layer_height.value):
        if _is_clip_face(source, found.face):
            continue  # M6a: a teardrop's clip is a short bridge (Decision 13)
        mount = _mount_cut_of(source, found.face)
        roof = _roof_span(found.face, _unit(direction)) if mount is not None else None
        if roof is not None and roof <= CLIP_BRIDGE_MAX + 1e-9:
            continue  # W2: a clip's mount's roof up to a short bridge's span (a tie slot's channel) prints
        measured = Quantity(found.angle, "angle")
        if roof is not None:
            what = _wide_roof_text(mount, roof)
        elif found.width is None:
            what = f"(max {limit}; heuristic: ignores bridges/supports)"
        elif found.concave:
            what = (f"over a round top {found.width * mm} across; use a teardrop or pointed top (max {limit}, "
                    f"or a round up to {max_round} across; heuristic: ignores bridges/supports)")
        elif found.width <= max_round.value + _EPS:  # narrow, but not rising from the plate
            what = (f"over a round underside {found.width * mm} across off the plate; use a chamfer or cone under "
                    f"it (max {limit}; a round underside up to {max_round} across only where it rises from the "
                    "plate, its steep part within its radius of it; heuristic: ignores bridges/supports)")
        else:
            what = (f"over a round underside {found.width * mm} across; use a chamfer or cone under it "
                    f"(max {limit}, or a round up to {max_round} across; heuristic: ignores bridges/supports)")
        diags.append(_diag(
            WARNING, "potential-overhang", part, f"{name(found.face)} overhangs {measured} from vertical {what}",
            source(found.face), measured=measured, expected=Bound("<=", limit), location=found.location,
            flags=_flags_of(source, found.face),
        ))
    return diags


# --- exceeds-build-volume --------------------------------------------------------------


def _build_volume(shape, part: Part, profile: Profile) -> list[Diagnostic]:
    """The body's world-axis bounding box against the build volume, axis by
    axis. Does not try other orientations that might fit."""
    x0, y0, z0, x1, y1, z1 = _tight_bounds(shape)
    size = (x1 - x0, y1 - y0, z1 - z0)
    limit = tuple(q.value for q in profile.build_volume)
    over = [axis for axis, s, lim in zip("xyz", size, limit) if s > lim + _EPS]
    if not over:
        return []
    measured = tuple(s * mm for s in size)
    expected = Bound("<=", tuple(profile.build_volume))
    return [_diag(
        WARNING, "exceeds-build-volume", part,
        f"body is {' x '.join(map(str, measured))}, larger than the build volume "
        f"{' x '.join(map(str, profile.build_volume))} along {', '.join(over)}",
        measured=measured, expected=expected, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
    )]


# The body lints, by code: `(shape, part, names, sources, profile) -> diagnostics`.
# `aicad.process.PROCESSES` says which process runs which.
BODY_LINTS = {
    "thin-wall": _thin_wall,
    "potential-overhang": _overhang,
    "exceeds-build-volume": lambda shape, part, _names, _sources, profile: _build_volume(shape, part, profile),
    # R2: the CNC lints (`kernel.cnc_lints`), each the part's findings of its code, made once per part
    **{code: _cnc.feature_lint(code) for code in (*_cnc.FEATURE_CODES, *_cnc.BREP_CODES)},
    # the casting lints (`kernel.cast_lints`), each the part's findings of its code, made once per part
    **{code: _cast.lint(code) for code in _cast.CODES},
    # the moulding lints (`kernel.mould_lints`), likewise
    **{code: _mould.lint(code) for code in _mould.CODES},
    # the turning lints (`kernel.turn_lints`), each the part's findings of its code, made once per part
    **{code: _turn.lint(code) for code in _turn.CODES},
    # the tube lint (`kernel.tube_lints`): a welded frame's tube and its stock
    "tube-stock": _tube.lint,
    # the sheet-metal lints (`kernel.sheet_lints`), read off the part's flat pattern, made once per part
    **{code: _sheet.lint(code) for code in _sheet.CODES},
    # every process: a hole's wall to its body's edge (`kernel.hole_edge`)
    "hole-edge": _hole_edge.lint,
}


# --- port lints (M2d Task 3) ------------------------------------------------------------------------

_OBSTRUCT_GRID = 25  # samples along each side of a port face's outline (`port-obstructed`)
_COLUMN_GRID = 9  # samples along each side of a loaded port's face (`load-across-layers`): at least 81 on it
_COLUMN_GRID_MAX = 144  # the finest grid a side, refined from 9 until 81 points lie on the face
_SIDE = 1e-3  # mm: how far either side of a face a sample is classified
# `port-obstructed`: joined parts whose footprints cover at least this share of the face's bare area hold the
# face, and only what stands under them counts (final review B3)
_MATES_HOLD = 0.5
_OBSTRUCT_MIN_AREA = 1.0  # mm²: `port-obstructed` fires at max(this, _OBSTRUCT_MIN_SHARE of the outline)
_OBSTRUCT_MIN_SHARE = 0.01
_SLOPE = (10.0, 80.0)  # deg: `load-on-brace` fires between these (the mating part bears on a slope)
_PULLS_OFF = 100.0  # deg: and above this (the load pulls the mating part off the face)
_ACROSS = 45.0  # deg: `load-across-layers` fires for a load within this of the print direction
_COLUMN_SHARE = 0.9  # unless it presses toward the bed over a column under this share of the face
_HOLD = 0.01  # mm: a gap's ceiling is read this far under and over it (`load-across-layers`' bridged gap)
_OPENING_MIN = 1e-3  # mm³: `opening-too-small` fires above max(this, the boolean noise floor)

# Each lint's processes (None: every process), held equal to `aicad.lints.LINTS` by a meta-test: the body
# lints as `aicad.process.PROCESSES` gives them, the rest as each implementation below runs them.
IMPLEMENTED: dict[str, tuple[str, ...] | None] = {
    **{code: tuple(kind for kind, p in PROCESSES.items() if code in p.lints) for code in BODY_LINTS},
    "unused-port": None, "port-obstructed": None, "load-on-brace": None, "load-across-layers": ("fdm",),
    "opening-too-small": None, "load-unsupported": None, "load-unstated": None, "internal-void": None,
    "load-path": None, "rail-datum": ("cnc",), "parts-overlap": None,
}


class _Classifier:
    """Points against one solid, with a reused classifier: IN or not."""

    def __init__(self, shape):
        self.shape = shape
        self.c = BRepClass3d_SolidClassifier(shape)

    def inside(self, p: Vec) -> bool:
        self.c.Perform(gp_Pnt(*p), _EPS)
        return self.c.State() == TopAbs_IN


def _port_lints(built: Built, profile: Profile) -> list[Diagnostic]:
    """`port-obstructed` on every face port declared on a part's own face,
    and the load lints on every loaded port (a forwarded one only when it
    gives a load of its own, even one equal to its child's: the child may be
    turned), in tree order. Locations are world points."""
    diags = []
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        for port in node.part.ports.values():
            if port.via is None and port.kind == "face" and node.local_body is not None:
                diags += [_placed(d, node) for d in _obstructed(node, port, _mates(built, port))]
            if port.load is not None and (port.via is None or port.own_load):
                face_node = _face_node(built, port)
                if face_node is not None and face_node.local_body is not None and face_node.part.kind != "tool":
                    load = _load_in(node, face_node, port.load)
                    given = None if face_node is node else (node.part, _unit(port.load), port.via and port.via.load)
                    datum = port.kind in ("datum", "frame")
                    lies_on = _datum_faces(built, face_node, port) if datum else None
                    frame = _local_frame(built, face_node, port) if datum else None
                    diags += [_placed(d, face_node)
                              for d in _loaded(face_node, port, load, profile, given, lies_on, frame)]
    return diags


def load_angles(built: Built) -> dict[str, float]:
    """`{port path: θ}` for every loaded face port on one flat face (or
    several facing one way): θ the angle (deg) between its load and the
    face's inward normal, as `load-on-brace` reads it. Skill matching uses
    it (M2d Task 8): a load across its face (45deg < θ < 135deg) is a part
    hung on a wall or fixed to its side, which is what `mounting-and-bracing`
    is about; a load square into a face (a box on the floor, a board on its
    standoffs) is not.

    A hardware hole-pattern port of a loaded part gets θ too (M2d Task 8
    fix round 1): the angle between its holes' axis and the load of its
    part that runs most nearly across them, so 45deg < θ < 135deg is a part
    hung from its fixings (the screws in shear: a wall bracket whose only
    stated load is its arm's), and a load along the holes (a box screwed
    down to a base, a board on its standoffs' screws) is not."""
    out: dict[str, float] = {}
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        out.update(_fixings_angles(node))
        for port in node.part.ports.values():
            if port.load is None or port.kind != "face" or not (port.via is None or port.own_load):
                continue
            face_node = _face_node(built, port)
            if face_node is None or face_node.local_body is None:
                continue
            try:
                _tag, faces = _port_faces(face_node, port.ref)
            except AicadError:
                continue
            normals = {tuple(round(c, 9) for c in _unit(plane_normal(f))) for f in faces if is_planar(f)}
            if len(normals) != 1:
                continue
            n = next(iter(normals))
            out[str(port)] = _angle_deg(_load_in(node, face_node, port.load), tuple(-c for c in n))
    return out


def _fixings_angles(node: Built) -> dict[str, float]:
    """`{port path: θ}` for each hardware hole-pattern port of `node`'s
    part when the part states a load (`load_angles`): θ between the holes'
    axis and the load nearest square to it, both placed."""
    loads = [_world_vec(node, _unit(p.load)) for p in node.part.ports.values() if p.load is not None]
    out: dict[str, float] = {}
    for port in node.part.ports.values() if loads else ():
        if port.kind != "pattern" or port.hardware is None:
            continue
        try:
            n = _unit(port_frame(node, port).frame.n)
        except AicadError:
            continue
        out[str(port)] = min((_angle_deg(load, n) for load in loads), key=lambda theta: abs(theta - 90.0))
    return out


def _load_in(node: Built, face_node: Built, load: Vec) -> Vec:
    """A load given in `node`'s own axes (a forwarding port's, in its
    assembly's), in `face_node`'s (the child whose face it is on), through
    both placements."""
    if face_node is node:
        return _unit(load)
    world = _world_vec(node, _unit(load))
    if face_node.placement is None:
        return _unit(world)
    w = gp_Vec(*world).Transformed(face_node.placement.Inverted())
    return _unit((w.X(), w.Y(), w.Z()))


def _forwards(end: object, port: Port) -> bool:
    """Whether joint end `end` is `port` or a port forwarding it."""
    while isinstance(end, Port):
        if end is port:
            return True
        end = end.via
    return False


def _mates(built: Built, port: Port) -> list[Built]:
    """The placed parts joined to `port` (a joint's other end, through any
    forwarding port) or placed on it (`.on(port)`), as nodes of `built`."""
    by_part = {id(node.part): node for node in _walk(built)}
    found = []
    for node in _walk(built):
        for j in node.part.joints:
            for mine, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if _forwards(mine, port) and isinstance(other, Port) and id(other.owner) in by_part:
                    found.append(by_part[id(other.owner)])
        for child in node.part.children.values():
            placement = child.__dict__.get("_placement")
            if placement is not None and _forwards(placement.ref, port) and id(child) in by_part:
                found.append(by_part[id(child)])
    return list({id(n): n for n in found}.values())


def _face_node(built: Built, port: Port) -> Built | None:
    """The node whose body the port's face or frame is on: its own part's,
    or for a forwarded port the child whose port it re-exposes."""
    origin = port
    while origin.via is not None:
        origin = origin.via
    for node in _walk(built):
        if node.part is origin.owner:
            return node
    return None


def _port_faces(node: Built, ref) -> tuple[Tag | None, list]:
    """The concrete tag of face ref `ref` on `node`'s body as modelled, and
    its faces there (none when a later feature consumed them all)."""
    try:
        tag = node.selected(ref).tag
        keys = list(resolve(node.local_body.table, tag))
    except AicadError:
        return None, []
    return tag, [key.face for key in keys]


def _recorded_normal(node: Built, tag: Tag) -> Vec | None:
    """The face role's normal as its feature recorded it when applied
    (`record_roles`), in the part's own axes, if it is one flat normal."""
    roles = node.roles.get((tag.feature, tag.index), {})
    n = roles.get((tag.role, tag.key))
    return tuple(float(c) for c in n) if isinstance(n, tuple) and len(n) == 3 else None


def _name_of(key) -> str:
    feature, index = key
    return feature.name if index is None else f"{feature.name}[{index}]"


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" and {names[-1]}"


def _inside_box(p: Vec, box, eps: float = _EPS) -> bool:
    return all(box[i] - eps <= p[i] <= box[i + 3] + eps for i in range(3))


def _outlines(faces, boxes, n: Vec, w0: float):
    """The port face's original outline as rectangles in the frame (u, v)
    = `_basis(n)`, one per instance or connected piece: each tool box of
    its feature that has a face on its plane (along the part's axes: a
    box's side), and each face it has now; rectangles that overlap are
    merged (a face inside its instance's box side is that instance's).
    Several instances (a pattern's dado floors) are gridded each on its
    own outline, never on one rectangle round them all."""
    u, v = _basis(n)
    loc = _to_local(n, u)
    rects = []
    if max(abs(c) for c in n) > 1 - 1e-9:  # a box's face lies on the plane only along an axis
        for box in boxes:
            corners = [(box[0 + 3 * a], box[1 + 3 * b], box[2 + 3 * c]) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
            ws = [_dot(p, n) for p in corners]
            if min(abs(min(ws) - w0), abs(max(ws) - w0)) > 1e-6:
                continue
            xs, ys = [_dot(p, u) for p in corners], [_dot(p, v) for p in corners]
            rects.append([min(xs), min(ys), max(xs), max(ys)])
    for face in faces:
        x0, y0, _z0, x1, y1, _z1 = _tight_bounds(face, loc)
        rects.append([x0, y0, x1, y1])
    merged = True
    while merged:  # merge rectangles that overlap with some area, until none do
        merged = False
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                a, b = rects[i], rects[j]
                if min(a[2], b[2]) - max(a[0], b[0]) > _EPS and min(a[3], b[3]) - max(a[1], b[1]) > _EPS:
                    rects[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    del rects[j]
                    merged = True
                    break
            if merged:
                break
    return u, v, [((r[0], r[1]), (r[2], r[3])) for r in rects if r[2] - r[0] > _EPS and r[3] - r[1] > _EPS]


class _Region:
    """One outline rectangle of a port face, gridded K x K by cell centres:
    the grid's points on the plane, each cell's area, and which cells are
    covered (material both sides of the face) and by which features."""

    def __init__(self, lo, hi, u: Vec, v: Vec, n: Vec, w0: float):
        self.lo, self.hi, self.u, self.v, self.n, self.w0 = lo, hi, u, v, n, w0
        k = _OBSTRUCT_GRID
        self.du, self.dv = (hi[0] - lo[0]) / k, (hi[1] - lo[1]) / k
        self.cell = self.du * self.dv
        self.covered: dict[tuple[int, int], list] = {}  # cell -> the feature keys whose tool boxes hold it

    def point(self, i: int, j: int) -> Vec:
        a, b = self.lo[0] + (i + 0.5) * self.du, self.lo[1] + (j + 0.5) * self.dv
        return tuple(a * x + b * y + self.w0 * z for x, y, z in zip(self.u, self.v, self.n))

    def side(self, p: Vec, s: float) -> Vec:
        return tuple(c + s * _SIDE * e for c, e in zip(p, self.n))


def _islands(region: _Region, cells: set, classifier) -> set:
    """The cells of `cells` in islands (4-connected) entirely surrounded by
    bare face: none on the grid's edge, and every cell beside them has
    material just under the face and none just over it (a lip or boss
    inside the outline, not what touches the face's edge or splits it)."""
    k = _OBSTRUCT_GRID
    out, seen = set(), set()
    for start in cells:
        if start in seen:
            continue
        island, todo = {start}, [start]
        while todo:
            i, j = todo.pop()
            for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if c in cells and c not in island:
                    island.add(c)
                    todo.append(c)
        seen |= island
        if any(i in (0, k - 1) or j in (0, k - 1) for i, j in island):
            continue
        rim = {c for i, j in island for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1))} - island
        bare = True
        for c in rim:
            p = region.point(*c)
            if classifier.inside(region.side(p, 1)) or not classifier.inside(region.side(p, -1)):
                bare = False
                break
        if bare:
            out |= island
    return out


def _filled(hit: set) -> set:
    """The K x K grid cells `hit`, with every hole in them filled: the cells
    not hit and not reached from the grid's edge through cells not hit (a
    mate's footprint with a locating hole in it covers the hole)."""
    k = _OBSTRUCT_GRID
    outside = {(i, j) for i in range(k) for j in range(k) if (i in (0, k - 1) or j in (0, k - 1)) and (i, j) not in hit}
    todo = list(outside)
    while todo:
        i, j = todo.pop()
        for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if 0 <= c[0] < k and 0 <= c[1] < k and c not in hit and c not in outside:
                outside.add(c)
                todo.append(c)
    return {(i, j) for i in range(k) for j in range(k)} - outside


def _first_hit(intersector, start: Vec, d: Vec) -> float:
    """The parameter of the first crossing of a shape's faces along the ray
    from `start` along `d` (inf: none)."""
    intersector.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*d)), 0.0, 1e7)
    return min((intersector.WParameter(k) for k in range(1, intersector.NbPnt() + 1)), default=math.inf)


def _world_vec(node: Built, d: Vec) -> Vec:
    if node.placement is None:
        return d
    w = gp_Vec(*d).Transformed(node.placement)
    return (w.X(), w.Y(), w.Z())


def _leaves(mate: Built) -> list[Built]:
    """The bodies a joined part brings: itself, or every part (not a tool)
    inside a joined assembly."""
    return [m for m in _walk(mate) if m.part.kind == "part" and m.body is not None]


def _under_mates(node: Built, region: _Region, mates: list[Built], cells: set) -> tuple[set, dict, set]:
    """Which covered `cells` the joined parts' footprints sit over and
    clear, which they cut through (cell -> the mate), and the footprint
    itself (every grid cell any mate covers). A mate's footprint is its
    leaf bodies seen along the face's normal, holes filled; over a covered
    cell it clears when, along +n from the face, none of its material
    comes before the standing material ends."""
    n_world = _unit(_world_vec(node, region.n))
    own = IntCurvesFace_ShapeIntersector()
    own.Load(node.local_body.shape, _EPS)
    heights = {c: _first_hit(own, region.side(region.point(*c), 1), region.n) for c in cells}
    covers: dict[tuple, list] = {c: [] for c in cells}  # cell -> [(mate, clears)]
    k = _OBSTRUCT_GRID
    footprints: set = set()
    for mate in mates:
        for leaf in _leaves(mate):
            ray = IntCurvesFace_ShapeIntersector()
            ray.Load(leaf.body.shape, _EPS)
            starts = {(i, j): node.to_world(region.side(region.point(i, j), 1)) for i in range(k) for j in range(k)}
            first = {c: _first_hit(ray, s, n_world) for c, s in starts.items()}
            footprint = _filled({c for c, t in first.items() if t < math.inf})
            footprints |= footprint
            if not cells:
                continue
            inside = _Classifier(leaf.body.shape)
            for c in cells:
                if c in footprint:
                    clears = not inside.inside(starts[c]) and first[c] >= heights[c] - 1e-6
                    covers[c].append((mate, clears))
    exempt = {c for c, found in covers.items() if found and all(clears for _, clears in found)}
    cut = {c: next(m for m, clears in found if not clears) for c, found in covers.items()
           if found and not all(clears for _, clears in found)}
    return exempt, cut, footprints


def _on_face(region: _Region, c: tuple, classifier, mine) -> bool:
    """Whether grid cell `c` is on the bare face: on the port feature's own
    outline, material just under it and none just over it."""
    p = region.point(*c)
    return mine.holds(region, p) and classifier.inside(region.side(p, -1)) and not classifier.inside(region.side(p, 1))


def _edge_band(cells: set) -> set:
    """One band of `cells` peeled from one edge of the grid: the lines
    (rows or columns) covered end to end, consecutive from that edge, at
    most a third of the grid deep; of the four edges, the one whose band
    is deepest. A wall standing along the face's edge (with its foot's
    fillet): a mating part butts against it. A second band, or more than a
    third of the face, still obstructs."""
    k = _OBSTRUCT_GRID
    best: set = set()
    for lines in ([[(i, j) for i in range(k)] for j in range(k)],  # rows, from v's low edge up
                  [[(i, j) for i in range(k)] for j in reversed(range(k))],
                  [[(i, j) for j in range(k)] for i in range(k)],  # columns, from u's low edge
                  [[(i, j) for j in range(k)] for i in reversed(range(k))]):
        band: set = set()
        for line in lines[:k // 3]:
            if not all(c in cells for c in line):
                break
            band.update(line)
        if len(band) > len(best):
            best = band
    return best


def _obstructed(node: Built, port: Port, mates: list[Built]) -> list[Diagnostic]:
    """`port-obstructed`: material of the port's own part standing on its
    face. Each piece of the face's original outline (`_outlines`: each
    instance's tool box side on the face's plane, with the faces it has
    now) is gridded 25 x 25 by cell centres; each point offset 1e-3mm
    along +n and -n is classified against the body: material on both sides
    is covered. Only points inside another feature's tool box can be
    covered (that box is what stands there), so only those are classified;
    and only points on the face the port's feature made (`_OwnOutline`:
    within its own tools, so a round pocket's floor is its circle, not the
    square box round it). On a cut's floor, features before the cut stand
    nowhere: it removed them there (M2d Task 5 fix round 1).
    The outline's area is the face's area now plus the covered area.

    Of the covered cells, these do not count: when parts are joined to the
    port, those their footprints sit over and clear (`_under_mates`: a
    lid's lip inside the case's rim, a boss through the mate's locating
    hole); when nothing is joined, islands surrounded by bare face
    (`_islands`: a lip or boss inside the outline); and then one band
    along one edge of each piece, at most a third deep (`_edge_band`: an
    upright along the face's edge). It fires when the cells that count
    cover at least max(1mm², 1% of the outline); that area is `measured`.
    It names the features whose tool boxes hold the covered points and
    the share of the outline they stand on, measured exactly.

    Limits: a face along none of the part's axes takes its outline from
    the faces it has now (an edge strip covered whole can go unseen); a
    face no tool box of its feature lies on (a fillet's, a shell's) too."""
    tag, faces = _port_faces(node, port.ref)
    if tag is None:
        return []
    faces = [f for f in faces if is_planar(f)]
    n = plane_normal(faces[0]) if faces else _recorded_normal(node, tag)
    if n is None:
        return []
    n = _unit(n)
    own = [key for key in node.tools if key[0] is tag.feature and (tag.index is None or key[1] == tag.index)]
    boxes = [box for key in own for box in node.tools[key]]
    if faces:
        w0 = _dot(centroid(faces[0]), n)
    else:  # consumed whole: the feature's box side along n
        ends = [max(_dot((box[0 + 3 * a], box[1 + 3 * b], box[2 + 3 * c]), n)
                    for a in (0, 1) for b in (0, 1) for c in (0, 1)) for box in boxes]
        if not ends:
            return []
        w0 = max(ends)
    u, v, rects = _outlines(faces, boxes, n, w0)
    if not rects:
        return []
    others = [(key, box) for key, bs in node.tools.items() if key[0] is not tag.feature for box in bs]
    if getattr(tag.feature, "cut", False) is True:  # a cut's floor: what stood there before it was cut away
        timeline = {id(f): k for k, f in enumerate(node.part.features)}
        at = timeline.get(id(tag.feature), -1)
        others = [(key, box) for key, box in others if timeline.get(id(key[0]), at + 1) > at]
    shape = node.local_body.shape
    classifier = None
    mine = _OwnOutline(boxes)
    regions = []
    for lo, hi in rects:
        region = _Region(lo, hi, u, v, n, w0)
        for i in range(_OBSTRUCT_GRID):
            for j in range(_OBSTRUCT_GRID):
                p = region.point(i, j)
                above = region.side(p, 1)
                holders = [key for key, box in others if _inside_box(above, box)]
                if not holders or not mine.holds(region, p):
                    continue
                classifier = classifier or _Classifier(shape)
                if classifier.inside(above) and classifier.inside(region.side(p, -1)):
                    region.covered[(i, j)] = holders
        regions.append(region)
    covered_area = sum(len(r.covered) * r.cell for r in regions)
    if covered_area == 0:
        return []
    outline = sum(area(f) for f in faces) + covered_area
    threshold = max(_OBSTRUCT_MIN_AREA, _OBSTRUCT_MIN_SHARE * outline)
    counted_area, counted, standing, cutters = 0.0, [], set(), []
    under = {id(r): _under_mates(node, r, mates, set(r.covered)) for r in regions} if mates else {}
    # When the joined parts' footprints cover most of the face's bare area (`_MATES_HOLD`), the face is
    # theirs: where they sit is measured, so only what stands under them counts (they clear it or cut it),
    # and what stands beside them is the locating geometry they sit between (a battery between its cradle's
    # walls, a lid inside its rim), which no_interference checks. A small mate (a washer) leaves most of the
    # face to whatever else the port carries, so the whole face still counts there (final review B3).
    # The features whose tool box holds the whole outline (the Box a Shell hollowed, round its own floor) hold
    # the face itself: they are named only where nothing else stands (final review B-M2).
    k = _OBSTRUCT_GRID - 1
    enclosing = {key for key, box in others
                 if all(_inside_box(r.point(i, j), box, 1e-3) for r in regions for i in (0, k) for j in (0, k))}
    held = False
    if mates:
        bare = sum(area(f) for f in faces)
        on_bare = sum(r.cell for r in regions for c in under[id(r)][2]
                      if c not in r.covered and _on_face(r, c, classifier or _Classifier(shape), mine))
        held = bare > 0 and on_bare >= _MATES_HOLD * bare
    for region in regions:
        cells = set(region.covered)
        if mates:
            exempt, cut, footprint = under[id(region)]
            cutters += [cut[c] for c in sorted(cut)]
            if held:
                cells &= footprint
        else:
            exempt = _islands(region, cells, classifier)
        cells -= exempt
        for c in cells:
            holders = region.covered[c]
            standing.update([h for h in holders if h not in enclosing] or holders)
        cells -= _edge_band(cells)
        counted_area += len(cells) * region.cell
        counted += [region.point(*c) for c in sorted(cells)]
    if counted_area < threshold - _EPS:
        return []
    # The grid decides; the share the message gives is measured exactly: the material in a thin slab
    # just over each piece of the outline, as an area.
    exact = [_standing_area(shape, u, v, n, r.lo, r.hi, w0, port, mine.solids) for r in regions]
    share = covered_area
    if all(x is not None for x in exact):
        share = sum(exact)
    outline_area = sum(area(f) for f in faces) + share
    if held:  # only what stands under the mates is named: the share is of those features alone (round 2)
        named = [box for key, box in others if key in standing]
        within = [_standing_area(shape, u, v, n, r.lo, r.hi, w0, port, mine.solids, within=named) for r in regions]
        if named and all(x is not None for x in within):
            share = sum(within)
    pct = 100 * share / outline_area
    order = {id(f): k for k, f in enumerate(node.part.features)}
    keys = sorted(standing, key=lambda key: (order.get(id(key[0]), -1), -1 if key[1] is None else key[1]))
    names = list(dict.fromkeys(_name_of(key) for key in keys))
    flags = {port} | {key[0] if key[1] is None else FeatureInstance(key[0], key[1]) for key in keys}
    face = relative_name(node.part, port.ref)
    opposite = _opposite_role(node, tag, n)
    where = f" ({opposite})" if opposite else ""
    one = len(names) == 1
    if cutters:
        joined = f"{cutters[0].part.path}, joined here, cuts through {'it' if one else 'them'}"
    elif mates:  # the joined parts clear it: never say they cut (final review B3)
        mated = _listed(list(dict.fromkeys(m.part.path for m in mates)))
        joined = (f"{mated}, joined here, {'clears' if len(mates) == 1 else 'clear'} {'it' if one else 'them'}, "
                  f"but a part seated on the rest of the face would cut through {'it' if one else 'them'}")
    else:
        joined = f"a part joined here would cut through {'it' if one else 'them'}"
    message = (f"{port} is on {face}, but {_listed(names)} {'stands' if one else 'stand'} on {pct:.1f}% of it: "
               f"{joined}; put the port on the face nothing stands on{where}, or move what stands there to the "
               f"other side")
    location = tuple(sum(c) / len(counted) for c in zip(*counted))
    return [Diagnostic(WARNING, "port-obstructed", str(port), message, source=port._source,
                       measured=Quantity(counted_area, "area"), expected=Bound("<", Quantity(threshold, "area")),
                       location=location, flags=frozenset(flags))]


class _OwnOutline:
    """The port feature's own tools, which bound the face it made: a sample
    point of the outline counts only if it lies on that face's footprint,
    within a tool (a round pocket's floor is its circle, not the square
    box round it). A tool kept as a solid (`ToolBox.solid`: a circle, a
    hexagon, a slot, a revolve) holds a point when the point offset
    either way along the face's normal is inside it (a cut's tool lies
    over its floor, an add's under its end); a box-shaped tool holds what
    its box holds. No tools: every point."""

    def __init__(self, boxes):
        self.boxes = list(boxes)
        self.solids = [box.solid for box in self.boxes if getattr(box, "solid", None) is not None]
        self._classifiers: dict = {}

    def holds(self, region: "_Region", p: Vec) -> bool:
        if not self.boxes or not self.solids:
            return True
        for box in self.boxes:
            solid = getattr(box, "solid", None)
            if solid is None:
                if _inside_box(p, box):
                    return True
                continue
            if not _inside_box(p, box, 1e-3):
                continue
            c = self._classifiers.get(id(solid)) or self._classifiers.setdefault(id(solid), _Classifier(solid))
            if c.inside(region.side(p, 1)) or c.inside(region.side(p, -1)):
                return True
        return False


_SLAB = 1e-2  # mm: the slab over a port face whose material, divided by this, is the area standing on it


def _standing_area(shape, u: Vec, v: Vec, n: Vec, lo, hi, w0: float, feature, solids=(),
                   within=None) -> float | None:
    """The area of `shape`'s material standing on the rectangle `lo`..`hi`
    (in (u, v)) of the plane n.p = w0: its volume within a `_SLAB`-thick
    slab just over the plane, over the slab's thickness (exact for walls
    square to the plane). With the port feature's tool `solids`, only what
    stands within them counts (the face's own outline, as the grid clips
    it): each solid as it lies (a cut's tool, over its floor) or moved
    `_SLAB` along n (an add's tool, under its end), whichever holds more.
    With `within` (tool boxes, `(xmin, ymin, zmin, xmax, ymax, zmax)`),
    only the material inside their union counts (the named features').
    None if the boolean fails (the grid's figure stands)."""
    origin = tuple(lo[0] * a + lo[1] * b + w0 * c for a, b, c in zip(u, v, n))
    try:
        slab = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*origin), gp_Dir(*n), gp_Dir(*u)), hi[0] - lo[0], hi[1] - lo[1],
                                   _SLAB).Shape()
        if within:
            clip = None
            for box in within:
                solid = BRepPrimAPI_MakeBox(gp_Pnt(*box[:3]), gp_Pnt(*box[3:])).Shape()
                clip = solid if clip is None else _done(nd_fuse(clip, solid), feature, "overlap")
            slab = _done(nd_common(slab, clip), feature, "overlap")
        if not solids:
            return _overlap(shape, slab, feature) / _SLAB
        with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
            common = _done(nd_common(shape, slab), feature, "overlap")
        if not faces_of(common):
            return 0.0
        up = gp_Trsf()
        up.SetTranslation(gp_Vec(*(_SLAB * c for c in n)))
        total = 0.0
        for solid in solids:
            total += max(_overlap(common, solid, feature), _overlap(common, solid.Moved(TopLoc_Location(up)), feature))
        return total / _SLAB
    except Exception:  # measuring only: the grid's figure stands
        return None


def _overlap(a, b, feature) -> float:
    """vol(a ∩ b) of two placed bodies."""
    with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
        common = _done(nd_common(a, b), feature, "overlap")
        return volume_props(common).Mass() if faces_of(common) else 0.0


def _opposite_role(node: Built, tag: Tag, n: Vec) -> str | None:
    """The role of the port's feature facing the other way (`shelf.start`
    for `shelf.end`), by the normals it recorded, or None."""
    roles = node.roles.get((tag.feature, tag.index), {})
    for (role, key), normal in roles.items():
        if isinstance(normal, tuple) and len(normal) == 3 and _dot(_unit(normal), n) < -1 + 1e-9:
            name = role if key is None else f"{role}[{key}]"
            prefix = tag.feature.name if tag.index is None else f"{tag.feature.name}[{tag.index}]"
            return f"{prefix}.{name}"
    return None


def _angle_deg(a: Vec, b: Vec) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, _dot(a, b)))))


def _shown(v: Vec) -> str:
    """A direction in a message, in brackets: `(-z)` for an axis, else its
    components to two decimals: `(0, 0.19, -0.98)`."""
    name = direction_name(v)
    if not name.startswith("("):
        return f"({name})"
    return "(" + ", ".join(f"{round(c, 2) + 0.0:g}" for c in v) + ")"


def _as_load(v: Vec) -> str:
    """How a message spells `load=` for a direction: `"+z"` or a tuple."""
    name = direction_name(v)
    return f'"{name}"' if not name.startswith("(") else _shown(v)


def _local_frame(built: Built, node: Built, port: Port) -> tuple[Vec, Vec] | None:
    """`(origin, n)` of datum or frame port `port`'s frame in `node`'s own
    axes (the body as modelled), or None when the frame cannot be found."""
    origin = port
    while origin.via is not None:
        origin = origin.via
    try:
        frame = port_frame(built, origin).frame
    except AicadError:
        return None
    o, n = frame.origin, _unit(frame.n)
    if node.placement is not None:
        back = node.placement.Inverted()
        p = gp_Pnt(*o).Transformed(back)
        w = gp_Vec(*n).Transformed(back)
        o, n = (p.X(), p.Y(), p.Z()), _unit((w.X(), w.Y(), w.Z()))
    return o, n


def _datum_faces(built: Built, node: Built, port: Port) -> tuple[list, Vec | None] | None:
    """The planar faces of `node`'s body as modelled that lie in the plane
    of datum or frame port `port` (round 2 revisions: a lid's seat on a
    datum is read by the plate's top round its lip), and their common
    outward normal (None when they face both ways); None when none lies
    there or the frame cannot be found."""
    local = _local_frame(built, node, port)
    if local is None:
        return None
    o, n = local
    faces, normals = [], set()
    for face in faces_of(node.local_body.shape):
        if not is_planar(face):
            continue
        m = _unit(plane_normal(face))
        if abs(_dot(m, n)) < 1 - 1e-9 or abs(_dot(tuple(c - q for c, q in zip(centroid(face), o)), n)) > 1e-6:
            continue
        faces.append(face)
        normals.add(1 if _dot(m, n) > 0 else -1)
    if not faces:
        return None
    return faces, (tuple(c * next(iter(normals)) for c in n) if len(normals) == 1 else None)


def _loaded(node: Built, port: Port, load: Vec, profile: Profile, given=None, lies_on=None,
            frame=None) -> list[Diagnostic]:
    """`load-on-brace` and `load-across-layers` on a loaded port whose face
    or frame is on `node`'s body, `load` in that body's axes. Every face of
    the port is read: faces facing different ways are a `load-on-brace` of
    their own (the load cannot press square into them all). `given` is
    (the part, the load in its axes) when a forwarding port gave the load
    in its assembly's axes: messages name both, and the fix's `load=` is
    in the assembly's axes. `lies_on` is a datum or frame port's `(faces,
    normal)` (`_datum_faces`) and `frame` its frame's `(origin, n)` in the
    body's axes (`_local_frame`): `load-on-brace` reads the faces lying in
    its plane by their outward normal (both ways: faces facing different
    ways), or, with none there, the frame's n as the face's outward normal
    (final review B2: an arm's underside given as a frame); `load-across-
    layers` reads the faces only. A curved face is not read."""
    faces, normals = [], []
    if port.kind == "face":
        _tag, faces = _port_faces(node, port.ref)
        faces = [f for f in faces if is_planar(f)]
        for face in faces:
            m = _unit(plane_normal(face))
            if not any(_dot(m, k) > 1 - 1e-9 for k in normals):
                normals.append(m)
    elif lies_on is not None:
        faces = list(lies_on[0])
        n0 = lies_on[1]
        if n0 is not None:
            normals = [n0]
        elif frame is not None:
            normals = [frame[1], tuple(-c + 0.0 for c in frame[1])]
    elif frame is not None:
        normals = [frame[1]]
    diags = []
    shown = _shown(load)
    back, axes = tuple(-c + 0.0 for c in load), ""
    if given is not None and any(abs(a - b) > 1e-9 for a, b in zip(given[1], load)):
        axes = f" in {node.part.path}'s axes"
        shown = f"({_shown(given[1])[1:-1]} in {given[0].path}'s axes, {shown[1:-1]} in {node.part.path}'s)"
        back = tuple(-c + 0.0 for c in given[1])
    n = normals[0] if len(normals) == 1 else None
    message = None
    note = ""
    if given is not None and given[2] is not None and _angle_deg(load, _unit(given[2])) > 10.0:
        note = (f"; {node.part.path} is mounted so its declared load {_shown(given[2])} is not {given[0].path}'s: "
                f"the load given there is {_shown(load)} in {node.part.path}'s axes, "
                f"{_angle_deg(load, _unit(given[2])):.0f}deg from it")
    if len(normals) > 1:
        theta = max(_angle_deg(load, tuple(-c for c in m)) for m in normals)
        listed = _listed([direction_name(m) if not direction_name(m).startswith("(") else _shown(m) for m in normals])
        message = (f"{port}'s faces face different ways (normals {listed}): its load {shown} cannot press square "
                   f"into them all; put a loaded port on one flat face, square to its load")
    elif n is not None:
        theta = _angle_deg(load, tuple(-c for c in n))
        if theta > _PULLS_OFF:
            message = (f"{port}'s load {shown} pulls the mating part off its face (normal {_shown(n)[1:-1]}{axes}): it "
                       f"would hang from the fixings, with the brace above it; a bracket carries its load on a face "
                       f"the load presses into, with the brace below; if the part is modelled upside down, give "
                       f"the load in its own axes (load={_as_load(back)})")
        elif _SLOPE[0] < theta < _SLOPE[1]:
            message = (f"{port}'s load {shown} bears on a face sloped {theta:.0f}deg to it (normal "
                       f"{_shown(n)[1:-1]}{axes}): the mating part would slide down it, as on a brace's diagonal; "
                       f"carry it on a face square to the load (within {_SLOPE[0]:.0f}deg), with the brace below")
    if message is not None:
        message += note
        where = centroid(faces[0]) if faces else frame[0] if frame is not None else None
        diags.append(Diagnostic(WARNING, "load-on-brace", str(port), message, source=port._source,
                                measured=Quantity(theta, "angle"), location=where, flags=frozenset({port})))
    if process_of(node.part, profile).value in IMPLEMENTED["load-across-layers"]:
        if port.kind != "face" and lies_on is not None:
            diags += _across_layers(node, port, load, *lies_on, profile)
        else:
            diags += _across_layers(node, port, load, faces, n, profile)
    return diags


def _across_layers(node: Built, port: Port, load: Vec, faces: list, n: Vec | None, profile: Profile):
    """`load-across-layers`: the load within 45deg of the print direction,
    unless it presses toward the bed and, under at least 90% of a grid of
    points on the port's faces (`_column_share`), the part's material
    reaches down to its lowest level along the print direction. A
    datum or frame port is read by the faces lying in its plane
    (`_datum_faces`); with none, it has no column to show. The print
    direction is the part's own (L1: `print_direction_of`)."""
    d = _unit(print_direction_of(node.part, profile).value)
    along = _dot(load, d)
    if abs(along) < math.cos(math.radians(_ACROSS)) - 1e-12:
        return []
    share = None
    if along < 0 and n is not None:
        share = _column_share(node.local_body.shape, faces, n, d)
        if share is not None and share >= _COLUMN_SHARE:
            return []
    across = min(((0, 1, 0), (1, 0, 0), (0, 0, 1)), key=lambda axis: abs(_dot(load, axis)))
    message = (f"{port}'s load {_shown(load)} runs within {_ACROSS:.0f}deg of the print direction "
               f"({direction_name(d)}): it pulls the layers apart; print the part on its side: give class "
               f"{type(node.part).__name__} print_direction = {across} (an axis across the load, in its own axes), "
               f"or [fdm] print_direction for every part")
    if share is not None:
        message += (f"; {share * 100:.0f}% of its face has material under it down to the bed ("
                    f"{_COLUMN_SHARE * 100:.0f}% would be a column in compression)")
    location = centroid(faces[0]) if faces else None
    return [Diagnostic(WARNING, "load-across-layers", str(port), message, source=port._source,
                       measured=Quantity(_angle_deg(tuple(-c for c in load) if along < 0 else load, d), "angle"),
                       expected=Bound(">", Quantity(_ACROSS, "angle")), location=location, flags=frozenset({port}))]


def _on_faces(faces: list, n: Vec) -> list:
    """Points on `faces` (planar, in one plane square to `n`): cell centres
    of a 9 x 9 grid over their rectangle in `_basis(n)`, those inside a face
    (each face's own outline, holes left out), the grid refined (18, 36, ...
    up to 144 a side) until at least 81 lie on the faces, so a ring rim or a
    thin annulus is sampled on itself, not over its hole (round 2
    revisions)."""
    u, v = _basis(n)
    loc = _to_local(n, u)
    lo, hi = [math.inf, math.inf], [-math.inf, -math.inf]
    for face in faces:
        x0, y0, _z0, x1, y1, _z1 = _tight_bounds(face, loc)
        lo, hi = [min(lo[0], x0), min(lo[1], y0)], [max(hi[0], x1), max(hi[1], y1)]
    w0 = _dot(centroid(faces[0]), n)
    planes = [(BRepAdaptor_Surface(face).Plane(), IntTools_FClass2d(face, _EPS)) for face in faces]
    points: list = []
    grid = _COLUMN_GRID
    while True:
        points = []
        for i in range(grid):
            for j in range(grid):
                a = lo[0] + (i + 0.5) * (hi[0] - lo[0]) / grid
                b = lo[1] + (j + 0.5) * (hi[1] - lo[1]) / grid
                p = tuple(a * x + b * y + w0 * z for x, y, z in zip(u, v, n))
                for plane, inside in planes:
                    pu, pv = ElSLib.Parameters_s(plane, gp_Pnt(*p))
                    if inside.Perform(gp_Pnt2d(pu, pv)) == TopAbs_IN:
                        points.append(p)
                        break
        if len(points) >= _COLUMN_GRID ** 2 or grid >= _COLUMN_GRID_MAX:
            return points
        grid *= 2


def _column_share(shape, faces: list, n: Vec, d: Vec) -> float | None:
    """The share of the points on `faces` (`_on_faces`; those with material
    just under the face and none just over it) under which the body's
    material, along -`d`, ends at its lowest level along `d` (the bed) with
    every air gap on the way bridged. A gap is bridged when, both ways along
    u or both ways along v (`_basis(d)`), the layer over it is held: just
    under the gap's ceiling (`_HOLD` below it) a horizontal ray meets
    material, the same ray just over the gap's floor meets material too
    (the side stands on the floor: what hangs from the ceiling, a jaw pad
    or an arm's underside sloping to its tip, does not), and just over the
    ceiling (`_HOLD` above) the ray crosses no air on
    the way there without material straight above that air (the ceiling
    goes on to the wall: a sloped ceiling, an arch or a pointed vent's top,
    may rise over the ray; open sky past an arm's end may not): the wall
    beside a slot or vent carries the layer that spans it (a rim over a case's vents, round 2 revisions; a shelf between
    two sides). A gap open to one side is not: a C's or clamp's mouth under
    its arm, even with a foot or a lip below it, and material that stands
    beyond the ceiling's end (a fin past an arm's tip) holds nothing (final
    review B1, bounded in round 2). None: no point is on the face."""
    floor = _tight_bounds(shape, _to_local(d, _basis(d)[0]))[2]
    u, v = _basis(d)
    classifier = _Classifier(shape)
    hits = IntCurvesFace_ShapeIntersector()
    hits.Load(shape, _EPS)
    side = IntCurvesFace_ShapeIntersector()
    side.Load(shape, _EPS)

    def crossings(p: Vec, e: Vec) -> list[float]:
        side.Perform(gp_Lin(gp_Pnt(*p), gp_Dir(*e)), 0.0, 1e7)
        return sorted(side.WParameter(k) for k in range(1, side.NbPnt() + 1))

    def held(top: Vec, e: Vec, low: Vec) -> bool:
        # top: a point on the gap's ceiling. Just under it, the ray along e meets the material beside the gap
        # at `reach`; just over it, the ceiling's own material must carry the layer that far: every stretch of
        # air the ray crosses on the way has material straight above it (an arch's or a pointed vent's sloped
        # ceiling rising over the ray), never open sky (past an arm's end, before a fin or a lip beyond it)
        under = tuple(c - _HOLD * x for c, x in zip(top, d))
        over = tuple(c + _HOLD * x for c, x in zip(top, d))
        # and the side stands on the gap's floor: the same ray just over the floor meets material too, which
        # a slot's wall, an arch's jamb or a hole's side does, and what hangs from the ceiling (a jaw pad, an
        # arm's underside sloping down to its tip) never does (round 3 of the final review)
        if not crossings(tuple(c + _HOLD * x for c, x in zip(low, d)), e):
            return False
        found = crossings(under, e)
        if not found:
            return False
        reach = found[0]
        ts = crossings(over, e)  # from inside the ceiling: exit, entry, exit, ...
        for a, b in zip(ts[0::2], ts[1::2] + [math.inf]):
            if a >= reach:
                break
            mid = (a + min(b, reach)) / 2
            if _first_hit(side, tuple(c + mid * x for c, x in zip(over, e)), d) == math.inf:
                return False
        return True

    def bridged(top: Vec, low: Vec) -> bool:
        return any(held(top, e, low) and held(top, tuple(-c for c in e), low) for e in (u, v))

    on, columns = 0, 0
    for p in _on_faces(faces, n):
        start = tuple(c - _SIDE * e for c, e in zip(p, n))
        if not classifier.inside(start) or classifier.inside(tuple(c + _SIDE * e for c, e in zip(p, n))):
            continue
        on += 1
        need = _dot(start, d) - floor
        hits.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*(-c for c in d))), 0.0, need + 1.0)
        ts = sorted(hits.WParameter(k) for k in range(1, hits.NbPnt() + 1))
        # the last crossing straight down is where the material under the point ends: it must be the bed
        if not ts or ts[-1] < need - 1e-6:
            continue
        # from inside the material the crossings alternate exit, entry, ...: each gap runs from its ceiling
        # (ts[0], ts[2], ...) down to its floor (ts[1], ts[3], ...)
        if all(bridged(tuple(c - a * e for c, e in zip(start, d)), tuple(c - b * e for c, e in zip(start, d)))
               for a, b in zip(ts[0::2], ts[1::2])):
            columns += 1
    return None if on == 0 else columns / on


# --- load-unsupported (M2d Task 6, round 2 revisions) ------------------------------------------------------

_BEARS_MIN = 1.0  # mm²: another part's material over less of a loaded face than this does not bear on it
_OUTSIDE = 1e-3  # mm: a face this close to the assembly's outer extent along its normal is at the outside
_PAYLOAD = math.cos(math.radians(45.0))  # a load pressing down within 45deg into a face up within 45deg


def _unsupported_loads(built: Built) -> list[Diagnostic]:
    """`load-unsupported` on each loaded face port of a part inside an
    assembly (the root is an assembly; a single part's loads are all the
    world's): it warns when no other part bears on the port's faces (their
    material in a `_SLAB` slab over them under `_BEARS_MIN`), the load is no
    payload (pressing down into a face that faces up: jars, toys, a lid sat
    on, which the model does not hold), and either the face lies inside the
    assembly's outer extent along its normal, where no floor or wall reaches
    it (storage_box-1's raised bottom loaded "up"), or it lies at the
    outside but its load points down on a face that does not face up (round
    1's cleat face loaded "down" against the wall: a floor or wall holds a
    part up, never down). A payload nothing bears on warns when a part meant
    to rest on it stands clear (`_clear_payload`). The assembly's +z is up.
    Path and source are the port's; its flags the port; `measured` how far
    inside the face lies, or the payload's gap."""
    if built.part.kind != "assembly":
        return []
    leaves = [n for n in _walk(built) if n.part.kind == "part" and n.body is not None]
    if not leaves:
        return []
    diags = []
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        for port in node.part.ports.values():
            if port.load is None or port.kind != "face" or not (port.via is None or port.own_load):
                continue
            face_node = _face_node(built, port)
            if face_node is None or face_node.body is None or face_node.part.kind == "tool":
                continue
            found = _unsupported(built, node, face_node, port, leaves)
            if found is not None:
                diags.append(found)
    return diags


def _unsupported(built: Built, node: Built, face_node: Built, port: Port, leaves: list[Built]) -> Diagnostic | None:
    origin = port
    while origin.via is not None:
        origin = origin.via
    try:
        faces = [key.face for key in built.faces(origin.ref)]
    except AicadError:
        return None
    faces = [f for f in faces if is_planar(f)]
    if not faces:
        return None
    n = _unit(plane_normal(faces[0]))
    if any(_dot(_unit(plane_normal(f)), n) < 1 - 1e-9 for f in faces[1:]):
        return None  # faces facing different ways: load-on-brace's
    load = _unit(_world_vec(node, _unit(port.load)))
    others = [leaf for leaf in leaves if leaf is not face_node]
    if _bearing_area(faces, n, others, port) >= _BEARS_MIN:
        return None
    w = _dot(centroid(faces[0]), n)
    local = _to_local(n, _basis(n)[0])
    if load[2] <= -_PAYLOAD and n[2] >= _PAYLOAD:
        # a payload (jars, toys, a lid sat on) the model need not hold; unless a part meant to rest on it stands
        # clear (round 3's scorer: a bracket arm lowered 10mm under its shelf)
        return _clear_payload(built, port, face_node, faces, n, w, local, others)
    extent = max(_tight_bounds(leaf.body.shape, local)[5] for leaf in leaves)
    inside = extent - w
    root = built.part.path
    direction = direction_name(n) if not direction_name(n).startswith("(") else _shown(n)[1:-1]
    head = f"nothing bears on {port}: no part of {root} touches its face, and "
    tail = ("state the load where the parts touch (a box stands on its walls' bottom edges, a cabinet hangs on its "
            "cleat's bevel), or move the port to the face that bears")
    if inside > _OUTSIDE:
        message = (f"{head}it lies {_mm_text(inside)} inside {root}'s outer face along {direction} (where a floor or "
                   f"wall would be), so nothing outside reaches it either; {tail}")
        measured = Quantity(inside, "length")
    elif load[2] < -1e-9:
        message = (f"{head}its load {_shown(load)} points down on a face at {root}'s outside (normal {direction}): "
                   f"a floor or wall holds a part up, it does not press it down; {tail}")
        measured = None
    else:
        return None
    return Diagnostic(WARNING, "load-unsupported", str(port), message, source=port._source, measured=measured,
                      location=centroid(faces[0]), flags=frozenset({port}))


_PAYLOAD_TAIL = ("bring them into contact (check the heights they are placed at), or move the port to the face that "
                 "bears")


def _clear_payload(built: Built, port: Port, face_node: Built, faces: list, n: Vec, w: float, local,
                   others: list[Built]) -> Diagnostic | None:
    """`load-unsupported` on a payload face port nothing bears on, when a
    part meant to rest on it stands clear of it: a part jointed or placed on
    the port (measured: the gap to its lowest point along `n`), or else
    another part's loaded face facing it (normals opposite), over its faces
    by a gap under the payload part's own extent along `n` (a support
    lowered by part of itself, not a shelf a storey down), overlapping them
    by `_BEARS_MIN` or more seen along `n`, with no other part's material
    in between: the nearest such face (measured: its gap)."""
    found: tuple[float, str] | None = None
    for mate in _mates(built, port):
        for leaf in _leaves(mate):
            if leaf is face_node:
                continue
            gap = _tight_bounds(leaf.body.shape, local)[2] - w
            if gap > _OUTSIDE and (found is None or gap < found[0]):
                found = (gap, f"{leaf.part.path} is jointed to it but stands {_mm_text(gap)} clear of its face")
    if found is None:
        found = _facing_load(built, port, face_node, faces, n, w, local, others)
    if found is None:
        return None
    gap, why = found
    message = f"nothing bears on {port}: {why}; {_PAYLOAD_TAIL}"
    return Diagnostic(WARNING, "load-unsupported", str(port), message, source=port._source,
                      measured=Quantity(gap, "length"), location=centroid(faces[0]), flags=frozenset({port}))


def _facing_load(built: Built, port: Port, face_node: Built, faces: list, n: Vec, w: float, local,
                 others: list[Built]) -> tuple[float, str] | None:
    """The nearest other part's loaded face over the payload `faces` that
    is meant to rest on them (`_clear_payload`), as (gap, why), or None."""
    lo, hi = _tight_bounds(face_node.body.shape, local)[2::3]
    reach = hi - lo
    best: tuple[float, str] | None = None
    for loaded, leaf, qfaces in _loaded_faces(built):
        if leaf is face_node or not all(_dot(_unit(plane_normal(f)), n) < -1 + 1e-6 for f in qfaces):
            continue
        gap = min(_dot(centroid(f), n) for f in qfaces) - w
        if not _OUTSIDE < gap < reach or (best is not None and gap >= best[0]):
            continue
        between = _between(faces, qfaces, n, gap, port)
        if between is None or volume_props(between).Mass() < _BEARS_MIN * gap:
            continue  # they do not overlap seen along n
        if any(_overlap(o.body.shape, between, port) > _BEARS_MIN * _SLAB for o in others if o is not leaf):
            continue  # something stands between them: it is not meant to rest here
        best = (gap, f"{loaded}, loaded against it, is meant to rest on it but stands {_mm_text(gap)} clear of its "
                     "face")
    return best


def _between(faces: list, qfaces: list, n: Vec, gap: float, feature):
    """The solid between `faces` (facing `n`) and `qfaces` (facing them,
    `gap` along `n`), where they overlap seen along `n`; None if empty."""
    up, down = gp_Vec(*(gap * c for c in n)), gp_Vec(*(-gap * c for c in n))
    out = None
    for face in faces:
        rise = BRepPrimAPI_MakePrism(face, up).Shape()
        for qface in qfaces:
            fall = BRepPrimAPI_MakePrism(qface, down).Shape()
            with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
                common = _done(nd_common(rise, fall), feature, "overlap")
            if not faces_of(common):
                continue
            if out is None:
                out = common
            else:
                with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
                    out = _done(nd_fuse(out, common), feature, "overlap")
    return out


def _loaded_faces(built: Built) -> list[tuple[Port, Built, list]]:
    """Every loaded port in the tree whose faces can be found, once each
    (a forwarded port by the port it re-exposes, unless it gives a load of
    its own): (the port, the part whose body its faces are on, those faces
    placed and planar). A face port gives its faces; a datum or frame port
    the faces of its part lying in its plane (`_datum_faces`)."""
    out, seen = [], set()
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        for port in node.part.ports.values():
            if port.load is None or (port.via is not None and not port.own_load):
                continue
            origin = port
            while origin.via is not None:
                origin = origin.via
            leaf = _face_node(built, port)
            if leaf is None or leaf.body is None or leaf.part.kind == "tool" or (id(port), id(origin)) in seen:
                continue
            seen.add((id(port), id(origin)))
            if port.kind == "face":
                try:
                    faces = [key.face for key in built.faces(origin.ref)]
                except AicadError:
                    continue
            else:
                lies = _datum_faces(built, leaf, port)
                if lies is None:
                    continue
                where = None if leaf.placement is None else TopLoc_Location(leaf.placement)
                faces = [f if where is None else TopoDS.Face(f.Moved(where)) for f in lies[0]]
            faces = [f for f in faces if is_planar(f)]
            if faces:
                out.append((port, leaf, faces))
    return out


# --- load-unstated (M2d, after the proof loop) -------------------------------------------------------------


def _unstated_loads(built: Built) -> list[Diagnostic]:
    """`load-unstated` on each joint, anywhere in the tree, with a hardware
    hole-pattern port at an end (round 3's enclosure-2: a board on its
    standoffs), when neither part (the bodies the two ends' faces are on)
    states a load on a face that touches the other: a loaded port
    (`_loaded_faces`) with any of its faces borne on by the other part's
    material, `_BEARS_MIN` or more in a `_SLAB` slab over it. Path the
    anchor's port; source the joint's line; flags both ends, so an allow on
    either covers it."""
    diags, loaded = [], None
    for node in _walk(built):
        for j in node.part.joints:
            ends = (j.anchor, j.moving)
            if not all(isinstance(e, Port) for e in ends):
                continue
            if not any(e.kind == "pattern" and e.hardware is not None for e in ends):
                continue
            a, b = (_face_node(built, e) for e in ends)
            if a is None or b is None or a is b:
                continue
            if any(x.body is None or x.part.kind == "tool" for x in (a, b)):
                continue
            if loaded is None:
                loaded = _loaded_faces(built)
            if any(_touches(faces, b if leaf is a else a, port)
                   for port, leaf, faces in loaded if leaf is a or leaf is b):
                continue
            diags.append(_unstated(node, j, a, b))
    return diags


def _touches(faces: list, other: Built, feature) -> bool:
    """Whether `other`'s material bears on any of `faces`, each read along
    its own outward normal."""
    return any(_bearing_area([f], _unit(plane_normal(f)), [other], feature) >= _BEARS_MIN for f in faces)


def _unstated(node: Built, j, a: Built, b: Built) -> Diagnostic:
    prefix = f"{node.part.path}."

    def rel(text: str) -> str:
        return text[len(prefix):] if text.startswith(prefix) else text

    carrier, carried = rel(a.part.path), rel(b.part.path)
    message = (f"{rel(str(j.anchor))} carries {carried} through a hole pattern, but no load is stated where they "
               f"touch; give the face of {carried} that rests on {carrier} a load into it (a board's underside "
               f"load=\"up\"), or the face of {carrier} it rests on (standoff tops load=\"down\")")
    return Diagnostic(WARNING, "load-unstated", str(j.anchor), message, source=getattr(j, "_source", None),
                      flags=frozenset({j.anchor, j.moving}))


def _mm_text(value: float) -> str:
    return f"{round(value, 2) + 0.0:g}mm"


def _bearing_area(faces: list, n: Vec, others: list[Built], feature) -> float:
    """The area of the other parts' material standing in a `_SLAB` slab over
    `faces` (placed), along `n`: what bears on them."""
    total = 0.0
    shift = gp_Vec(*(_SLAB * c for c in n))
    for face in faces:
        slab = BRepPrimAPI_MakePrism(face, shift).Shape()
        box = Bnd_Box()
        BRepBndLib.Add_s(slab, box)
        for leaf in others:
            near = Bnd_Box()
            BRepBndLib.Add_s(leaf.body.shape, near)
            if box.IsOut(near):
                continue
            try:
                total += _overlap(leaf.body.shape, slab, feature) / _SLAB
            except AicadError:
                continue
    return total


# --- opening-too-small (M2d Task 3) -------------------------------------------------------------------


def _openings(built: Built, profile: Profile) -> list[Diagnostic]:
    """`opening-too-small` for every placed `Tool` with an `approach`, in
    each assembly of the tree, in tree order."""
    diags = []
    for node in _walk(built):
        for child in node.children.values():
            if child.part.kind == "tool" and child.body is not None and approach_of(child.part) is not None:
                diags += _opening(node, child, profile)
    return diags


def _hosts(assembly: Part, tool: Part) -> set[int]:
    """The parts (by id) the tool is seated on: the owners of the ports it
    is jointed to or placed on, and of the ports those forward."""
    ports = []
    for j in assembly.joints:
        ends = (j.anchor, j.moving)
        for mine, other in (ends, ends[::-1]):
            if isinstance(mine, Port) and mine.owner is tool and isinstance(other, Port):
                ports.append(other)
    placement = tool.__dict__.get("_placement")
    if placement is not None and isinstance(placement.ref, Port):
        ports.append(placement.ref)
    out = set()
    for port in ports:
        while port is not None:
            owner = port.owner
            while owner is not None and owner is not assembly:  # its part and each part holding it
                out.add(id(owner))
                owner = owner.owner
            port = port.via
    return out


def _opening(asm: Built, tool: Built, profile: Profile) -> list[Diagnostic]:
    """The tool's placed body swept out along its approach (in the world)
    by the assembly's diagonal, against every other part's placed body
    (after cuts) but its host's: each overlap over max(1e-3mm³, the boolean
    noise floor) names the part hit and where along the approach, from the
    tool's seat (its origin), the overlap starts and ends."""
    part = tool.part
    a = approach_of(part)
    if tool.placement is not None:
        vec = gp_Vec(*a).Transformed(tool.placement)
        a = (vec.X(), vec.Y(), vec.Z())
    a = _unit(a)
    seat = tool.to_world((0.0, 0.0, 0.0))
    hosts = _hosts(asm.part, part)
    bodies = [node for node in _walk(asm) if node is not asm and node.body is not None]
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for node in bodies:
        b = _tight_bounds(node.body.shape)
        lo, hi = [min(x, y) for x, y in zip(lo, b[:3])], [max(x, y) for x, y in zip(hi, b[3:])]
    reach = math.dist(lo, hi)
    others = [node for node in bodies if node.part.kind != "tool" and id(node.part) not in hosts]
    if not others or reach <= 0:
        return []
    shape = tool.body.shape
    floor = max(_OPENING_MIN, _noise(volume_props(shape).Mass()))
    loc = _to_local(a, _basis(a)[0])
    seat_w = _dot(seat, a)
    diags, hit = [], set()
    with _kernel_errors(part, f"{part.path}: sweeping the tool along its approach failed"):
        swept = _swept(shape, tuple(c * reach for c in a), part)
        for node in others:
            common = _done(nd_common(swept, node.body.shape), part, "opening")
            if not faces_of(common) or volume_props(common).Mass() <= floor:
                continue
            b = _tight_bounds(common, loc)
            diags.append(_opening_diag(asm.part, part, node.part, a, b[2] - seat_w, b[5] - seat_w))
            hit.add(id(node))
        diags += _overmold_inside(asm, tool, loc, seat_w, hit, profile)
    return diags


def _overmold_inside(asm: Built, tool: Built, loc, seat_w: float, hit: set, profile: Profile) -> list[Diagnostic]:
    """For a connector's plug that cuts a part (`Cut(..., by=plug)`) and
    clears it: the part's outer face, along the approach from the seat, is
    where the plug's body leaves the part's material as modelled (before
    the cut). Deeper than the tip's insertion length, the overmold must
    enter the wall; the opening fits this plug's overmold, but cables'
    overmolds vary, so it warns, naming the size cut and the typical range.

    And the mouth's recess (M2d Task 5 fix round 1): where a cable's
    overmold stops, the outer face or, for a plug that counterbores
    (`counterbore`), the front of its overmold's box, whichever is nearer
    the mouth. Deeper than the connector's `max_recess` (typical: about
    1mm), or than the part's `min_wall` where that is larger (a web thinned
    in front of the socket prints no thinner), it warns: the plug's tip
    enters only what is left of its length."""
    connector = tool.part.params().get("connector")
    if connector is None:
        return []
    tip = connector.tip_length.value
    bore = tool.part.params().get("counterbore")
    bore = 0.0 if bore is None else bore.value
    diags = []
    for cut in asm.part.cuts:
        if not any(t is tool.part for t in cut.tools):
            continue
        target = asm.children.get(cut.target.name)
        if target is None or target.own is None or any(id(n) in hit for n in _walk(target)):
            continue
        shape = target.own.shape
        if target.placement is not None:
            shape = shape.Moved(TopLoc_Location(target.placement))
        common = _done(nd_common(tool.body.shape, shape), tool.part, "opening")
        if not faces_of(common) or volume_props(common).Mass() <= _OPENING_MIN:
            continue
        outer = _tight_bounds(common, loc)[5] - seat_w
        if outer > tip + 1e-6 and bore <= 0:
            diags.append(_overmold_diag(tool.part, target.part, connector, outer))
            continue
        recess = min(outer, tip - bore)
        limit, why = connector.max_recess.value, f"{connector}'s max_recess"
        if getattr(connector, "typical", False):
            why += ", typical"
        if "thin-wall" in PROCESSES[process_of(target.part, profile).value].lints and \
                profile.min_wall.value > limit:
            limit, why = profile.min_wall.value, f"{target.part.path}'s min_wall, the thinnest wall it prints"
        if recess > limit + 1e-6:
            diags.append(_recess_diag(tool.part, target.part, connector, recess, limit, why))
    return diags


def _recess_diag(tool: Part, target: Part, connector, recess: float, limit: float, why: str) -> Diagnostic:
    tip = connector.tip_length.value
    message = (f"{tool.path} ({connector} plug) seats {recess:.2f}mm inside {target.path}'s outer face: the plug's tip "
               f"enters only {max(tip - recess, 0.0):.2f}mm of its {tip:.2f}mm when a cable's overmold stops on the "
               f"wall; the mouth must be within about {limit:.2f}mm of the outside ({why}): thin the wall from "
               f"inside round the socket, or counterbore the outside with the plug "
               f"(Plug(connector={connector}, counterbore={connector}.tip_length))")
    return Diagnostic(WARNING, "opening-too-small", tool.path, message, source=_made_at(tool),
                      measured=Quantity(recess, "length"), expected=Bound("<=", Quantity(limit, "length")),
                      flags=frozenset({tool}))


def _overmold_diag(tool: Part, target: Part, connector, outer: float) -> Diagnostic:
    from aicad.catalog import OVERMOLD_RANGES

    tip = connector.tip_length.value
    c = tool.params().get("clearance")
    c = 0.0 if c is None else c.value
    w, h = connector.overmold_w.value + 2 * c, connector.overmold_h.value + 2 * c
    typical = ", typical" if getattr(connector, "typical", False) else ""
    ranges = OVERMOLD_RANGES.get(connector.name)
    if ranges is not None:
        (w0, w1), (h0, h1) = ranges
        vary = (f"overmolds run about {w0.value:g} to {w1.value:g} x {h0.value:g} to {h1.value:g}mm (typical), so a "
                f"cable's may not pass")
    else:
        vary = "another cable's overmold may not pass"
    message = (f"{tool.path} ({connector} plug) seats {outer:.2f}mm inside {target.path}'s outer face, deeper than "
               f"its {tip:.2f}mm tip ({connector}'s insertion length{typical}): the overmold must enter the wall "
               f"{outer - tip:.2f}mm, through an opening cut for a {w:.2f} x {h:.2f}mm overmold (with {c:g}mm "
               f"clearance), and {vary}; bring the socket within {tip:.2f}mm of the outer face")
    return Diagnostic(WARNING, "opening-too-small", tool.path, message, source=_made_at(tool),
                      measured=Quantity(outer - tip, "length"),
                      expected=Bound("<=", Quantity(0.0, "length")), flags=frozenset({tool}))


def _swept(shape, vec: Vec, feature):
    """`shape` swept along `vec`: the shape with the prism of each face
    that faces along `vec` (where the shape leaves a point it sweeps over,
    it crosses such a face), fused."""
    prisms = []
    for face in faces_of(shape):
        if is_planar(face) and _dot(plane_normal(face), vec) <= _EPS:
            continue
        prism = BRepPrimAPI_MakePrism(face, gp_Vec(*vec))
        prism.Build()
        if prism.IsDone() and volume_props(prism.Shape()).Mass() > _EPS:  # a face along vec sweeps no volume
            prisms.append(prism.Shape())
    if not prisms:
        return shape
    args, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    args.Append(shape)
    for prism in prisms:
        tools.Append(prism)
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(args)
    fuse.SetTools(tools)
    fuse.SetNonDestructive(True)  # OCCT-082
    fuse.Build()
    return _done(fuse, feature, "sweep")


def _opening_diag(assembly: Part, tool: Part, hit: Part, a: Vec, start: float, end: float) -> Diagnostic:
    target = hit
    while target.owner is not None and target.owner is not assembly:
        target = target.owner
    connector = tool.params().get("connector")
    what = f"{connector} plug" if connector is not None else type(tool).__name__
    noun = "plug" if connector is not None else "tool"
    message = (f"{tool.path} ({what}) cannot reach its seat: moving out along {direction_name(a)} it hits {hit.path} "
               f"from {start:.2f}mm to {end:.2f}mm out; cut the opening with the {noun} "
               f"(Cut(self.{target.name}, by=self.{tool.name}))")
    if connector is not None:
        typical = ", typical" if getattr(connector, "typical", False) else ""
        message += (f" and bring the socket within {connector.tip_length} of the outer face ({connector}'s insertion "
                    f"length{typical})")
    return Diagnostic(WARNING, "opening-too-small", tool.path, message, source=_made_at(tool),
                      measured=Quantity(end - start, "length"), flags=frozenset({tool}))


# --- unused-port -------------------------------------------------------------------------


def _shells(shape) -> list:
    """The shells of `shape`, every solid's."""
    out, explorer = [], TopExp_Explorer(shape, TopAbs_SHELL)
    while explorer.More():
        out.append(TopoDS.Shell(explorer.Current()))
        explorer.Next()
    return out


def _internal_voids(built: Built) -> list[Diagnostic]:
    """`internal-void` (final review A2, friction 44): for each part an
    assembly cuts, when its body after the cuts has more shells than its own
    body before them, the cuts left a closed void inside it that no face
    reaches (a screw `Tool` modelled wholly inside a solid slab removes
    material nobody can see, and the part still builds as one solid). Each
    new inner shell is laid on the cut whose removed region holds it (by
    box; else the last cut on the part); one diagnostic per cut, at the
    cut's path and line, flagging the cut (`allow(..., on=self.cut)`),
    measured the voids' volume, located at the first void's centre."""
    diags = []
    for node in _walk(built):
        cuts = getattr(node.part, "cuts", None)
        if not cuts:
            continue
        for name, child in node.children.items():
            mine = [c for c in cuts if c.target.name == name]
            if not mine or child.part.kind == "tool" or child.local_body is None or child.own is None:
                continue
            before, after = child.own.shape, child.local_body.shape
            if len(_shells(after)) <= len(_shells(before)):
                continue
            voids = []
            for solid in solids_of(after):
                outer_shell = BRepClass3d.OuterShell_s(solid)
                voids += [sh for sh in _shells(solid) if not sh.IsSame(outer_shell)]
            old = [_tight_bounds(sh) for sh in _shells(before)]
            found: dict[int, list] = {}
            for shell in voids:
                box = _tight_bounds(shell)
                if any(all(abs(a - b) < 1e-6 for a, b in zip(box, o)) for o in old):
                    continue  # a void the part's own build() made
                owner = mine[-1]
                for cut in mine:
                    region = child.tools.get((cut, None))
                    if region and _box_holds(region[0], box):
                        owner = cut
                        break
                found.setdefault(id(owner), [owner]).append(shell)
            for owner, *shells in found.values():
                props = [volume_props(BRepBuilderAPI_MakeSolid(sh).Solid()) for sh in shells]
                volume = sum(abs(p.Mass()) for p in props)
                c = props[0].CentreOfMass()
                inside = _void_tools(node, child, owner, shells)
                one = len(inside) == 1
                message = (f"{owner.path} leaves a closed void of {round(volume, 3) + 0.0:g}mm³ inside "
                           f"{child.part.path}: {_listed(inside)} {'lies' if one else 'lie'} wholly inside it, so "
                           f"nothing reaches the space {'it' if one else 'they'} removed and the part still builds "
                           f"as one solid (a screw or pin modelled inside a solid part); make the tool reach a face "
                           f"(a hole from the outside), or allow it when the void is meant (a sealed cavity)")
                diags.append(Diagnostic(WARNING, "internal-void", owner.path, message,
                                        source=getattr(owner, "_source", None), measured=Quantity(volume, "volume"),
                                        location=child.to_world((c.X(), c.Y(), c.Z())),
                                        flags=frozenset({owner})))
    return diags


def _void_tools(node: Built, target: Built, cut, shells: list) -> list[str]:
    """The paths of `cut`'s tools whose placed body's box holds one of the
    void `shells` (in `target`'s own frame), in the cut's order: the tool
    that made the void, not every tool of a multi-tool cut (round 2 of the
    final review). All of them when none can be read (a meeting's region)."""
    loc = None if target.placement is None else TopLoc_Location(target.placement)
    boxes = [_tight_bounds(sh, loc) for sh in shells]
    held = []
    for tool in cut.tools:
        tool_node = node.children.get(getattr(tool, "name", None)) if isinstance(tool, Part) else None
        if tool_node is None or tool_node.body is None:
            continue
        tool_box = _tight_bounds(tool_node.body.shape)
        if any(_box_holds(tool_box, box) for box in boxes):
            held.append(tool.path)
    return held or [t.path for t in cut.tools]


def _box_holds(outer, inner, eps: float = 1e-3) -> bool:
    """Whether box `inner` lies within box `outer` (both `(xmin, ymin, zmin,
    xmax, ymax, zmax)`), give or take `eps`."""
    return all(outer[i] - eps <= inner[i] for i in range(3)) and all(inner[i] <= outer[i] + eps for i in range(3, 6))


def _parts(part: Part):
    yield part
    for child in part.children.values():
        yield from _parts(child)


def _belt_ports(part) -> tuple:
    """The ports a `mech.Belt` child reads (its `ends`, each wrap's `belt` port or a bearing stack's `centre`s), or a
    `Cable` (W1: its ends and clips, `Cable.stops`), else ()."""
    from aicad.kits.mech.belt import Belt
    from aicad.parts.cables import Cable

    if isinstance(part, Cable):
        return part.stops
    if not isinstance(part, Belt):
        return ()
    wraps = tuple(getattr(p, "belt" if w.spec.kind != "bearing" else "centre", None) for w in part.wraps
                  for p in w.parts)
    return tuple(p for p in (*(part.ends or ()), *wraps) if isinstance(p, Port))


def _unused_ports(built: Built) -> list[Diagnostic]:
    """A port of a non-root part is used if some joint (or mate) anywhere in
    the tree names it, a child is placed on it (`.on()`), an assembly datum is built
    on it, a `follows()` anywhere in the tree binds it to a spec card's role
    (M2e card gaps A2: the card's rules read it), or if a port forwards it
    and that forwarding port is used or belongs to the root (the root's ports are the model's external
    interface). A port that states a load (`load=`) is an interface to the
    world by intent (a wall face the wall holds up), so it is not reported
    (M2d Task 6), and neither is a hole-pattern port given its `hardware=`
    (its screws bought in, listed for the bill of materials; M2d Task 8),
    nor a port of a kit's ready-made part (a Part class of the aicad
    package, or a subclass that only sets its params: `core.part.kit_class`,
    judged by the class that defines `build()`; `mech.SpurGear`'s `bottom`, `top` and
    `axis` are the kit's interface, offered whether or not this design
    joins by them; G1 Task 7, fix rounds 1 and 2), nor a port a `mech.Belt`
    reads (its clamps' `ends`, its wraps' ports; G2b) or a `Cable` runs through (its ends and clips; W1).
    A port that is only forwarded is left to the forwarding port's own
    report, so one unused chain yields one diagnostic. A part placed with
    `.on()` hears that `joint()` would place it by the port."""
    root = built.part
    parts = list(_parts(root))
    mated = {id(p) for part in parts for j in part.joints for p in (j.anchor, j.moving)}
    # a port a child is placed on (`.on(self.left.shelf)`), or an assembly's datum is built on
    mated |= {id(c._placement.ref) for part in parts for c in part.children.values()
              if c._placement is not None and isinstance(c._placement.ref, Port)}
    mated |= {id(b) for part in parts for f in part.features if isinstance(f, Datum) for b in f._bases()
              if isinstance(b, Port)}
    # a port a spec card's role is bound to (`self.follows(spec, holes=self.side.screws)`): its rules read it
    mated |= {id(v) for part in parts for record in part.follows_records for v in record.roles.values()
              if isinstance(v, Port)}
    # a port a mech.Belt reads (G2b Task 6 fix round 1): its clamps' ends and its wraps' belt or centre ports; a
    # Cable's ends and clips (W1)
    mated |= {id(p) for part in parts for p in _belt_ports(part)}
    forwarded_by: dict[int, list[Port]] = {}
    for part in parts:
        for port in part.ports.values():
            if port.via is not None:
                forwarded_by.setdefault(id(port.via), []).append(port)

    def used(port: Port) -> bool:
        if port.owner is root or id(port) in mated:
            return True
        return any(used(q) for q in forwarded_by.get(id(port), []))

    diags = []
    for part in parts[1:]:
        if kit_class(type(part)):
            continue  # a kit's ready-made part: its ports are the kit's interface
        for name, port in part.ports.items():
            # a loaded port (`load=`) is an interface to the world by intent (a wall face, a shelf's seat); a
            # hole pattern given its hardware is there for the bill of materials, its screws bought in (M2d Task 8)
            if used(port) or id(port) in forwarded_by or port.load is not None or port.kind in ("part", "motion") or (
                    port.kind == "pattern" and port.hardware is not None):
                continue
            message = f"port '{name}' is not used by any joint"
            placement = part._placement
            if placement is not None and placement.ref is not None:  # M2d Task 8 (friction 80)
                message += (f"; {part.path} is placed with .on(), which uses no port of its own: "
                            f"joint(<the port it sits on>, {port}, offset=...) places it by this port")
            # Points at the port itself: its path and its `self.port(...)` line.
            diags.append(Diagnostic(
                INFO, "unused-port", str(port), message,
                source=port._source, location=_port_location(built, port), flags=frozenset({port}),
            ))
    return diags


def _port_location(built: Built, port: Port) -> Vec | None:
    """A face port's first face centroid, a datum, frame or hole-pattern
    port's origin."""
    try:
        if port.kind == "pattern":
            return port_frame(built, port).origin
        if not isinstance(port.ref, Ref):
            return built.frame_of(port.ref).origin
        faces = built.faces(port.ref)
    except AicadError:
        return None
    keys = list(faces)
    return centroid(keys[0].face) if keys else None

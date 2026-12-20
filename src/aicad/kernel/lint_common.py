"""What the lints share (split out of `aicad.kernel.lint`): a body's face names and the lines that made them, a part's
flags, bases and frames, and the walk over the built tree.

A kit's body lints (`Process.lints_module`, docs/guide/kits.md) use the public names: `diag` (a finding at a part),
`face_diag` (one read off faces: its source line and flags from them), `flags_of` (the flags `allow(on=)` matches a
finding by), `tight_bounds` (a shape's exact bounds) and `mm_text` (a length in a message); with
`aicad.kernel.print_lints.thin_walls` (the walls between faces facing away from each other) and `aicad.kernel.common.findings_lint`.

All lengths are in mm."""
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax3
from OCP.gp import gp_Dir
from OCP.gp import gp_Pnt
from OCP.gp import gp_Trsf
from aicad.core.boolean import cuts_of
from aicad.kernel.common import edge_faces
from aicad.core.part_class import FlagSets
from aicad.core.part import Part
from aicad.core.part import Port
from aicad.diagnostics import Diagnostic
from aicad.diagnostics import Place
from aicad.diagnostics import INFO
from aicad.diagnostics import INFO_NOTES
from aicad.diagnostics import WARNING
from aicad.diagnostics import ERROR
from aicad.diagnostics import subject_of
from aicad.run_context import cnc_findings_faces
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import FaceKey
from aicad.refs.tags import Tag
from aicad.refs.tags import face_label
from aicad.traits import capable
from dataclasses import replace
import math
from aicad.kernel.frames import _axes as _basis


Vec = tuple[float, float, float]


_EPS = 1e-6  # mm: float noise; separations, overlaps and length excesses below this are zero


_OPPOSITE_BINS = 1e4  # normals are grouped after rounding to 1e-4


def _evaluation_notes(built: Built) -> list[Diagnostic]:
    """The warnings evaluation found (`Built.notes`: a `draft-reduces`, M2b
    Task 6 fix round 1), each at its feature's path and line, in tree order;
    an `INFO_NOTES` code (a spec hole's, M6a) at info level. A note with a
    fourth element flags what it holds (`cut-second-wall`: the hole's
    instance, or its feature), so `allow(code, on=)` narrows it; its
    subject names them below the note's part (`cross[2]`), as after `self.`."""
    return [Diagnostic(INFO if code in INFO_NOTES else WARNING, code, str(feature), message,
                       source=getattr(feature, "_source", None), flags=frozenset(flags[0]) if flags else frozenset(),
                       subject=subject_of(flags[0], node.part.path) if flags else ())
            for node in _walk(built) for feature, code, message, *flags in node.notes]


_HANGS = math.cos(math.radians(45.0))  # a flange face looking within 45deg of down carries its part hanging


def _nut_flange_loads(built: Built) -> list[Diagnostic]:
    """`load-path` (D1 spec §4): each joint, anywhere in the tree, of an `mech.FlangeNut`'s `flange` port
    whose face, as placed, looks down: the part on the other end hangs from the nut's screws."""
    diags = []
    for node in _walk(built):
        for j in node.part.joints:
            for nut, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if not (isinstance(nut, Port) and nut.name == "flange" and capable(nut.owner, "hanging-flange")):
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
    """`face -> display name` from the body's tag table ("deck.bottom"). A face no tag names (a boolean's history lost
    it: #47.3) is named by the features of the faces beside it, across its edges (`gallery's face`, `a face between
    gallery and taps`); "a face" only when none of them is named either."""
    table = built.local_body.table.faces
    beside: list = []  # the body's edge -> faces map, made when an untagged face is first named

    def name(face) -> str:
        label = face_label(table.get(FaceKey(face), ()))
        if label is not None:
            return label
        if not beside:
            beside.append(edge_faces(built.local_body.shape))
        features = _neighbour_features(face, beside[0], table)
        if not features:
            return "a face"
        if len(features) == 1:
            return f"{features[0]}'s face"
        return f"a face between {', '.join(features[:-1])} and {features[-1]}"

    return name


def _neighbour_features(face, edge_faces, table) -> list[str]:
    """The features (their paths, sorted) of the tagged faces sharing an edge with `face`."""
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    names: set[str] = set()
    edges = TopExp_Explorer(face, TopAbs_EDGE)
    while edges.More():
        edge = edges.Current()
        edges.Next()
        if not edge_faces.Contains(edge):
            continue
        for other in edge_faces.FindFromKey(edge):
            other = TopoDS.Face(other)
            if other.IsSame(face):
                continue
            names.update(str(t.feature) for t in table.get(FaceKey(other), ()))
    return sorted(names)


def unique_faces(faces) -> list:
    """`faces` each once (`FaceKey`), in order: a grouped finding's faces, which its source and flags are read from."""
    return list({FaceKey(f): f for f in faces}.values())


def subject_key(flags) -> frozenset:
    """What a finding's `flags` are about, as a key to group readings by (W3 §2): the feature and pattern instance
    (`Tag.index`) of each face tag, both sets of a `FlagSets` alike; any other flag (a part, a port) itself. Readings
    with one key flag the same things to `allow(on=)`, so one finding each covers them, and two lugs made at one line
    (a loop) are two findings, as are a pattern's instances; a face's roles (a lug's side and end) are one."""
    out: set = set()
    for flag in flags:
        if isinstance(flag, FlagSets):
            out |= subject_key(flag.own | flag.cuts)
        elif isinstance(flag, Tag):
            out.add((flag.feature, flag.index))
        else:
            out.add(flag)
    return frozenset(out)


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
    from aicad.hole.kernel.holes import is_clip

    table = getattr(source, "table", None)
    return table is not None and any(is_clip(t) for t in table.get(FaceKey(face), ()))


def _mount_cut_of(source, face):
    """The `parts.clips.MountCut` whose faces include `face` (W2: a clip's mount in its host, read from the body's face
    tags), or None."""
    from aicad.cables.clips import MountCut

    table = getattr(source, "table", None)
    for tag in table.get(FaceKey(face), ()) if table is not None else ():
        if isinstance(getattr(tag, "feature", None), MountCut):
            return tag.feature
    return None


def _wide_roof_text(mount, span: float) -> str:
    """The `potential-overhang` text for a mount's roof wider than a short bridge: the
    span, the clip, the fixes, and the one `allow` that silences it (the mount's, not the clip's)."""
    from aicad.hole.kernel.holes import CLIP_BRIDGE_MAX
    from aicad.cables.clip_catalogue import BEHIND_LENGTH
    from aicad.cables.clip_rules import blind_walls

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
        lo, _, _, hi, _, _ = tight_bounds(face, _to_local(d, w))
        best = min(best, hi - lo)
    return best


def _is_bridge_layer(source, a, b) -> bool:
    """Whether faces `a` and `b` bound a nut trap's sacrificial bridge (`kernel.holes.is_bridge_layer`, D1): one
    layer on purpose, drilled out after printing; read from the body's face tags."""
    from aicad.hole.kernel.holes import is_bridge_layer

    table = getattr(source, "table", None)
    return table is not None and is_bridge_layer(table.get(FaceKey(a), ()), table.get(FaceKey(b), ()))


def _is_clamp_tooth(source, a, b) -> bool:
    """Whether faces `a` and `b` bound a belt clamp's ridge (`kernel.holes.is_clamp_tooth`, G2b)."""
    from aicad.hole.kernel.holes import is_clamp_tooth

    table = getattr(source, "table", None)
    return table is not None and is_clamp_tooth(table.get(FaceKey(a), ()), table.get(FaceKey(b), ()))


def flags_of(source, *faces) -> frozenset:
    """A body lint's `flags` for `faces` (`_face_sources`' `flags`: the tags `allow(code, on=...)` matches a finding
    by), or none when `source` is not one of its closures. A kit's lint gives them as `Diagnostic(flags=...)`."""
    flags = getattr(source, "flags", None)
    return flags(*faces) if flags is not None else frozenset()


def diag(level: str, code: str, part: Part, message: str, source: str | None = None, **kw) -> Diagnostic:
    """A finding of `code` at `part`'s path: `level` is `aicad.diagnostics.WARNING`, `ERROR` or `INFO`; `source`
    the line it points to (default: the part's own); `kw` the `Diagnostic`'s other fields (`measured`, `expected`,
    `location`, `flags`, ...)."""
    return Diagnostic(level, code, part.path, message, source=source or part._source, **kw)


# the hole lints' shared pieces (the CNC lints and `hole-edge`): what is no drilled bore, a finding read off faces
SKIPPED = ("belt_clamp", "nut_trap", "panel")  # not round bores a drill makes: their pockets are milled
LEVELS = {"error": ERROR, "warning": WARNING, "info": INFO}


def face_diag(level: str, code: str, part, message: str, source, faces, place=(), **kw) -> Diagnostic:
    """A finding at `part`'s path, its source and flags read from `faces` (none: the part's own line), and, where it
    happens elsewhere (`place`: the faces a hole breaks out through), a `Place` flag of those faces' flags; its location
    as plain floats (a B-rep reading's are numpy's), as `Built.to_world` makes them and a replay stores them. Inside a
    process's stored findings (`aicad.run_context.cnc_findings_faces` set: the CNC lints'), it is recorded with its
    faces and its place's, so it can be stored and replayed."""
    if kw.get("location") is not None:
        kw["location"] = tuple(float(c) for c in kw["location"])
    reads = hasattr(source, "flags")
    flags = source.flags(*faces) if faces and reads else frozenset()
    where = source.flags(*place) if place and reads else frozenset()
    d = Diagnostic(LEVELS[level], code, part.path, message,
                   source=source(*faces) if faces else part._source,
                   flags=flags | {Place(where)} if where else flags, **kw)
    made = cnc_findings_faces.get()
    if made is not None:
        made.append((d, tuple(faces), tuple(place)))
    return d


def feature_faces(table, feature) -> list:
    """The faces of a body's tag `table` that `feature` made."""
    return [key.face for key, tags in table.items() if any(t.feature is feature for t in tags)]


def _unit(a) -> Vec:
    n = math.sqrt(sum(float(x) * float(x) for x in a))
    if n == 0:
        raise AicadError("print_direction must be a non-zero vector", code="bad-profile")
    return tuple(float(x) / n for x in a)


def _to_local(axis: Vec, u: Vec) -> TopLoc_Location:
    """Location that re-expresses world coordinates in the frame (u, axis x u,
    axis) at the world origin: local x = p.u, y = p.v, z = p.axis."""
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*axis), gp_Dir(*u)))
    return TopLoc_Location(trsf)


def tight_bounds(shape, loc: TopLoc_Location | None = None):
    """Tight bounds (no tolerance gap, no triangulation) of `shape`, optionally
    after moving it by `loc`: (xmin, ymin, zmin, xmax, ymax, zmax)."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.Moved(loc) if loc is not None else shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def call_source(part):
    """The line a part was made at: its kit call's, else its own."""
    return part.__dict__.get("_call_source") or part._source


def mm_text(x: float) -> str:
    """A length (mm) in a lint's message: three figures, whole mm from 100mm."""
    return f"{x:.3g}mm" if x < 100 else f"{x:.0f}mm"

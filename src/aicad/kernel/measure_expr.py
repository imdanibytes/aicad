"""`measure(result, expr)` (plan 1d Task 3): evaluate a `measure`
expression (`aicad.measure_parse`) on an evaluated build, so the AI can
check dimensions without Python.

The reply is `{"expr", "value", "location"?, "note"?}`. A value is a quantity
(`{"value", "unit"}`, unit `mm`, `deg`, `mm2`, `mm3` or `g`), a list or dict
of them, a count (a plain int) or a unit normal (a list of 3 floats).
`location` is a world point `[x, y, z]` in mm, or, for `distance`, the two
closest points `[[x, y, z], [x, y, z]]`. `note` (L1) says what a name was
reduced to and where: `as its 3 faces` (a feature), `diameter of its arc;
1 flat face not counted` (a D-bore), `nearest points on a.top and b.bottom`
(`distance`; a point on an edge or corner names its faces: `the edge
between a.top and a.front`), several joined by "; ".

A user mistake is never raised: the reply is `{"expr", "error": {"code",
"message", "column"?}}` with code `bad-expression` (with its column),
`unknown-path` (close matches in the message), `not-measurable` (e.g. the
diameter of a planar face, or the build failed) or `ambiguous-measure`
(e.g. the diameter of cylinders of different radii, listing them), or the
code of the reference error behind a face set that did not resolve. Only an
aicad bug raises.

What each name measures (all in world coordinates, as placed):

- a path to a face ref (a keyed side `post.stock.side[+u]`, an instance's
  role `case.standoffs[2].top`, a selector `post.stock.face(-z)`, M2a), or
  a face port (its face): `.area` (summed), `.normal`
  (planar faces sharing one normal), `.center` (the area centroid of the
  faces as cut: a hole shifts it), `.bbox_center` (L1: the centre of their
  box, which a hole does not shift), `.diameter` / `.radius` (one cylinder,
  or several of the same radius within 1e-6; or, M2c, planar faces each
  bounded outside by one circle, whatever holes they have, located at the
  circle's centre; or, L1, cylinders sharing one radius among other
  faces, a D-bore's arc, noting the rest, `diameter of its arc; 1 flat
  face not counted`, and located on its axis at the arc's mid-height; a
  pattern of them notes `of its arcs on 4 axes`),
  `.axis` (L1: `{"point", "direction"}` of the one axis its cylinders turn
  about, the point nearest their centroid), `.count` (number of faces).
  The bare path gives each of area, normal, center, diameter, radius and
  count that applies, as a dict. A face split by later cuts is its pieces.
  A selector whose role has no face is `not-measurable` with its cause,
  as a plain role with no face is.
- a path to a feature, a feature-pattern instance or a whole feature
  pattern (L1): the faces it contributes now, as a face set
  (`_feature_target`, as `bbox()` reads it since M2c), noted `as its 3
  faces`; its `.count` stays `not-measurable` (a pattern's instances are
  counted by `inspect`, so `case.standoffs.count` says so). A datum, a
  cut or a meeting is no feature here: each keeps its own measures. A
  feature that adds no solid and shares its faces (a split, a draft) is
  `not-measurable`, naming its faces to measure instead.
- a path to a datum (`bookshelf.levels[3]`, an origin) or a datum, frame
  or hole-pattern port (M2a): `.center` (its origin) and `.normal` (its n);
  the bare path gives both.
- a path to a part, or to a part port (A1: a sub-assembly's export, measured
  as the part or part pattern it exports and noted `as <its path>, which it
  exports`; a motion port is `not-measurable`, naming a part it moves):
  `.volume`, `.mass`, `.bbox` (`{"min", "max", "size"}`),
  `.bbox_center` (the middle of that box, as a face set's), over every
  placed solid of its subtree. The bare path gives the first three,
  plus the part's effective `process` and `material` (`aicad.process`; the
  project's anonymous material reads `"default"`).
- `distance(a, b)`: the minimum distance between two parts or face sets,
  noting the face each nearest point lies on (L1; a datum's side reads `the
  plane of <name>`); of two parallel datums their separation (two that are
  not parallel meet: `not-measurable`); of a datum and a part or face set,
  the distance from the datum's unbounded plane (0 when it crosses the
  plane).
  `angle(a, b)`: between the normals of two planar face sets or datums
  (0..180deg), or the axes of two cylinder sets (0..90deg), or a cone's
  normal and a plane or datum square to its axis (a circle taper reads
  90deg - taper against the end it narrows toward, as a tapered planar
  side does). `bbox(x)` (a part or face set; M2c: also a feature, a
  feature-pattern instance or a whole feature pattern, the box of what it
  contributes: a face tagged only with it counts in full, a face a fuse
  merged with another feature's counts only inside its own tool
  (`Built.tools`, one per tool: a `Holes` has one per hole): its
  axis-aligned box when the tool fills it, else the tool solid itself (a
  turned, round or tapered tool; harden 3), a whole pattern is the union of its instances, and a feature with
  no tool (a fillet, draft, split, shell) whose faces are shared is
  `not-measurable`. Only a feature or instance that added or removed solid
  makes a face shared: a draft's, split's, fillet's, chamfer's or shell's
  tag never does, so a drafted pocket wall is still the pocket's alone. A
  shared face a draft also moved is `not-measurable` (the tool from
  before the draft no longer says whose part of it is whose). And a whole
  part pattern, its instances' bodies), `volume(x)` and `mass(x)` (a part), `area(x)` (a face set, or a
  part's whole surface).
- from M2d (Task 2): a meeting (`box.fl_meeting`): `.volume` (its overlap,
  0 for a contact), `.area` (a contact's shared area, else the overlap's
  surface), `.center` (the centre of its box in its `a`'s axes),
  `bbox(box.fl_meeting)`; a bare meeting path gives all four.
- from M2d (Task 1): a cut's faces (`box.c1.faces`, `box.c1.cut_by[front]`,
  `box.side.cut_by[front]`) as any face set; `box.c1.removed`, the volume
  the cut removed (mm3); `bbox(box.c1)`, the box of the removed region. A
  `Tool` carries no material: `mass()` and a part's volume leave it out.

A path is a full path from the root (`rig.post.rod.side`) or, when that
names nothing, one relative to the root (`post.rod.side`). A trailing name
that is a property is always the property (a feature named `area` cannot
end a path), except `axis` (L1 `SOFT_PROPERTIES`): a datum or port named
`axis` is that path, and only else the property. `mass` sums, over each
part body in the subtree, its volume times the density of that part's own
effective material (`aicad.process.material_of`: a named material, or the
anonymous `[material] density`, default PLA's 1.24g/cm³), under the
`profile` argument, else the build's (`BuildResult.profile`), else the
default. Its location is the centre of mass."""
import difflib
import math
import re
from dataclasses import dataclass

from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
from aicad.kernel.nondestructive import nd_common
from aicad.kernel.occt_errors import OCCT_ERRORS
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Pnt

from aicad.core.boolean import Cut, Meeting
from aicad.core.datums import Datum, DatumPattern, DatumRef
from aicad.core.features import Draft, Hole
from aicad.core.graph import Feature, FeatureInstance, Ref
from aicad.core.part import Part, PartPattern, Port, export_target
from aicad.core.units import Quantity
from aicad.diagnostics import INTERNAL
from aicad.errors import AicadError
from aicad.kernel.boolean import meeting_result, meeting_shape, removed_region, removed_volume
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.frames import Frame
from aicad.kernel.faces import (
    FaceKey, bounds as face_bounds, centroid, edges_of, faces_of, plane_normal, surface_props, volume_props,
)
from aicad.kernel.lint import _tight_bounds
from aicad.kernel.mass import mass_and_centre, nodes
from aicad.kernel.measure import FramesMeet, _KernelFailure, _solutions, face_at, frame_separation, plane_distance
from aicad.measure_parse import (BARE_PART_PROPERTIES, BARE_REF_PROPERTIES, PART_PROPERTIES, PROPERTIES,
                                 REF_PROPERTIES, SOFT_PROPERTIES, Call, ParseError, PathExpr, Prop, parse)
from aicad.paths import UnknownPathError, resolve, resolve_from_root
from aicad.process import material_of, process_of
from aicad.profile import Profile
from aicad.refs.faceset import SelectorError
from aicad.refs.tags import face_label

_TOL = 1e-6  # mm and unit-vector components: radii and directions closer than this agree
_DIGITS = 9  # output is rounded to 1e-9, so 9.999999999998 reads 10.0


class _MeasureError(AicadError):
    """An error that may point at a 1-based `column` of the expression."""

    def __init__(self, message: str, *, column: int | None = None, **kwargs):
        super().__init__(message, **kwargs)
        self.column = column


class NotMeasurable(_MeasureError):
    """The expression names something that has no such measure (the
    diameter of a planar face, the volume of a face set)."""

    code = "not-measurable"


class AmbiguousMeasure(_MeasureError):
    """A face set whose faces disagree on the measure (cylinders of
    different radii, planes with different normals)."""

    code = "ambiguous-measure"


def measure(result, expr: str, *, profile: Profile | None = None) -> dict:
    """Evaluate `expr` on `result` (a `BuildResult`); see the module
    docstring. Never raises for a user mistake."""
    try:
        tree = parse(expr)
        if result.built is None:
            raise NotMeasurable("the build failed, so nothing was evaluated to measure; fix its errors first")
        profile = profile or getattr(result, "profile", None) or Profile()
        evaluator = _Evaluator(result.built, profile)
        value, location = evaluator.expr(tree)
    except AicadError as err:
        if err.code in INTERNAL:  # an aicad bug, not the user's mistake
            raise
        return {"expr": expr, "error": _error(err)}
    out = {"expr": expr, "value": value}
    if location is not None:
        out["location"] = location
    if evaluator.notes:  # L1: what a name was reduced to, where the nearest points lie
        out["note"] = "; ".join(dict.fromkeys(evaluator.notes))  # once each: a bare path reads diameter and radius
    return out


def _error(err: AicadError) -> dict:
    out = {"code": err.code, "message": str(err)}
    column = getattr(err, "column", None)
    if column is not None:
        out["column"] = column
    return out


def _at(err: AicadError, column: int) -> AicadError:
    """`err` pointing at `column`, unless it already points somewhere."""
    if getattr(err, "column", None) is None:
        err.column = column
    return err


# --- what a path names ------------------------------------------------------------------------------------


def _tools_overlap(a, b) -> bool:
    """Whether two tools (`ToolBox`es of one feature) share volume: their
    boxes overlap and, when both keep their solid, so do the solids (two
    round holes whose boxes meet only at the corners stay apart)."""
    lo = [max(a[i], b[i]) for i in range(3)]
    hi = [min(a[i + 3], b[i + 3]) for i in range(3)]
    if any(h - l <= 1e-9 for l, h in zip(lo, hi)):
        return False
    if a.solid is None or b.solid is None:
        return True
    op = nd_common(a.solid, b.solid)
    return op.IsDone() and volume_props(op.Shape()).Mass() > 1e-9


@dataclass
class _Target:
    """A measurable thing: a part (its placed solids), a face set (a
    feature's or instance's faces too, L1: `reduced`), or a frame (a
    datum's, or a datum, frame or hole-pattern port's)."""

    name: str
    part: Built | None  # a part's evaluated subtree, or None for a face set
    faces: list  # the face set's TopoDS_Faces ([] for a part)
    shape: object  # the solids' or faces' compound (None for a frame)
    frame: Frame | None = None  # a datum's or frame port's placed frame
    frame_kind: str = "a datum"
    meeting: object = None  # a meeting's `(result, placed centre)` (M2d Task 2)
    note: str | None = None  # what a feature or instance was reduced to: `as its 3 faces` (L1)
    reduced: object = None  # the feature or instance a face set was reduced from (L1)

    @property
    def what(self) -> str:
        if self.frame is not None:
            return f"{self.frame_kind} (a frame)"
        return "a part" if self.part is not None else "a face set"


def _compound(shapes) -> TopoDS_Compound:
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


_DERIVED_BRACKET = re.compile(r"\.(?:inner|face)\[")


def _with_bracket_hint(err: UnknownPathError, text: str) -> UnknownPathError:
    """`err`, reminding that the sources of a derived ref are full paths
    (`enclosure.round.face[enclosure.a.top, enclosure.a.front]`): only the
    outer path may leave out the root's name. Only for a bracket after a
    derived role (`inner[`, `face[`): an index or key bracket holds no path."""
    if not _DERIVED_BRACKET.search(text):
        return err
    return UnknownPathError(f"{err.message}; paths inside [...] must be full paths from the root", path=err.path)


def _find(node: Built, part: Part) -> Built | None:
    if node.part is part:
        return node
    for child in node.children.values():
        found = _find(child, part)
        if found is not None:
            return found
    return None


class _Evaluator:
    def __init__(self, built: Built, profile: Profile):
        self.built, self.profile = built, profile
        self.notes: list[str] = []  # the reply's `note`, joined by "; " (L1)

    # paths

    def resolve(self, path: PathExpr) -> tuple[str, object]:
        """`(full path, the part, feature, ref or port)` of `path`: a full
        path, else one relative to the root."""
        try:
            return resolve_from_root(self.built.part, path.text)
        except UnknownPathError as err:
            raise _at(_with_bracket_hint(self._with_property_hint(err, path.text), path.text), path.column) from None

    def _with_property_hint(self, err: UnknownPathError, text: str) -> UnknownPathError:
        """`err`, suggesting a property when the path's last name is close
        to one and the rest resolves (`...side.diamter`)."""
        head, _, last = text.rpartition(".")
        close = difflib.get_close_matches(last, PROPERTIES, n=1) if head else []
        if not close:
            return err
        try:
            resolve(self.built.part, head)
        except UnknownPathError:
            return err
        hint = f"the property {head}.{close[0]}"
        message = f"{err.message[:-1]}, or {hint}?" if err.message.endswith("?") else f"{err.message}; did you mean {hint}?"
        return UnknownPathError(message, path=err.path)

    def target(self, path: PathExpr, whole: bool = False, named: bool = False) -> _Target:
        """What `path` names. A feature, a feature-pattern instance or a
        whole feature pattern measures as the faces it contributes now
        (`_feature_target`; M2c for `bbox()`, L1 everywhere), noted `as its
        3 faces` (`named`, in a function's arguments: `kit.p.slot as its 3
        faces`). `whole` (for `bbox()`, M2c) also takes a whole part pattern
        (its instances' bodies)."""
        name, found = self.resolve(path)
        if isinstance(found, Port) and found.kind == "motion":
            moving = [str(p) for p in getattr(export_target(found), "moving", ())]
            hint = f"; measure a part it moves, as in bbox({moving[0]})" if moving else ""
            raise NotMeasurable(f"{name} is a motion port: a motion has no body or frame to measure{hint}",
                                column=path.column)
        if isinstance(found, Port) and found.kind == "part":  # A1: an export measures as the part it exports
            exported = export_target(found)
            if exported.path != name:  # a pattern exported under its own name is its own path
                note = f"as {exported.path}, which it exports"
                self.notes.append(f"{name} {note}" if named else note)
            found = exported
        if isinstance(found, Port):
            if found.kind != "face":
                frame = port_frame(self.built, found).frame
                return _Target(name, None, [], None, frame, f"a {found.kind} port")
            found = found.ref
        if whole and isinstance(found, PartPattern):
            nodes = [_find(self.built, part) for part in found.instances]
            solids = [solid for node in nodes if node is not None for solid in node.solids()]
            if not solids:
                raise NotMeasurable(f"{name} has no body to measure", column=path.column)
            return _Target(name, None, [], _compound(s.shape for s in solids))
        if isinstance(found, PartPattern):
            raise NotMeasurable(f"{name} is a part pattern of {found.count} instances; measure one of them, as in "
                                f"{name}[0], or the part that holds them", column=path.column)
        if isinstance(found, DatumPattern):
            raise NotMeasurable(f"{name} is a pattern of {found.count} datums; measure one of them, as in {name}[i]",
                                column=path.column)
        if isinstance(found, (Datum, DatumRef)):
            return _Target(name, None, [], None, self.built.frame_of(found))
        if isinstance(found, Meeting):
            placed = meeting_shape(self.built, found)
            if placed is None:
                raise NotMeasurable(f"{name} was not evaluated", column=path.column)
            return _Target(name, None, [], placed[0], meeting=(meeting_result(self.built, found), placed[1]))
        if isinstance(found, Cut):
            region = removed_region(self.built, found) if whole else None
            if region is None:
                raise NotMeasurable(f"{name} is a cut; measure its faces ({name}.faces), the volume it removed "
                                    f"({name}.removed) or the box of that region (bbox({name}))", column=path.column)
            return _Target(name, None, [], region)
        if isinstance(found, Hole):
            return self._hole_target(name, found, path.column)
        if _reduces(found):  # L1: a feature measures as the union of its faces
            reduced = self._feature_target(name, found, path.column, whole)
            n = len(reduced.faces)
            reduced.note, reduced.reduced = f"as its {n} face{'' if n == 1 else 's'}", found
            self.notes.append(f"{name} {reduced.note}" if named else reduced.note)
            return reduced
        if isinstance(found, Part):
            node = _find(self.built, found)
            solids = node.solids() if node is not None else []
            if not solids:
                raise NotMeasurable(f"{name} has no body to measure", column=path.column)
            return _Target(name, node, [], _compound(s.shape for s in solids))
        if isinstance(found, Ref):
            try:
                faces = [key.face for key in self.built.faces(found)]
            except SelectorError as err:
                if err.no_face:  # as a plain role with no face reads
                    raise NotMeasurable(err.message, column=path.column) from None
                raise _at(err, path.column) from None
            except AicadError as err:
                raise _at(err, path.column) from None
            if not faces:
                raise NotMeasurable(self.built.no_face_message(found, name), column=path.column)
            return _Target(name, None, faces, _compound(faces))
        raise AicadError(f"resolve() gave {found!r}")  # an aicad bug: code "error", re-raised

    def _hole_target(self, name: str, hole: Hole, column: int | None, index: int | None = None) -> _Target:
        """One hole of a `Holes` drilled at several offsets on one face
        (M2d Task 8): its wall and floor faces, the ones of the feature's
        faces lying in the box of that hole's own tool (`Built.tools`, one
        per hole in `at` order). A hole whose tool overlaps another's (the
        two merged into one opening) is `not-measurable`, naming them
        (fix round 1). `index` (M2e Task 3) picks the instance of a `Holes`
        pattern, whose holes are `hole.number` within that instance."""
        feature = hole.feature
        owner = self.built.owner_of(Ref(feature, "wall"))
        boxes = owner.tools.get((feature, index)) or ()
        if hole.number >= len(boxes) or owner.body is None:
            raise NotMeasurable(f"{name} was not drilled", column=column)
        merged = [f"{feature.path}[{j}]" if index is None else f"{feature.path}[{index}] hole {j}"
                  for j, other in enumerate(boxes) if j != hole.number and _tools_overlap(boxes[hole.number], other)]
        if merged:  # fix round 1: the two share their faces, so neither's alone can be told apart
            raise NotMeasurable(
                f"{name} merged with {', '.join(merged)} (the holes overlap): one hole of them cannot be measured; "
                f"measure {feature.path}, or move them apart", column=column)
        box = tuple(boxes[hole.number][:6])
        if owner.placement is not None:  # the tool boxes are in the part's own frame, its body placed
            solid = BRepPrimAPI_MakeBox(gp_Pnt(*box[:3]), gp_Pnt(*box[3:])).Solid()
            box = face_bounds(solid.Moved(TopLoc_Location(owner.placement)))
        tol = 1e-6 * max(1.0, max(abs(c) for c in box))
        faces = []
        for key, tags in owner.body.table.faces.items():
            if not any(t.feature is feature and (index is None or t.index == index) for t in tags):
                continue
            lo_hi = face_bounds(key.face)
            if all(box[i] - tol <= lo_hi[i] and lo_hi[i + 3] <= box[i + 3] + tol for i in range(3)):
                faces.append(key.face)
        if not faces:
            raise NotMeasurable(f"{name} has no faces left", column=column)
        return _Target(name, None, faces, _compound(faces))

    def _feature_target(self, name: str, found: "Feature | FeatureInstance", column: int | None,
                        whole: bool = True) -> _Target:
        """What a feature (one instance, for a `FeatureInstance`) contributes
        now (M2c Task 1 fix rounds 1 and 2): a face tagged only with it (or
        also with features that add no solid, a draft's say) counts in
        full; a face also carried by another feature or instance that added
        or removed solid (a fuse merged them) counts only where it lies
        inside its own tools (`Built.tools`: the solids it added or removed;
        each tool's axis-aligned box when the tool fills it, else the tool
        solid, harden 3; a region inside two features' tools counts for
        each, so a contribution is the final faces inside its tool, not
        the material it newly removed), unless a draft moved it
        (`not-measurable`, `_contribution`). A whole feature
        pattern is the union of its instances. A feature with no tool (a
        fillet, draft, split or shell) is its faces when they are all its
        own, else `not-measurable`. None left is `not-measurable`, with why
        its first role has no face (a role it never produced only when every
        role is one). `whole` says the refusal is for `bbox()` (its box);
        else (L1, a measure of its faces) it says which faces are its own."""
        feature, index = (found.feature, found.index) if isinstance(found, FeatureInstance) else (found, None)
        roles = type(feature).ROLES
        if not roles:
            raise NotMeasurable(f"{name} has no faces to measure", column=column)
        owner = self.built.owner_of(Ref(feature, roles[0]))
        table = owner.body.table if owner.body is not None else None
        carrying = [] if table is None else [
            (key.face, tags) for key, tags in table.faces.items()
            if any(t.feature is feature and (index is None or t.index == index) for t in tags)
        ]
        if not carrying:
            if table is None:
                raise NotMeasurable(f"{name} has no faces left: {owner.part.path} has no body", column=column)
            whys = [self.built.why_no_face(Ref(feature, role, index=index)) for role in roles]
            why = next((w for w in whys if not w.startswith("never produced")), whys[0])
            raise NotMeasurable(f"{name} has no faces left: {why}", column=column)
        # one instance, or each instance of a whole pattern (a feature that is no pattern has index None)
        instances = [index] if index is not None else sorted(
            {t.index for _, tags in carrying for t in tags if t.feature is feature},
            key=lambda i: -1 if i is None else i)
        shapes = []
        for i in instances:
            shapes += self._contribution(name, feature, i, carrying, owner, roles, column, whole)
        if not shapes:
            raise NotMeasurable(f"{name} has no faces of its own left, and none of the faces it shares lies inside "
                                "its tool", column=column)
        return _Target(name, None, shapes, _compound(shapes))

    @staticmethod
    def _contribution(name: str, feature: Feature, index: int | None, carrying: list, owner: Built, roles,
                      column: int | None, whole: bool = True) -> list:
        """The faces (or pieces of faces) instance `index` of `feature`
        contributes: see `_feature_target`.

        A face is shared only when another feature or instance that added or
        removed solid (one with a tool box) also carries it. The tags of a
        feature with no tool (a draft, split, fillet, chamfer or shell) do
        not make it shared: a drafted face keeps its own tags and adds the
        draft's, and it is still only its feature's (M2c Task 1 fix round 2).
        A shared face that a draft also moved cannot be clipped honestly to
        the tool as it was before the draft (which share of the tilted face
        is whose is no longer defined), so it is refused.

        A face region shared by two features and inside both their tools
        counts for each: a feature's contribution is the final faces inside
        its tool, not the material it newly removed.

        Each shared face is clipped to the tool itself. A tool that does
        not fill its axis-aligned box (a turned rect, a circle, a taper, a
        revolve) kept its solid (`ToolBox.solid`), so the clip never claims
        the box's corners (harden 3); a box-shaped tool is stored as its
        box, and clipping to that is exact."""
        solid = {f for f, _ in owner.tools}  # the features that added or removed solid
        own, shared = [], []
        for face, tags in carrying:
            if not any(t.feature is feature and t.index == index for t in tags):
                continue
            others = [t for t in tags if t.feature in solid and not (t.feature is feature and t.index == index)]
            (shared if others else own).append((face, tags, others))
        if not shared:
            return [face for face, _, _ in own]
        def suggest() -> str:
            """A role of a face the feature still has (one that resolves), own faces first."""
            for group in (own, shared):
                found = sorted(t.role for _, tags, _ in group for t in tags
                               if t.feature is feature and t.index == index)
                if found:
                    return found[0]
            return roles[0]

        boxes = owner.tools.get((feature, index))
        if boxes is None:
            kind = type(feature).__name__.lower()
            if not whole:  # L1: a measure of its faces, not its box
                raise NotMeasurable(
                    f"{name}: a {kind} adds or removes no solid of its own, and its faces are shared with other "
                    f"features, so which of them are its own is not defined; measure one of its faces: "
                    f"{', '.join(f'{name}.{r}' for r in roles)}", column=column)
            raise NotMeasurable(
                f"{name}: the box of a {kind} is not defined (it adds or removes no solid of its own, and its faces "
                f"are shared with other features); measure one of its faces, as in {name}.{suggest()}", column=column)
        order = {id(f): i for i, f in enumerate(owner.part._features)}
        mine = order.get(id(feature), -1)
        for _, tags, others in shared:
            # only a draft after the feature moved the face under its tool box; one before it is already in the box
            drafts = sorted({str(t.feature.path) for t in tags
                             if isinstance(t.feature, Draft) and order.get(id(t.feature), mine + 1) > mine})
            if drafts:
                sharer = min(others, key=lambda t: (str(t.feature.path), -1 if t.index is None else t.index))
                label = str(sharer.feature.path) + (f"[{sharer.index}]" if sharer.index is not None else "")
                raise NotMeasurable(
                    f"{name}: a face it shares with {label} was moved by {' and '.join(drafts)}, so its "
                    f"tool no longer says which part of that face is its own; measure one of its faces, as in "
                    f"{name}.{suggest()}", column=column)
        solids = []
        for box in boxes:
            # the tool itself when it does not fill its box (a turned, round or tapered tool: harden 3), else its box
            tool = getattr(box, "solid", None)
            if tool is None:
                tool = BRepPrimAPI_MakeBox(gp_Pnt(*box[:3]), gp_Pnt(*box[3:])).Solid()
            if owner.placement is not None:
                tool = tool.Moved(TopLoc_Location(owner.placement))
            solids.append(tool)
        pieces = [face for face, _, _ in own]
        for face, _, _ in shared:
            for tool in solids:  # each tool (a Holes has one per hole); tools that overlap repeat the shared region
                op = nd_common(face, tool)
                if not op.IsDone():
                    raise _KernelFailure(f"clipping a face of {name} to its tool failed")
                pieces += faces_of(op.Shape())
        return pieces

    # expressions

    def expr(self, node) -> tuple[object, object]:
        """`(value, location)` of an expression node."""
        try:
            if isinstance(node, PathExpr):
                removed = self._removed(node)
                if removed is not None:
                    return removed
                return self.bare(self.target(node))
            if isinstance(node, Prop):
                soft = self._soft_path(node)
                if soft is not None:  # L1: a datum or port named `axis` keeps its name
                    return self.bare(self.target(soft))
                if node.name == "count":
                    self._feature_count(node.path)
                return self.prop(self.target(node.path), node.name, node.column)
            if isinstance(node, Call):
                return self.call(node)
        except (_KernelFailure, *OCCT_ERRORS) as err:
            raise NotMeasurable(f"the kernel failed to measure this ({err})", column=node.column) from None
        raise AicadError(f"parse() gave {node!r}")  # an aicad bug: code "error", re-raised

    def _feature_count(self, path: PathExpr) -> None:
        """Refuse `<feature>.count` before the feature is reduced to its faces
        (L1): it would read as a pattern's instances, which `inspect` counts,
        and a feature whose faces cannot be told apart would refuse it for
        that instead."""
        name, found = self.resolve(path)
        if _reduces(found):  # a datum, a cut or a meeting keeps its own refusal (`target()`)
            raise NotMeasurable(_count_refusal(name, found), column=path.column)

    def _soft_path(self, node: Prop) -> PathExpr | None:
        """`path.axis` as a path when it names something (L1 `SOFT_PROPERTIES`:
        `axis` is a datum's or port's name in the kits), else None: the
        property."""
        if node.name not in SOFT_PROPERTIES:
            return None
        path = PathExpr(f"{node.path.text}.{node.name}", node.path.column)
        try:
            self.resolve(path)
        except AicadError:
            return None
        return path

    def _removed(self, path: PathExpr) -> tuple[object, object] | None:
        """`box.c1.removed`: the volume a cut removed (M2d Task 1), with the
        removed region's centre; None when `path` is not one."""
        head, _, last = path.text.rpartition(".")
        if last != "removed" or not head:
            return None
        try:
            _, found = self.resolve(PathExpr(head, path.column))
        except AicadError:
            return None
        if not isinstance(found, Cut):
            return None
        region = removed_region(self.built, found)
        if region is None:
            raise NotMeasurable(f"{head} was not applied", column=path.column)
        volume, center = _volume(region)
        return _q(removed_volume(self.built, found), "volume"), center

    def bare(self, target: _Target) -> tuple[dict, object]:
        if target.meeting is not None:
            return {name: self.meeting_prop(target, name)[0] for name in MEETING_PROPERTIES}, None
        if target.frame is not None:
            return {name: self.frame_prop(target, name)[0] for name in FRAME_PROPERTIES}, _round(target.frame.origin)
        names = BARE_PART_PROPERTIES if target.part is not None else BARE_REF_PROPERTIES
        if target.reduced is not None:  # a feature's count is refused: it would read as its instances
            names = tuple(n for n in names if n != "count")
        out, location, start = {}, None, len(self.notes)
        for name in names:
            try:
                value, where = self.prop(target, name, None)
            except (NotMeasurable, AmbiguousMeasure):
                continue
            out[name] = value
            location = location if location is not None else where
        added = self.notes[start:]
        diameter = next((n for n in added if n.startswith("diameter of its ")), None)
        if diameter is not None and "radius" + diameter[len("diameter"):] in added:  # one note for the two
            tail = diameter[len("diameter"):]
            self.notes[start:] = [n for n in added if n not in (diameter, "radius" + tail)] + [
                "diameter and radius" + tail]
        if target.part is not None:
            out["process"] = process_of(target.part.part, self.profile).value
            out["material"] = material_of(target.part.part, self.profile).value
        return out, location

    def prop(self, target: _Target, name: str, column: int | None) -> tuple[object, object]:
        try:
            if target.meeting is not None:
                return self.meeting_prop(target, name)
            if target.frame is not None:
                return self.frame_prop(target, name)
            if target.part is not None:
                if name not in PART_PROPERTIES:
                    raise NotMeasurable(
                        f"{name} is a property of faces ({', '.join(REF_PROPERTIES)}); {target.name} is a part: "
                        f"try {', '.join(f'{target.name}.{p}' for p in PART_PROPERTIES)}"
                    )
                return self.part_prop(target, name)
            if name not in REF_PROPERTIES:
                raise NotMeasurable(
                    f"{name} is a property of parts ({', '.join(PART_PROPERTIES)}); {target.name} is a face set: "
                    f"try {', '.join(f'{target.name}.{p}' for p in REF_PROPERTIES)}"
                )
            return self.face_prop(target, name)
        except (NotMeasurable, AmbiguousMeasure) as err:
            raise _at(err, column) if column is not None else err

    @staticmethod
    def meeting_prop(target: _Target, name: str) -> tuple[object, object]:
        """A meeting's `volume` (0 for a contact), `area` (a contact's shared
        area, else the overlap's surface), `center` (the centre of its box in
        its `a`'s axes, placed) or `bbox` (M2d Task 2)."""
        result, centre = target.meeting
        location = _round(list(centre))
        if name == "volume":
            return _q(result.info.volume, "volume"), location
        if name == "area":
            return _q(result.info.area, "area"), location
        if name == "center":
            return [_q(c, "length") for c in centre], location
        if name == "bbox":
            return _bbox(target.shape)
        raise NotMeasurable(f"{target.name} is a meeting ({result.info.kind}): measure its "
                            f"{', '.join(MEETING_PROPERTIES)}, as in {target.name}.volume")

    def part_prop(self, target: _Target, name: str) -> tuple[object, object]:
        if name == "bbox":
            return _bbox(target.shape)
        if name == "bbox_center":
            return _bbox_center(target.shape)
        if name == "mass":
            return self.mass(target.part)
        volume, center = _volume(target.shape)
        return _q(volume, "volume"), center

    def mass(self, subtree: Built) -> tuple[object, object]:
        """Each body's volume times its own part's material density, summed
        (`kernel.mass`, as `mass()` inside checks() reads it); the location is
        the centre of mass."""
        grams, centre = mass_and_centre([subtree], self.profile)
        return _q(grams, "mass"), _round(list(centre)) if centre is not None else None

    @staticmethod
    def frame_prop(target: _Target, name: str) -> tuple[object, object]:
        origin = _round(target.frame.origin)
        if name == "center":
            return [_q(c, "length") for c in target.frame.origin], origin
        if name == "normal":
            return _round(list(target.frame.n)), origin
        raise NotMeasurable(f"{target.name} is {target.what}: measure its "
                            f"{' or '.join(FRAME_PROPERTIES)}, as in {target.name}.center")

    def face_prop(self, target: _Target, name: str) -> tuple[object, object]:
        area, center = _surface(target.shape)
        if name == "area":
            return _q(area, "area"), center
        if name == "center":  # the area centroid of the faces as cut (a hole shifts it); bbox_center ignores it
            return [_q(c, "length") for c in center], center
        if name == "bbox_center":
            return _bbox_center(target.shape)
        if name == "count":
            return len(target.faces), center
        if name == "normal":
            return _round(list(_planes(target.faces, target.name))), center
        if name == "axis":
            point, direction = _axis_line(target.faces, target.name)
            return {"point": [_q(c, "length") for c in point], "direction": _round(list(direction))}, _round(point)
        if all(_surface_type(f) == GeomAbs_Plane for f in target.faces):
            radius, center = _discs(target.faces, target.name)  # (M2c) a flat face's outline circle
        elif all(_surface_type(f) == GeomAbs_Cylinder for f in target.faces):
            radius = _cylinders(target.faces, target.name)
        else:  # L1: a D-bore's wall: its arcs, located on their axis (one axis), the rest noted
            radius, of, rest, on_axis = _mixed_radius(target.faces, target.name)
            self.notes.append(f"{name} {of}; {rest}")
            center = on_axis if on_axis is not None else center
        return _q(2 * radius if name == "diameter" else radius, "length"), center

    def call(self, node: Call) -> tuple[object, object]:
        targets = []
        for arg in node.args:
            soft = self._soft_path(arg) if isinstance(arg, Prop) else None
            arg = soft if soft is not None else arg  # L1: a datum or port named `axis` keeps its name
            if not isinstance(arg, PathExpr):
                what = "a property" if isinstance(arg, Prop) else "a function call"
                raise ParseError(
                    f"{node.func}() takes paths to parts, faces or ports, got {what} at column {arg.column}",
                    arg.column,
                )
            targets.append(self.target(arg, whole=node.func == "bbox", named=True))
        try:
            return getattr(self, f"fn_{node.func}")(*targets)
        except (NotMeasurable, AmbiguousMeasure) as err:
            raise _at(err, node.column) from None

    def fn_distance(self, a: _Target, b: _Target):
        if a.frame is not None and b.frame is not None:
            return _datum_separation(a, b)
        if a.frame is not None or b.frame is not None:
            plane, other = (a, b) if a.frame is not None else (b, a)
            value, (p, q) = plane_distance(plane.frame, other.shape)
            sides = [f"the plane of {plane.name}", self._face_at(q, other)]
            self.notes.append(_nearest(*(sides if plane is a else sides[::-1])))
            pair = [_round(list(p)), _round(list(q))]
            return _q(value, "length"), pair if plane is a else pair[::-1]
        value, pairs = _solutions(a.shape, b.shape)
        p, q = pairs[0]
        self.notes.append(_nearest(self._face_at(p, a), self._face_at(q, b)))
        return _q(value, "length"), [_round(list(p)), _round(list(q))]

    def _face_at(self, point, target: _Target) -> str:
        """Where `point` lies on `target` (L1, `measure.face_at`): the face
        holding it (within 1e-6mm), `the edge between A and B`, or `the
        corner of A, B and C`, each face named by its tags in whichever
        evaluated body holds it (`face_label`), else by the target's name (a
        clipped piece, a meeting's overlap)."""
        return face_at(point, target.faces or faces_of(target.shape), self._label, target.name)

    def _label(self, face) -> str | None:
        """A face's tags as a name (`face_label`), in whichever evaluated body holds it."""
        key = FaceKey(face)
        for n in nodes(self.built, tools=False):
            label = face_label(n.body.table.faces.get(key, ())) if n.body is not None else None
            if label is not None:
                return label
        return None

    def fn_angle(self, a: _Target, b: _Target):
        kinds = [_kind(t) for t in (a, b)]
        if sorted(kinds, key=str) == ["conical", "planar"]:
            cone, plane = (a, b) if kinds[0] == "conical" else (b, a)
            return _q(_cone_angle(cone, plane), "angle"), None
        if kinds[0] is None or kinds[0] != kinds[1] or kinds[0] == "conical":
            shown = "; ".join(f"{t.name} is {_surface_text(t)}" for t in (a, b))
            raise NotMeasurable(f"angle() needs two planar faces or two cylinders (or a cone and a plane square to "
                                f"its axis); {shown}")
        if kinds[0] == "planar":
            u, v = (t.frame.n if t.frame is not None else _planes(t.faces, t.name) for t in (a, b))
            cos = sum(x * y for x, y in zip(u, v))
        else:
            u, v = _axis(a.faces, a.name), _axis(b.faces, b.name)
            cos = abs(sum(x * y for x, y in zip(u, v)))  # axes have no direction
        return _q(math.degrees(math.acos(max(-1.0, min(1.0, cos)))), "angle"), None

    def fn_bbox(self, x: _Target):
        self._not_a_frame("bbox", x)
        return _bbox(x.shape)

    def fn_volume(self, x: _Target):
        if x.meeting is not None:
            return self.meeting_prop(x, "volume")
        self._part_only("volume", x)
        return self.part_prop(x, "volume")

    def fn_mass(self, x: _Target):
        self._part_only("mass", x)
        return self.part_prop(x, "mass")

    def fn_area(self, x: _Target):
        if x.meeting is not None:
            return self.meeting_prop(x, "area")
        self._not_a_frame("area", x)
        area, center = _surface(x.shape)
        return _q(area, "area"), center

    def fn_curvature(self, x: _Target):
        """The face set's least convex and least concave radius over each face's samples (`surfaces.curvature`),
        located at the tighter of the two; a part or a frame is `not-measurable`."""
        from aicad.kernel import surfaces

        if x.frame is not None or x.part is not None:
            raise NotMeasurable(f"curvature() measures faces; {x.name} is {x.what}: name its faces, e.g. "
                                f"curvature(shell.body.side)")
        convex = concave = None
        count = 0
        for face in x.faces:
            c = surfaces.curvature(face)
            count += c.samples
            if c.convex is not None and (convex is None or c.convex[0] < convex[0]):
                convex = c.convex
            if c.concave is not None and (concave is None or c.concave[0] < concave[0]):
                concave = c.concave
        if count == 0:
            raise NotMeasurable(f"curvature() found no point inside {x.name} to read")
        value = {"convex": _q(convex[0], "length") if convex else None,
                 "concave": _q(concave[0], "length") if concave else None}
        self.notes.append(f"the least radius each way over {count} samples of {len(x.faces)} face"
                          f"{'' if len(x.faces) == 1 else 's'} (convex: bulging out; concave: dished in; none: flat)")
        tightest = min((r for r in (convex, concave) if r is not None), key=lambda r: r[0], default=None)
        return value, _round(list(tightest[1])) if tightest else None

    def fn_continuity(self, a: _Target, b: _Target):
        """How two face sets meet along the edges they share (`surfaces.continuity`): the largest gap, normal angle
        and normal-curvature jump, located at the largest angle; faces that share no edge are `not-measurable`."""
        from aicad.kernel import surfaces

        for t in (a, b):
            if t.frame is not None or t.part is not None:
                raise NotMeasurable(f"continuity() measures two face sets; {t.name} is {t.what}")
        found = [c for fa in a.faces for fb in b.faces if (c := surfaces.continuity(fa, fb)) is not None]
        if not found:
            raise NotMeasurable(f"continuity(): {a.name} and {b.name} share no edge; name two faces that meet")
        gap = max(found, key=lambda c: c.gap[0]).gap
        angle = max(found, key=lambda c: c.angle[0]).angle
        jumps = [c.jump for c in found if c.jump is not None]
        jump = max(jumps, key=lambda j: j[0]) if jumps else None
        level = "G2" if angle[0] <= 1.0 and jump is not None and jump[0] <= 0.01 else "G1" if angle[0] <= 1.0 \
            else "G0" if gap[0] <= 0.01 else "apart"
        value = {"gap": _q(gap[0], "length"), "angle": _q(angle[0], "angle"),
                 "jump": {"value": round(jump[0], _DIGITS) + 0.0, "unit": "1/mm"} if jump else None,
                 "level": level}
        edges = sum(c.edges for c in found)
        self.notes.append(f"{edges} shared edge{'' if edges == 1 else 's'}, {sum(c.samples for c in found)} points; "
                          f"jump: the change in normal curvature across the edge (1/r); level: G2 within 1deg and "
                          f"0.01/mm, G1 within 1deg, G0 within 0.01mm (smooth() takes its own bounds)")
        return value, _round(list(angle[1]))

    @staticmethod
    def _not_a_frame(func: str, x: _Target) -> None:
        if x.frame is not None:
            raise NotMeasurable(f"{func}() measures parts and faces; {x.name} is {x.what}")

    @staticmethod
    def _part_only(func: str, x: _Target) -> None:
        if x.part is None:
            raise NotMeasurable(f"{func}() measures a part; {x.name} is a face set: try {func}() of its part")


# --- geometry -----------------------------------------------------------------------------------------------

FRAME_PROPERTIES = ("center", "normal")
MEETING_PROPERTIES = ("volume", "area", "center", "bbox")


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _datum_separation(a: _Target, b: _Target):
    """The distance between two parallel datums (frames), along the
    first's n, and the two closest points: the first's origin and its
    projection on the second's plane (`measure.frame_separation`)."""
    try:
        value, (p, q) = frame_separation(a.frame, b.frame)
    except FramesMeet:
        raise NotMeasurable(f"{a.name} and {b.name} are not parallel; they meet") from None
    return _q(value, "length"), [_round(list(p)), _round(list(q))]


def _round(values: list) -> list:
    return [round(v, _DIGITS) + 0.0 for v in values]  # + 0.0: no -0.0


def _q(value: float, dim: str) -> dict:
    return Quantity(round(value, _DIGITS) + 0.0, dim).to_plain()


def _volume(shape) -> tuple[float, list]:
    """`(volume, centre of mass)`, exact on a freeform body (`volume_props`)."""
    props = volume_props(shape)
    c = props.CentreOfMass()
    return props.Mass(), _round([c.X(), c.Y(), c.Z()])


def _surface(shape) -> tuple[float, list]:
    """`(area, centre)`, exact on a freeform face (`surface_props`)."""
    props = surface_props(shape)
    c = props.CentreOfMass()
    return props.Mass(), _round([c.X(), c.Y(), c.Z()])


def _bbox(shape) -> tuple[dict, list]:
    b = _tight_bounds(shape)
    lo, hi = b[:3], b[3:]
    value = {
        "min": [_q(v, "length") for v in lo],
        "max": [_q(v, "length") for v in hi],
        "size": [_q(h - l, "length") for l, h in zip(lo, hi)],
    }
    return value, _round([(l + h) / 2 for l, h in zip(lo, hi)])


def _bbox_center(shape) -> tuple[list, list]:
    """The middle of `shape`'s box (a part's or a face set's `.bbox_center`), as quantities and as its location."""
    _, middle = _bbox(shape)
    return [_q(c, "length") for c in middle], middle


def _surface_type(face):
    return BRepAdaptor_Surface(face).GetType()


def _kind(target: _Target) -> str | None:
    """"planar", "cylindrical" or "conical" when every face of a face set
    is (a datum is planar), else None."""
    if target.frame is not None:
        return "planar"
    if target.part is not None:
        return None
    types = {_surface_type(f) for f in target.faces}
    kinds = {GeomAbs_Plane: "planar", GeomAbs_Cylinder: "cylindrical", GeomAbs_Cone: "conical"}
    return kinds.get(types.pop()) if len(types) == 1 else None


_SURFACE_TEXT = {GeomAbs_Plane: "planar", GeomAbs_Cylinder: "cylindrical", GeomAbs_Cone: "conical",
                 GeomAbs_Sphere: "spherical", GeomAbs_Torus: "toroidal"}


def _surface_text(target: _Target) -> str:
    """What a target is, for a message: a part, a frame, or its faces'
    surface kind (`planar`, `conical`, `curved (freeform)`, `faces of
    mixed kinds`), never only "a face set"."""
    if target.part is not None or target.frame is not None:
        return target.what
    types = {_surface_type(f) for f in target.faces}
    if len(types) != 1:
        return f"faces of mixed kinds ({', '.join(sorted(_SURFACE_TEXT.get(t, 'freeform') for t in types))})"
    return _SURFACE_TEXT.get(types.pop(), "curved (freeform)")


def _cone_angle(cone: _Target, plane: _Target) -> float:
    """The angle (deg) between a cone's outward normal and a plane's normal
    square to the cone's axis: the same all round the cone, so a circle
    taper reads back as a planar tapered side does (90deg - taper against
    the `end` it narrows toward). A plane at another angle, or cone faces
    that disagree, is not measurable."""
    n = plane.frame.n if plane.frame is not None else _planes(plane.faces, plane.name)
    angles = []
    for face in cone.faces:
        axis = BRepAdaptor_Surface(face).Cone().Axis().Direction()
        if abs(abs(_dot(n, (axis.X(), axis.Y(), axis.Z()))) - 1) > _TOL:
            raise NotMeasurable(f"{plane.name} is not square to the axis of {cone.name}, so the angle varies around "
                                f"the cone; measure against a plane or datum square to its axis (its start or end)")
        u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
        props = BRepLProp_SLProps(BRepAdaptor_Surface(face), (u0 + u1) / 2, (v0 + v1) / 2, 1, 1e-9)
        if not props.IsNormalDefined():
            raise NotMeasurable(f"{cone.name} has no normal at its middle (its apex)")
        d = props.Normal()
        sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        cos = sign * _dot(n, (d.X(), d.Y(), d.Z()))
        angles.append(math.degrees(math.acos(max(-1.0, min(1.0, cos)))))
    if max(angles) - min(angles) > 1e-9:
        shown = ", ".join(f"{a:g}deg" for a in sorted(set(round(a, _DIGITS) for a in angles)))
        raise AmbiguousMeasure(f"{cone.name} has cones at different angles to {plane.name}: {shown}; measure one")
    return angles[0]


def _distinct(vectors: list[tuple]) -> list[tuple]:
    out = []
    for v in vectors:
        if not any(all(abs(a - b) <= _TOL for a, b in zip(v, w)) for w in out):
            out.append(v)
    return out


def _vector_text(v) -> str:
    return "(" + ", ".join(f"{c:g}" for c in _round(list(v))) + ")"


def _planes(faces: list, name: str) -> tuple:
    """The one outward normal of a set of planar faces."""
    if not all(_surface_type(f) == GeomAbs_Plane for f in faces):
        raise NotMeasurable(f"{name} is not planar, so it has no normal")
    normals = _distinct([plane_normal(f) for f in faces])
    if len(normals) > 1:
        raise AmbiguousMeasure(f"{name} has faces with different normals: {', '.join(map(_vector_text, normals))}")
    return normals[0]


def _cylinders(faces: list, name: str) -> float:
    """The one radius (mm) of a set of cylindrical faces."""
    if not all(_surface_type(f) == GeomAbs_Cylinder for f in faces):
        raise NotMeasurable(f"{name} is not cylindrical, so it has no diameter or radius")
    radii = sorted(BRepAdaptor_Surface(f).Cylinder().Radius() for f in faces)
    distinct = [r for i, r in enumerate(radii) if i == 0 or r - radii[i - 1] > _TOL]
    if len(distinct) > 1:
        shown = ", ".join(str(Quantity(round(r, _DIGITS), "length")) for r in distinct)
        raise AmbiguousMeasure(f"{name} has cylinders of different radii: {shown}; measure one of them")
    return radii[0]


def _outline_circle(face) -> tuple[float, tuple] | None:
    """`(radius, centre)` of a planar face's outer wire when every edge of
    it is an arc of one circle (one centre and radius within 1e-6 mm), else
    None."""
    circles = []
    for edge in edges_of(BRepTools.OuterWire_s(face)):
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_Circle:
            return None
        circle = curve.Circle()
        c = circle.Location()
        circles.append((circle.Radius(), (c.X(), c.Y(), c.Z())))
    if not circles:
        return None
    r0, c0 = circles[0]
    if any(abs(r - r0) > _TOL or math.dist(c, c0) > _TOL for r, c in circles):
        return None
    return r0, c0


def _discs(faces: list, name: str) -> tuple[float, list]:
    """The one outline radius (mm) of a set of planar faces each bounded
    outside by one circle (M2c, friction 14), and the location: the
    circle's centre (the mean of the centres, for several faces)."""
    circles = [_outline_circle(f) for f in faces]
    if all(c is None for c in circles):
        raise NotMeasurable(f"{name} is planar and its outline is not a circle, so it has no diameter or radius")
    odd = [f for f, c in zip(faces, circles) if c is None]
    if odd:  # some are circles, some not: say which are not, by where they are
        shown = ", ".join(f"({', '.join(f'{x:g}' for x in _round(list(centroid(f))))})mm" for f in odd[:3])
        more = f" and {len(odd) - 3} more" if len(odd) > 3 else ""
        raise NotMeasurable(
            f"{name}: some of its faces are planar and not circles ({len(odd)} of {len(faces)}, centred at "
            f"{shown}{more}), so it has no one diameter or radius; measure the circular ones alone")
    radii = sorted(r for r, _ in circles)
    distinct = [r for i, r in enumerate(radii) if i == 0 or r - radii[i - 1] > _TOL]
    if len(distinct) > 1:
        shown = ", ".join(str(Quantity(round(r, _DIGITS), "length")) for r in distinct)
        raise AmbiguousMeasure(f"{name} has flat circles of different radii: {shown}; measure one of them")
    centre = [sum(c[i] for _, c in circles) / len(circles) for i in range(3)]
    return radii[0], _round(centre)


def _axis(faces: list, name: str) -> tuple:
    """The one axis direction (up to sign) of a set of cylindrical faces."""
    axes = []
    for f in faces:
        d = BRepAdaptor_Surface(f).Cylinder().Axis().Direction()
        v = (d.X(), d.Y(), d.Z())
        first = next(c for c in v if abs(c) > _TOL)
        axes.append(tuple(-c for c in v) if first < 0 else v)  # one sign per axis
    distinct = _distinct(axes)
    if len(distinct) > 1:
        raise AmbiguousMeasure(f"{name} has cylinders with different axes: {', '.join(map(_vector_text, distinct))}")
    return distinct[0]


def _one_axis(cylinders: list, name: str) -> tuple[tuple, tuple]:
    """`(a point, the direction)` of the one axis a set of cylindrical faces turns about (each face's axis line
    within 1e-6mm of the first's), else `ambiguous-measure`."""
    direction = _axis(cylinders, name)
    first = BRepAdaptor_Surface(cylinders[0]).Cylinder().Axis().Location()
    p0 = (first.X(), first.Y(), first.Z())
    for face in cylinders[1:]:
        loc = BRepAdaptor_Surface(face).Cylinder().Axis().Location()
        d = [c - o for c, o in zip((loc.X(), loc.Y(), loc.Z()), p0)]
        along = _dot(d, direction)
        if math.dist(d, [along * c for c in direction]) > _TOL:
            raise AmbiguousMeasure(f"{name} has cylinders on different axes; measure one of them")
    return p0, direction


def _axis_line(faces: list, name: str) -> tuple[list, tuple]:
    """The axis of the cylindrical faces in `faces` (L1 `.axis`): its point nearest their centroid, and its
    direction (one sign per axis, as `angle()` reads it)."""
    cylinders = [f for f in faces if _surface_type(f) == GeomAbs_Cylinder]
    if not cylinders:
        raise NotMeasurable(f"{name} has no cylindrical face, so it has no axis")
    p0, direction = _one_axis(cylinders, name)
    _, centre = _surface(_compound(cylinders))
    t = _dot([c - o for c, o in zip(centre, p0)], direction)
    return _round([o + t * d for o, d in zip(p0, direction)]), direction


def _axis_lines(cylinders: list) -> list[tuple[tuple, tuple]]:
    """The distinct axis lines (a point, a direction) of a set of cylindrical faces: two agree when parallel and
    within 1e-6mm of each other."""
    lines = []
    for face in cylinders:
        axis = BRepAdaptor_Surface(face).Cylinder().Axis()
        p, d = axis.Location(), axis.Direction()
        point, direction = (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())
        for q, e in lines:
            gap = [a - b for a, b in zip(point, q)]
            if abs(abs(_dot(direction, e)) - 1) <= _TOL and math.dist(gap, [_dot(gap, e) * c for c in e]) <= _TOL:
                break
        else:
            lines.append((point, direction))
    return lines


def _full_turn(face) -> bool:
    """Whether a cylindrical face goes all the way round (a plain hole's wall), not an arc (a D-bore's)."""
    u0, u1, _, _ = BRepTools.UVBounds_s(face)
    return u1 - u0 >= 2 * math.pi - 1e-9


def _mixed_radius(faces: list, name: str) -> tuple[float, str, str, list | None]:
    """A face set's cylinders sharing one radius among other faces (a D-bore's arc, or a pattern of them, L1):
    `(radius, what was read, the rest, a point on the axis)`. What was read is `of its arc`, `of its arcs on 2
    axes` (a pattern), `of its cylinder`; the rest `1 flat face not counted` or `1 other face not counted`; the
    point is on their one axis at the arc's mid-height (None for several axes)."""
    cylinders = [f for f in faces if _surface_type(f) == GeomAbs_Cylinder]
    rest = [f for f in faces if _surface_type(f) != GeomAbs_Cylinder]
    if not cylinders:
        raise NotMeasurable(f"{name} is not cylindrical, so it has no diameter or radius")
    radius = _cylinders(cylinders, name)
    lines = _axis_lines(cylinders)
    noun = ("cylinder" if all(_full_turn(f) for f in cylinders) else "arc") + ("s" if len(cylinders) > 1 else "")
    of = f"of its {noun}" + (f" on {len(lines)} axes" if len(lines) > 1 else "")
    kind = "flat" if all(_surface_type(f) == GeomAbs_Plane for f in rest) else "other"
    point = _axis_line(cylinders, name)[0] if len(lines) == 1 else None
    return radius, of, f"{len(rest)} {kind} face{'' if len(rest) == 1 else 's'} not counted", point


def _nearest(a: str, b: str) -> str:
    """`nearest points on A and B`; after an edge or a corner (its own "and"), `..., and on B`."""
    if a.startswith("the ") and " and " in a:
        return f"nearest points on {a}, and on {b}"
    return f"nearest points on {a} and {b}"


def _reduces(found) -> bool:
    """Whether `target()` reduces `found` to its faces (L1): a feature or a feature-pattern instance, but not a
    datum, a cut or a meeting (each a `Feature` with its own measures and refusals)."""
    feature = found.feature if isinstance(found, FeatureInstance) else found
    return isinstance(found, (Feature, FeatureInstance)) and not isinstance(feature, (Datum, Cut, Meeting))


def _count_refusal(name: str, found: "Feature | FeatureInstance") -> str:
    """Why `<feature>.count` is refused (it would read as the pattern's instances, which `inspect` counts): the
    refusals a feature and an instance gave before L1 reduced them to their faces."""
    if isinstance(found, FeatureInstance):
        roles = ", ".join(f"{name}.{r}" for r in type(found.feature).ROLES)
        return f"{name} is a pattern instance; measure one of its faces: {roles}"
    roles = type(found).ROLES
    if found.pattern_count is not None:
        role = "top" if "top" in roles else "end" if "end" in roles else roles[0] if roles else "<role>"
        return (f"{name} is a feature, a pattern of {found.pattern_count} instances (inspect {name} lists them); "
                f"count counts faces: measure one of its faces, as in {name}.{role}.count")
    return f"{name} is a feature; measure one of its faces: {', '.join(f'{name}.{r}' for r in roles)}"

"""The helical machinery (G2a spec §1): true helices (a 2D line on a cylindrical surface, OCCT's own recipe and
build123d's `Edge.make_helix`), the straight spine of a twisted extrude, and (Task 2) the helical sweep with its
OCCT-043 clipping, volume guard and per-turn retry."""
import math

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_MakeWire, BRepBuilderAPI_Sewing,
    BRepBuilderAPI_Transform,
)
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.BRepTools import BRepTools
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line, Geom2d_TrimmedCurve
from OCP.GProp import GProp_GProps
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec

from aicad.kernel import ops
from aicad.kernel.explain import bounds
from aicad.kernel.faces import FaceKey, faces_of, is_valid, shells_of, solids_of, volume_props
from aicad.kernel.frames import Frame
from aicad.kernel.sketch import SketchFace
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def helix_wire(origin, axis, x_dir, radius: float, pitch: float, s0: float, s1: float, *, right: bool = True):
    """A helix of `pitch` (axial advance per turn, mm) at `radius` about the line through `origin` along `axis`,
    from axial position `s0` to `s1` (s1 > s0), at angle ±2π·s/pitch from `x_dir` (+ for a right hand, turning
    toward axis × x_dir). Built as a line on a `Geom_CylindricalSurface` whose x is turned to the start, so the
    2D line starts at U = 0, then given its 3D curve (`BRepLib.BuildCurves3d_s`, as build123d does)."""
    hand = 1.0 if right else -1.0
    start = hand * 2 * math.pi * s0 / pitch
    y_dir = _cross(axis, x_dir)
    x0 = tuple(math.cos(start) * a + math.sin(start) * b for a, b in zip(x_dir, y_dir))
    p0 = tuple(o + s0 * a for o, a in zip(origin, axis))
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(*p0), gp_Dir(*axis), gp_Dir(*x0)), radius)
    length = math.hypot(2 * math.pi, pitch) * (s1 - s0) / pitch
    line = Geom2d_TrimmedCurve(Geom2d_Line(gp_Pnt2d(0.0, 0.0), gp_Dir2d(hand * 2 * math.pi, pitch)), 0.0, length,
                               True)
    edge = BRepBuilderAPI_MakeEdge(line, surface).Edge()
    BRepLib.BuildCurves3d_s(edge, 1e-9, MaxSegment=2000)
    return BRepBuilderAPI_MakeWire(edge).Wire()


def straight_wire(origin, axis, length: float):
    """The segment from `origin` `length` along `axis`."""
    end = tuple(o + length * a for o, a in zip(origin, axis))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Pnt(*origin), gp_Pnt(*end)).Edge()).Wire()


MARGIN = 0.01  # mm: a helical tool stays this far inside the body's material along its axis (spec §1.2, OCCT-043)
VOLUME_TOL = 0.01  # of the tooth's volume: the guard's tolerance (spec §1.2)
SEW_TOL = 1e-6  # mm: a per-turn tool's turns are sewn at this tolerance (`_sewn`; an M10x30's sew at 1e-8 too)
FOLD = 0.1  # of a turn: a per-turn tool's last piece shorter than this joins the piece before it
# Sweep the tool into a body whole first, and per turn only on a guard failure: off, as the whole sweep meets
# OCCT-043 on any planar face it crosses inside the material (a shoulder, a counterbore's floor). Only the tests
# turn it on, to reach the retry with the kernel's own failures; in use the retry serves a first feature, swept
# whole as it meets no boolean (G2a Task 2 fix rounds 1 and 2).
WHOLE_FIRST = False


def meridian(frame: Frame) -> Frame:
    """The axial half-plane's frame: u the frame's u (the radius at angle 0), v its n (the axis), n = u × v."""
    return Frame(frame.origin, frame.u, frame.n, _cross(frame.u, frame.n))


def profile_area(sf: SketchFace, frame: Frame) -> tuple[float, float]:
    """The profile's area (mm²) and its centroid's radius (mm: its u in the half-plane)."""
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(sf.face, props)
    c = props.CentreOfMass()
    return props.Mass(), sum((p - o) * u for p, o, u in zip((c.X(), c.Y(), c.Z()), frame.origin, frame.u))


def _profile_height(sf: SketchFace, frame: Frame) -> float:
    """The profile's centroid along the axis (mm: its v in the half-plane, from the frame's origin)."""
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(sf.face, props)
    c = props.CentreOfMass()
    return sum((p - o) * n for p, o, n in zip((c.X(), c.Y(), c.Z()), frame.origin, frame.n))


def pappus(area: float, r_c: float, pitch: float, s0: float, s1: float, starts: int = 1) -> float:
    """The swept volume: area × centroid radius × the angle swept, 2π(s1 − s0)/pitch, per start."""
    return area * r_c * 2 * math.pi * (s1 - s0) / pitch * starts


def axial_range(body: TaggedShape, frame: Frame, r_lo: float, r_hi: float,
                span: tuple[float, float] | None = None) -> tuple[float, float] | None:
    """Where `body`'s material lies along the axis (`frame.n` through `frame.origin`; mm from the origin) within
    the annulus `r_lo`..`r_hi` the profile sweeps: the extent of body ∩ that tube (a boolean of a cylinder, not
    of a helical tool). The tube runs over `span` `(a, b)` (mm along n from the origin: a tapped hole's reach,
    G2a Task 4), else over the body's whole reach. None when they do not meet."""
    if span is None:
        x0, y0, z0, x1, y1, z1 = bounds(body.shape)
        reach = math.dist((x0, y0, z0), (x1, y1, z1)) + math.dist((x0, y0, z0), frame.origin) + 1.0
        start, height = -reach, 2 * reach
    else:
        start, height = span[0], span[1] - span[0]
    base = gp_Ax2(gp_Pnt(*(o + start * n for o, n in zip(frame.origin, frame.n))), gp_Dir(*frame.n))
    tube = BRepPrimAPI_MakeCylinder(base, r_hi, height).Shape()
    if r_lo > 1e-6:
        tube = BRepAlgoAPI_Cut(tube, BRepPrimAPI_MakeCylinder(base, r_lo, height).Shape()).Shape()
    common = BRepAlgoAPI_Common(body.shape, tube)
    if not common.IsDone() or not solids_of(common.Shape()):
        return None
    trsf = gp_Trsf()
    trsf.SetTransformation(frame.ax3())  # world -> the frame's (u, v, n)
    lo = bounds(common.Shape().Moved(TopLoc_Location(trsf)))
    return lo[2], lo[5]


def _compound(shapes):
    out = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


def _sewn(feature, pieces: list) -> tuple:
    """`(solid, caps)`: one start's sweeps `(solid, first cap, last cap)`, in order, as one solid: the pieces
    sewn along the caps where each meets the next (left out, so the solid has no inner faces; a compound of
    touching solids would keep them through the boolean, an argument group's solids never meeting each other),
    and `caps` the keys of its two end faces. One piece is itself."""
    if len(pieces) == 1:
        solid, first, last = pieces[0]
        return solid, {FaceKey(first), FaceKey(last)}
    inner = {FaceKey(f) for _, _, f in pieces[:-1]} | {FaceKey(f) for _, f, _ in pieces[1:]}
    sewing = BRepBuilderAPI_Sewing(SEW_TOL)
    for solid, _, _ in pieces:
        for face in faces_of(solid):
            if FaceKey(face) not in inner:
                sewing.Add(face)
    sewing.Perform()
    shells = shells_of(sewing.SewedShape())
    if len(shells) != 1 or sewing.NbFreeEdges() or sewing.NbMultipleEdges():
        raise KernelOpError(feature, "helical sweep failed: its turns did not sew into one closed shell")
    solid = BRepBuilderAPI_MakeSolid(shells[0]).Solid()
    if not is_valid(solid):
        raise KernelOpError(feature, "helical sweep failed: its sewn turns are not a valid solid")

    def sewn(face):
        return sewing.Modified(face) if sewing.IsModified(face) else face

    return solid, {FaceKey(TopoDS.Face(sewn(pieces[0][1]))), FaceKey(TopoDS.Face(sewn(pieces[-1][2])))}


def swept_tool(feature, sf: SketchFace, frame: Frame, pitch: float, right: bool, s0: float, s1: float, *,
               starts: int = 1, per_turn: bool = False, flank: str = "flank", ends: str = "ends",
               index: int | None = None) -> TaggedShape:
    """The profile `sf` (drawn in `meridian(frame)`: at angle 0, axial offset 0) swept along its helix from
    axial offset `s0` to `s1`: the copy at offset s is turned ±2π·s/pitch (right or left hand) and lifted s. One
    Frenet `MakePipeShell` per start (Frenet: a helix's normal points at its axis, so the profile stays in the
    axial half-plane), or with `per_turn` one per turn of each start (bd_warehouse's method, measured robust
    where one long sweep is not: G2a planning). Each sweep's two caps are `ends`, every other face `flank`: the
    role names given (a `Thread`'s caps are `flank` too, a tapped hole's every face `wall`), with `index` (a hole
    pattern's instance, G2a Task 4). A last piece shorter than `FOLD` of a turn is folded into the one before it.

    Each spine is the helix through the profile's centroid, lifted by its height along the axis (OCCT-044:
    `MakePipeShell` sweeps a lone profile from the spine point nearest it, so a profile drawn a turn or more up the
    axis from a spine at its frame's origin, as a worm's thread centred on its mid-length, swept from the wrong
    turn: the per-turn pieces then failed to sew). The screw motion is the same, so the solid is too."""
    hand = 1.0 if right else -1.0
    _, r_c = profile_area(sf, frame)
    lifted = tuple(o + _profile_height(sf, frame) * n for o, n in zip(frame.origin, frame.n))
    cuts = [s0]
    while per_turn and cuts[-1] + pitch < s1 - FOLD * pitch:
        cuts.append(cuts[-1] + pitch)
    cuts.append(s1)
    wire = BRepTools.OuterWire_s(sf.face)
    axis = gp_Ax1(gp_Pnt(*frame.origin), gp_Dir(*frame.n))
    solids, table = [], {}
    for k in range(starts):
        phase = 2 * math.pi * k / starts
        x_dir = tuple(math.cos(phase) * u + math.sin(phase) * v for u, v in zip(frame.u, frame.v))
        pieces = []
        for a, b in zip(cuts, cuts[1:]):
            turn, lift = gp_Trsf(), gp_Trsf()
            turn.SetRotation(axis, hand * 2 * math.pi * a / pitch + phase)
            lift.SetTranslation(gp_Vec(*(a * n for n in frame.n)))
            op = BRepOffsetAPI_MakePipeShell(helix_wire(lifted, frame.n, x_dir, r_c, pitch, a, b, right=right))
            op.SetMode(True)  # Frenet
            op.Add(BRepBuilderAPI_Transform(wire, lift.Multiplied(turn), True).Shape(), False, False)
            op.Build()
            if not op.IsDone() or not op.MakeSolid():
                raise KernelOpError(feature, "helical sweep failed: the sweep did not close into a solid")
            pieces.append((op.Shape(), TopoDS.Face(op.FirstShape()), TopoDS.Face(op.LastShape())))
        solid, caps = _sewn(feature, pieces)
        for f in faces_of(solid):
            table[FaceKey(f)] = frozenset({Tag(feature, ends if FaceKey(f) in caps else flank, index=index)})
        solids.append(solid)
    return TaggedShape(solids[0] if len(solids) == 1 else _compound(solids), TagTable(table), {})


def _material(body: TaggedShape, tool: TaggedShape, cut: bool, feature) -> float:
    """The material the boolean of `tool` with `body` must add (a fuse: vol(tool) − vol(body ∩ tool)) or remove
    (a cut: vol(body ∩ tool)), from a fresh `BRepAlgoAPI_Common` of the two: its own intersection, shared with
    nothing the boolean under test computed (a reading from the boolean's own pave filler moves with its errors:
    OCCT-043, G2a Task 2 fix round 1). Exact volumes (OCCT-029): the tool and the common are tooth-sized."""
    op = BRepAlgoAPI_Common(body.shape, tool.shape)
    if not op.IsDone():
        raise KernelOpError(feature, "volume guard: the material reading (the body's common with the tool) failed")
    inside = volume_props(op.Shape(), exact=True).Mass()
    return inside if cut else volume_props(tool.shape, exact=True).Mass() - inside


def _combine(body: TaggedShape | None, tool: TaggedShape, feature, cut: bool, expected: float | None,
             vt: float) -> tuple[TaggedShape, float]:
    """`(result, material)`: the boolean of `tool` with `body` (its own guard only `ops._require_within`: the
    result inside the body and tool; `_check` does the rest) and the material it should have added or removed:
    `expected` (a kit thread's analytic reading), else a fresh reading (`_material`), else with no body the
    tool itself (one solid: its turns are sewn, and a first feature has one start) and its own volume. A
    module-level seam, so a test can force a failure."""
    if body is None:
        return tool, vt

    def sound(before, tool_shape, after, feature_, what, pave=None):
        ops._require_within(before, tool_shape, after, feature_, what)

    result = ops.cut(body, tool, feature, sound=sound) if cut else ops.fuse(body, tool, feature, sound=sound)
    return result, expected if expected is not None else _material(body, tool, cut, feature)


def _check(body: TaggedShape | None, tool: TaggedShape, result: TaggedShape, cut: bool, vt: float, material: float,
           expected: float | None, feature) -> None:
    """The volume guard (spec §1.2): the tool's own volume is the profile's Pappus volume; the solid count is
    the body's; the material is within 0 to the whole tooth; the body changed by the material, within 1% of the
    analytic volume, and by something (both readings nothing is `no-effect`). The change is a difference of two
    exact body volumes (`EXACT_EPS`, 1e-10 of the body: 1e-7mm3 on a 1000mm3 part, against a tolerance of 1% of
    the tooth; OCCT-029's default accuracy would not do)."""
    tol = VOLUME_TOL * (expected if expected is not None else vt)
    swept = ops._guard_volume(tool.shape)
    if abs(swept - vt) > VOLUME_TOL * vt:
        raise KernelOpError(feature, f"volume guard: the swept tool is {swept:.4g}mm3, its profile sweeps "
                                     f"{vt:.4g}mm3 (Pappus)")
    if body is None:
        return
    if len(solids_of(result.shape)) != len(solids_of(body.shape)):
        raise KernelOpError(feature, f"volume guard: the result has {len(solids_of(result.shape))} solids, the "
                                     f"body had {len(solids_of(body.shape))}")
    if not -tol <= material <= vt + tol:
        raise KernelOpError(feature, f"volume guard: the material reading, {material:.4g}mm3, is outside 0 to the "
                                     f"tooth's {vt:.4g}mm3")
    before = volume_props(body.shape, exact=True).Mass()
    after = volume_props(result.shape, exact=True).Mass()
    change = before - after if cut else after - before
    if material <= ops._noise(vt) and abs(change) <= tol:
        what = ("cuts nothing: the swept tooth and the body share no material" if cut else
                "adds nothing: the swept tooth lies inside the body")
        raise KernelOpError(feature, f"helical sweep {what} (the body changed by {change:.3g}mm3, the material "
                                     f"reading is {material:.3g}mm3)", code="no-effect")
    if abs(change - material) > tol:
        raise KernelOpError(feature, f"volume guard: the body changed by {change:.4g}mm3, the tooth's material is "
                                     f"{material:.4g}mm3 (within {tol:.3g}mm3)")


# Retried after a guard or boolean failure (`join`); `no-effect` too, which is how OCCT-043's "the boolean left the
# body as it was" reads.
_RETRIED = ("feature-failed", "invalid-solid", "no-effect")


def join(body: TaggedShape | None, feature, build, *, cut: bool, vt: float,
         expected: float | None = None) -> TaggedShape:
    """`body` with the helical tool `build(per_turn)` fused (or cut), guarded (`_check`). Into a body the tool is
    built one turn per sweep, sewn (`per_turn`: G2a Task 2 fix round 1, as the sweep whole met OCCT-043 at 23 of
    24 phases on a shoulder and 24 of 24 on a counterbore floor), and tried once: a failure is final. The retry
    of spec §1.2 serves a first feature (no body, no boolean: the tool is the solid, swept whole first) and the
    tests (`WHOLE_FIRST`): on a guard or build failure (`feature-failed`, `invalid-solid`, `no-effect`) the tool
    is rebuilt per turn and tried once more. The last failure is `feature-failed` naming the guard and each
    attempt's readings, or the last attempt's own `invalid-solid` or `no-effect` (a tool that misses the body,
    or lies inside it)."""
    attempts = (False, True) if WHOLE_FIRST or body is None else (True,)
    failures = []
    for per_turn in attempts:
        try:
            tool = build(per_turn)
            result, material = _combine(body, tool, feature, cut, expected, vt)
            _check(body, tool, result, cut, vt, material, expected, feature)
        except KernelOpError as err:
            if err.code not in _RETRIED:
                raise
            failures.append((per_turn, err))
            continue
        ops._note_tool(feature, None, tool.shape)
        return result
    last = failures[-1][1]
    if last.code in ("invalid-solid", "no-effect"):
        raise last
    tried = "; ".join(f"{'per turn' if per_turn else 'swept whole'}: {err.message}" for per_turn, err in failures)
    raise KernelOpError(feature, f"helical sweep failed the volume guard (OCCT-043), {tried}")

"""The helical machinery (G2a spec §1): true helices (a 2D line on a cylindrical surface, OCCT's own recipe and
build123d's `Edge.make_helix`), the straight spine of a twisted extrude, and (Task 2) the helical sweep with its
OCCT-043 clipping, volume guard and per-turn retry."""
import math

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform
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
from aicad.kernel.faces import FaceKey, faces_of, solids_of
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


def meridian(frame: Frame) -> Frame:
    """The axial half-plane's frame: u the frame's u (the radius at angle 0), v its n (the axis), n = u × v."""
    return Frame(frame.origin, frame.u, frame.n, _cross(frame.u, frame.n))


def profile_area(sf: SketchFace, frame: Frame) -> tuple[float, float]:
    """The profile's area (mm²) and its centroid's radius (mm: its u in the half-plane)."""
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(sf.face, props)
    c = props.CentreOfMass()
    return props.Mass(), sum((p - o) * u for p, o, u in zip((c.X(), c.Y(), c.Z()), frame.origin, frame.u))


def pappus(area: float, r_c: float, pitch: float, s0: float, s1: float, starts: int = 1) -> float:
    """The swept volume: area × centroid radius × the angle swept, 2π(s1 − s0)/pitch, per start."""
    return area * r_c * 2 * math.pi * (s1 - s0) / pitch * starts


def axial_range(body: TaggedShape, frame: Frame, r_lo: float, r_hi: float) -> tuple[float, float] | None:
    """Where `body`'s material lies along the axis (`frame.n` through `frame.origin`; mm from the origin) within
    the annulus `r_lo`..`r_hi` the profile sweeps: the extent of body ∩ that tube (a boolean of a cylinder, not
    of a helical tool). None when they do not meet."""
    x0, y0, z0, x1, y1, z1 = bounds(body.shape)
    reach = math.dist((x0, y0, z0), (x1, y1, z1)) + math.dist((x0, y0, z0), frame.origin) + 1.0
    base = gp_Ax2(gp_Pnt(*(o - reach * n for o, n in zip(frame.origin, frame.n))), gp_Dir(*frame.n))
    tube = BRepPrimAPI_MakeCylinder(base, r_hi, 2 * reach).Shape()
    if r_lo > 1e-6:
        tube = BRepAlgoAPI_Cut(tube, BRepPrimAPI_MakeCylinder(base, r_lo, 2 * reach).Shape()).Shape()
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


def swept_tool(feature, sf: SketchFace, frame: Frame, pitch: float, right: bool, s0: float, s1: float, *,
               starts: int = 1, per_turn: bool = False) -> TaggedShape:
    """The profile `sf` (drawn in `meridian(frame)`: at angle 0, axial offset 0) swept along its helix from
    axial offset `s0` to `s1`: the copy at offset s is turned ±2π·s/pitch (right or left hand) and lifted s. One
    Frenet `MakePipeShell` per start (Frenet: a helix's normal points at its axis, so the profile stays in the
    axial half-plane), or with `per_turn` one per turn of each start (bd_warehouse's method, measured robust
    where one long sweep is not: G2a planning). Each sweep's two caps are `ends`, every other face `flank`."""
    hand = 1.0 if right else -1.0
    _, r_c = profile_area(sf, frame)
    cuts = [s0]
    while per_turn and cuts[-1] + pitch < s1 - 1e-9:
        cuts.append(cuts[-1] + pitch)
    cuts.append(s1)
    wire = BRepTools.OuterWire_s(sf.face)
    axis = gp_Ax1(gp_Pnt(*frame.origin), gp_Dir(*frame.n))
    solids, table = [], {}
    for k in range(starts):
        phase = 2 * math.pi * k / starts
        x_dir = tuple(math.cos(phase) * u + math.sin(phase) * v for u, v in zip(frame.u, frame.v))
        for a, b in zip(cuts, cuts[1:]):
            turn, lift = gp_Trsf(), gp_Trsf()
            turn.SetRotation(axis, hand * 2 * math.pi * a / pitch + phase)
            lift.SetTranslation(gp_Vec(*(a * n for n in frame.n)))
            op = BRepOffsetAPI_MakePipeShell(helix_wire(frame.origin, frame.n, x_dir, r_c, pitch, a, b, right=right))
            op.SetMode(True)  # Frenet
            op.Add(BRepBuilderAPI_Transform(wire, lift.Multiplied(turn), True).Shape(), False, False)
            op.Build()
            if not op.IsDone() or not op.MakeSolid():
                raise KernelOpError(feature, "helical sweep failed: the sweep did not close into a solid")
            solid = op.Shape()
            caps = {FaceKey(TopoDS.Face(op.FirstShape())), FaceKey(TopoDS.Face(op.LastShape()))}
            for f in faces_of(solid):
                table[FaceKey(f)] = frozenset({Tag(feature, "ends" if FaceKey(f) in caps else "flank")})
            solids.append(solid)
    return TaggedShape(solids[0] if len(solids) == 1 else _compound(solids), TagTable(table), {})


def _combine(body: TaggedShape | None, tool: TaggedShape, feature, cut: bool, expected: float | None,
             vt: float) -> tuple[TaggedShape, float]:
    """`(result, material)`: the boolean of `tool` with `body` and the material it should have added or
    removed: `expected` (a kit thread's analytic reading), else the boolean's own (`ops._require_sound`'s), else
    with no body the tool's own volume. A module-level seam, so a test can force a failure."""
    readings: list[float] = []

    def sound(before, tool_shape, after, feature_, what, pave=None):
        # the defect boolean is skipped: `_check` holds the body's change to the material instead (ops._require_sound)
        if expected is None:
            readings.append(ops._require_sound(before, tool_shape, after, feature_, what, pave, defect=False))

    if body is None:
        pieces = [TaggedShape(s, tool.table, {}) for s in solids_of(tool.shape)]
        result = pieces[0] if len(pieces) == 1 else ops.fuse(pieces[0], pieces[1:], feature)
        return result, vt
    result = ops.cut(body, tool, feature, sound=sound) if cut else ops.fuse(body, tool, feature, sound=sound)
    return result, expected if expected is not None else readings[-1]


def _check(body: TaggedShape | None, tool: TaggedShape, result: TaggedShape, cut: bool, vt: float, material: float,
           expected: float | None, feature) -> None:
    """The volume guard (spec §1.2): the tool's own volume is the profile's Pappus volume; the solid count is
    the body's; the body changed by the material (within 1% of the analytic volume), the material within 0 to
    the whole tooth."""
    tol = VOLUME_TOL * (expected if expected is not None else vt)
    swept = ops._guard_volume(tool.shape)
    if abs(swept - vt) > VOLUME_TOL * vt:
        raise KernelOpError(feature, f"volume guard: the swept tool is {swept:.4g}mm3, its profile sweeps "
                                     f"{vt:.4g}mm3 (Pappus)")
    if body is not None and len(solids_of(result.shape)) != len(solids_of(body.shape)):
        raise KernelOpError(feature, f"volume guard: the result has {len(solids_of(result.shape))} solids, the "
                                     f"body had {len(solids_of(body.shape))}")
    if not -tol <= material <= vt + tol:
        raise KernelOpError(feature, f"volume guard: the boolean's material reading, {material:.4g}mm3, is outside "
                                     f"0 to the tooth's {vt:.4g}mm3")
    before = 0.0 if body is None else ops._guard_volume(body.shape)
    after = ops._guard_volume(result.shape)
    change = before - after if cut else after - before
    if abs(change - material) > tol:
        raise KernelOpError(feature, f"volume guard: the body changed by {change:.4g}mm3, its tooth's material is "
                                     f"{material:.4g}mm3 (within {tol:.3g}mm3)")


def join(body: TaggedShape | None, feature, build, *, cut: bool, vt: float,
         expected: float | None = None) -> TaggedShape:
    """`body` with the helical tool `build(per_turn)` fused (or cut), guarded (`_check`). A guard or boolean
    failure (`feature-failed`, `invalid-solid`) rebuilds the tool one turn per solid and tries once more (spec
    §1.2); a second failure is `feature-failed` naming the guard and both readings, or the retry's own
    `invalid-solid` (a tool that does not touch the body)."""
    failures = []
    for per_turn in (False, True):
        tool = build(per_turn)
        try:
            result, material = _combine(body, tool, feature, cut, expected, vt)
            _check(body, tool, result, cut, vt, material, expected, feature)
        except KernelOpError as err:
            if err.code not in ("feature-failed", "invalid-solid"):
                raise
            failures.append(err)
            continue
        ops._note_tool(feature, None, tool.shape)
        return result
    if failures[-1].code == "invalid-solid":
        raise failures[-1]
    raise KernelOpError(feature, f"helical sweep failed the volume guard (OCCT-043), swept whole: "
                                 f"{failures[0].message}; per turn: {failures[1].message}")

"""Modelled threads in the kernel (G2a spec §2.2): an external `Thread` (a core and its tooth) and a tapped
hole's internal thread (the groove, then its countersinks). Both sweep the thread's outline with `helix`'s
machinery 0.01mm inside their stock and check the boolean against the analytic volume of the outline beyond the
core or bore (Pappus): the stock is a coaxial cylinder, so that volume is exact (G2a Decision 6). An external taper
(ISO 7-1's R, an NPT) is its cone alone, cosmetic, guarded by its frustum's volume (`join_cone`)."""
import math

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.errors import AicadError
from aicad.kernel import helix, ops
from aicad.kernel import op_guards
from aicad.kernel.faces import FaceKey, faces_of, volume_props
from aicad.kernel.frames import Frame
from aicad.kernel.nondestructive import nd_cut
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.process import process_of
from aicad.profile import active_profile
from aicad.refs.tags import Tag, TagTable
from aicad.thread.spec import FOOT, ThreadError, ThreadForm

PRINTED_THREAD_SMALL = "printed-thread-small"
# mm: how far under the core's radius a lead-in's cone starts at the end face. The first OCCT cuts whole: its cut of a
# cone from a helical tooth misses the tooth at some of these and not at others (OCCT-950), which the guard reads
UNDER = (0.05, 0.015, 0.03, 0.005)


def form_for(feature, *, external: bool, notes: list | None = None) -> ThreadForm:
    """`feature`'s thread as its part's process prints it; a refusal (`bad-thread`) at the feature's line, the M5
    warning a note there."""
    profile = active_profile()
    process = process_of(feature.owner, profile).value
    spec = feature.spec
    try:
        form = spec.form(external=external, process=process, profile=profile)
    except ThreadError as err:
        raise ThreadError(err.message, path=feature.path, source=feature._source) from None
    if form.warning is not None and notes is not None:
        notes.append((feature, PRINTED_THREAD_SMALL, form.warning))
    return form


def _tagged(shape, tag: Tag) -> TaggedShape:
    return TaggedShape(shape, TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(shape)}), {})


def _sweep(body, feature, frame: Frame, form: ThreadForm, lo: float, hi: float, *, cut: bool, flank: str,
           ends: str, index=None, record=None, analytic: bool = True) -> TaggedShape:
    """The outline swept along `frame`'s axis over [lo, hi] (already 0.01mm inside the stock), joined under the
    analytic guard: the outline's part beyond `form.root_r`, by Pappus. Without `analytic` (other material in
    the tooth's way) the guard takes `helix`'s fresh reading of the material instead."""
    spec = form.spec
    pitch = spec.pitch.value
    sketch = form.sketch
    try:
        sf = sketch_face(sketch.kind, sketch.dims, helix.meridian(frame), owner=str(feature))
    except AicadError as err:
        raise KernelOpError(feature, f"thread outline failed: {err.message}", code=err.code) from err
    v0, v1 = form.v_span
    s0, s1 = lo - v0, hi - v1
    area, r_c = helix.profile_area(sf, frame)
    out_area, out_rc = form.swept(form.root_r)
    vt = helix.pappus(area, r_c, pitch, s0, s1)
    expected = helix.pappus(out_area, out_rc, pitch, s0, s1)

    def build(per_turn: bool) -> TaggedShape:
        tool = helix.swept_tool(feature, sf, frame, pitch, spec.hand == "right", s0, s1, per_turn=per_turn,
                                flank=flank, ends=ends, index=index)
        if record is not None:
            record(tool)
        return tool

    return helix.join(body, feature, build, cut=cut, vt=vt, expected=expected if analytic else None)


def add_tooth(body: TaggedShape, feature, frame: Frame, form: ThreadForm, record, *,
              analytic: bool = True) -> TaggedShape:
    """A `Thread`'s tooth on its core: over [0.01, length - 0.01] of the core's own range. `analytic`: the core
    is the tooth's only stock, so what it adds is its Pappus volume beyond the core; else (a thread through a
    plate, whose tooth runs into the plate) the guard reads the material afresh (`helix._material`)."""
    return _sweep(body, feature, frame, form, helix.MARGIN, feature.length - helix.MARGIN, cut=False,
                  flank="flank", ends="flank", record=record, analytic=analytic)


def cone_radii(feature) -> tuple[float, float]:
    """A tapered `Thread`'s cone radii (mm) at its `start` (the large end, on the face it stands on) and its `end`
    (the small end, the pipe's end): the major diameter 1:16, `spec.major_d` at the gauge plane, `gauge_length` in
    from the end."""
    spec = feature.spec
    return spec.major_at(feature.length) / 2, spec.small_d.value / 2


def cone_angle(spec) -> float:
    """The cone's half angle (deg) from its axis: atan(taper / 2) (1:16 on diameter, 1.7899deg)."""
    return math.degrees(math.atan(spec.taper / 2))


def cone_volume(feature) -> float:
    """The frustum's analytic volume (mm3): pi L (R^2 + Rr + r^2) / 3."""
    big, small = cone_radii(feature)
    return math.pi * feature.length * (big * big + big * small + small * small) / 3


def join_cone(body: TaggedShape | None, cone: TaggedShape, feature, *, analytic: bool) -> TaggedShape:
    """A taper's cone fused to the body under the analytic guard: the cone's own volume its frustum's, and while
    nothing else lies in its way (`analytic`) the body grows by just that, within `helix.VOLUME_TOL` (a taper is
    cosmetic: no tooth, so the cone is the whole of what it adds)."""
    expected = cone_volume(feature)
    tol = helix.VOLUME_TOL * expected
    got = volume_props(cone.shape, exact=True).Mass()
    if abs(got - expected) > tol:
        raise KernelOpError(feature, f"volume guard: the taper's cone is {got:.4g}mm3, its frustum {expected:.4g}mm3")
    if body is None:
        return cone
    result = ops.fuse(body, cone, feature)
    if analytic:
        change = volume_props(result.shape, exact=True).Mass() - volume_props(body.shape, exact=True).Mass()
        if abs(change - expected) > tol:
            raise KernelOpError(feature, f"volume guard: the body grew by {change:.4g}mm3, the taper's cone is "
                                         f"{expected:.4g}mm3 (within {tol:.3g}mm3)")
    return result


def _cone_ring(base: Frame, at: float, direction: float, r_in: float, r_out: float, depth: float, proud: float):
    """The material outside a 45deg cone at axial position `at` of `base`'s axis, opening toward `direction`
    (+1: +n), from radius `r_in` at the face to `r_out` `depth` in: a cylinder starting `proud` outside the face
    less the cone, which starts 0.5mm outside it, or at its apex where that is nearer (a thread under about M1.5;
    primitives: no helical tool)."""
    n = tuple(direction * c for c in base.n)
    out = min(0.5, r_in)
    ax = gp_Ax2(gp_Pnt(*(o + (at - out * direction) * c for o, c in zip(base.origin, base.n))), gp_Dir(*n))
    at_cylinder = gp_Ax2(gp_Pnt(*(o + (at - proud * direction) * c for o, c in zip(base.origin, base.n))),
                         gp_Dir(*n))
    cylinder = BRepPrimAPI_MakeCylinder(at_cylinder, r_out + 0.5, depth + proud).Shape()
    cone = BRepPrimAPI_MakeCone(ax, r_in - out, r_in + depth, depth + out).Shape()
    return nd_cut(cylinder, cone).Shape()


def bevel(body: TaggedShape, feature, frame: Frame, form: ThreadForm, *, on_body: bool = False) -> TaggedShape:
    """A `Thread`'s 45deg lead-ins: at each end, everything outside the cone from `UNDER` the core's radius
    at the face to the crest, `bevel`. The cutter stands 0.5mm proud of a free end; at a start with the body's
    material under it (`on_body`: a head the thread stands on, `.on()` or `.at()`) it starts at the face, so it
    never grooves the body under the thread."""
    for at, direction, proud in ((0.0, 1.0, 0.0 if on_body else 0.5), (feature.length, -1.0, 0.5)):
        for under in UNDER:
            ring = _cone_ring(frame, at, direction, form.root_r - under, form.crest_r,
                              form.crest_r - form.root_r + under, proud)
            try:
                body = op_guards.cut(body, _tagged(ring, Tag(feature, "bevel")), feature)
                break
            except KernelOpError:
                if under == UNDER[-1]:
                    raise
    return body


def _countersink(result: TaggedShape, feature, frame: Frame, form: ThreadForm, at: float, direction: float,
                 index) -> TaggedShape:
    """A 90deg countersink at axial position `at`, opening toward `direction`: from radius crest + P at the face
    down to the bore, `seat` (G2a Decision 7: it removes the lip the inside-clipped thread leaves)."""
    mouth = form.crest_r + form.spec.pitch.value
    depth = mouth - form.root_r + 0.05
    n = tuple(direction * c for c in frame.n)
    origin = tuple(o + (at - 0.5 * direction) * c for o, c in zip(frame.origin, frame.n))
    cone = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(*origin), gp_Dir(*n)), mouth + 0.5, form.root_r - 0.05,
                                depth + 0.5).Shape()
    return op_guards.cut(result, _tagged(cone, Tag(feature, "seat", index=index)), feature)


def tapped_threads(result: TaggedShape, feature, form: ThreadForm, holes: list) -> TaggedShape:
    """Each tapped hole's internal thread, after its bore (`kernel.holes.spec_holes`): `holes` holds
    `(face frame, index, centre, length, blind)`, the hole along -n from `centre`, `length` its bore tool's
    reach. The groove runs over the material along the hole's axis (within `length`) less 0.01mm at each end,
    cut under the analytic guard (`bad-thread` when that is under two pitches: the thread does not fit its
    stock); then a countersink at the mouth and, through, at the far side. R2: `hole.tapped(thread_length=)` stops
    the thread that far from the mouth (the material's start along the axis), as `screw_fits` and `cnc-tap-depth`
    read it; the far side then has no thread to countersink."""
    pitch = form.spec.pitch.value
    thread = getattr(feature.spec, "thread_length", None)
    for f, index, centre, length, blind in holes:
        n = tuple(-c for c in f.n)
        frame = Frame(tuple(centre), f.u, helix._cross(n, f.u), n)
        found = helix.axial_range(result, frame, form.root_r - FOOT, form.crest_r, span=(0.0, length))
        lo, hi = (0.0, 0.0) if found is None else (max(found[0], 0.0), found[1])
        short = thread is not None and hi > lo + thread.value + 1e-9
        if short:
            hi = lo + thread.value
        if hi - lo < 2 * pitch - 1e-9:
            raise ThreadError(f"{form.spec.label} needs at least two pitches ({2 * pitch:g}mm) of material along "
                              f"its hole; the hole has {hi - lo:.3g}mm", path=feature.path, source=feature._source)
        result = _sweep(result, feature, frame, form, lo + helix.MARGIN, hi - helix.MARGIN, cut=True, flank="wall",
                        ends="wall", index=index)
        result = _countersink(result, feature, frame, form, lo, 1.0, index)
        if not blind and not short and hi < length - 1e-6:
            result = _countersink(result, feature, frame, form, hi, -1.0, index)
    return result

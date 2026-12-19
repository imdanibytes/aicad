"""A fastener's grip read from the build (hardware spec §2): `grip_ok(fastener)`'s measurer, and the placed fasteners'
axes the fab pack's screw rows leave to them.

Along the fastener's axis (its own +z, from its head's bearing face at z = 0) every other body below the checking
assembly is met with a thin ring round the axis: from just outside the fastener's body (a layer's hole, a washer's
bore, a nut's thread are wider) to its head's bearing radius. Each body the ring meets spans (t0, t1) along the axis;
a nut's t0 is the hex bolt's grip, and the far faces of the layers, washers and sleeves before it are its stack
(`aicad.parts.grip_rules.GripStack`). The layers that turn on a pivot's fastener are every one that is not hardware."""
import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf

from aicad.checks import FAIL, PASS
from aicad.core.units import mm
from aicad.kernel.evaluate import Built
from aicad.kernel.measure.base import _result
from aicad.kernel.nondestructive import nd_common

RING_IN = 0.05  # mm outside the fastener's body: where the ring starts (a clearance hole is wider still)
REACH = 2.0  # times the bolt's diameter past its end the ring reads (a nut half off its end is still found)
LEAST = 1e-4  # mm³: a common smaller than this is a touch, not a body on the axis


def _find(node: Built, part) -> Built | None:
    if node.part is part:
        return node
    for child in node.children.values():
        found = _find(child, part)
        if found is not None:
            return found
    return None


def _leaves(node: Built):
    if node.body is not None and node.part.kind != "tool":
        yield node
    for child in node.children.values():
        if child.part.kind != "tool":
            yield from _leaves(child)


def axis_of(built: Built) -> tuple[np.ndarray, np.ndarray]:
    """`(origin, unit direction)` of a placed fastener's own z, in the build's world."""
    trsf = built.placement if built.placement is not None else gp_Trsf()
    o = gp_Pnt(0, 0, 0).Transformed(trsf)
    z = gp_Pnt(0, 0, 1).Transformed(trsf)
    origin = np.array([o.X(), o.Y(), o.Z()])
    return origin, np.array([z.X(), z.Y(), z.Z()]) - origin


def _to_axis(origin, e) -> gp_Trsf:
    """The world-to-axis transform: `origin` to 0, `e` to +z."""
    t = gp_Trsf()
    t.SetTransformation(gp_Ax3(gp_Pnt(*origin), gp_Dir(*e)))
    return t


def _ring(r_in: float, r_out: float, t0: float, t1: float):
    outer = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, t0), gp_Dir(0, 0, 1)), r_out, t1 - t0).Shape()
    inner = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, t0 - 1), gp_Dir(0, 0, 1)), r_in, t1 - t0 + 2).Shape()
    cut = BRepAlgoAPI_Cut(outer, inner)
    cut.Build()
    return cut.Shape()


def _box(shape) -> tuple[float, ...] | None:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    if box.IsVoid():
        return None
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def spans(node: Built, fastener: Built, r_in: float, r_out: float, reach: float) -> list[tuple[Built, float, float]]:
    """`(built, t0, t1)` for every body below `node` (but the fastener) that the ring round the fastener's axis
    meets between t = 0 and `reach`, in order along the axis."""
    origin, e = axis_of(fastener)
    to_axis = _to_axis(origin, e)
    ring = _ring(r_in, r_out, 0.0, reach)
    rb = _box(ring)
    out = []
    for leaf in _leaves(node):
        if leaf is fastener or leaf.part is fastener.part:
            continue
        shape = BRepBuilderAPI_Transform(leaf.body.shape, to_axis, True).Shape()
        b = _box(shape)
        if b is None or b[0] > rb[3] or b[3] < rb[0] or b[1] > rb[4] or b[4] < rb[1] or b[2] > rb[5] or b[5] < rb[2]:
            continue
        common = nd_common(shape, ring).Shape()
        if _volume(common) < LEAST:
            continue
        cb = _box(common)
        out.append((leaf, cb[2], cb[5]))
    out.sort(key=lambda s: (s[1], s[2]))
    return out


def stack_of(node: Built, fastener: Built):
    """`(Stack, the spans read, the nut's Built or None)` for a placed fastener below `node`."""
    from aicad.parts import grip_rules as gr
    part = fastener.part
    spec = part.spec
    kind = gr.kind_of(spec)
    body = gr.body_d(spec)
    bearing = {"hex": lambda: (spec.form.dw if spec.form is not None and spec.form.dw else 0.9 * spec.head_d.value), "shoulder": lambda: spec.dk.value * 0.9,
               "chicago": lambda: spec.head_d.value * 0.9}.get(kind, lambda: spec.dk.value * 0.9)()
    length = part.length.value
    found = spans(node, fastener, body / 2 + RING_IN, max(bearing / 2, body / 2 + 0.5),
                  length + REACH * max(body, 1.0) + 10)
    nut = next(((b, t0, t1) for b, t0, t1 in found if getattr(b.part, "hardware_kind", "") == "nut"), None)
    end = nut[1] if nut is not None else length
    before = [(b, t0, t1) for b, t0, t1 in found if t0 < end - 1e-6 and (nut is None or b is not nut[0])
              and t1 > 1e-6]
    layers = [(b, t0, t1) for b, t0, t1 in before if getattr(b.part, "hardware_kind", "") == ""]
    last = max((t1 for _, _, t1 in before), default=0.0)
    if kind == "hex" and nut is not None:
        last = nut[1]
    stack = gr.GripStack(nut=None if nut is None else nut[1], nut_h=0.0 if nut is None else nut[0].part.spec.height.value,
                     last=last, turning=max((t1 for _, _, t1 in layers), default=None) if part.pivot else None,
                     play=float(part.play))
    if kind != "hex":  # a shoulder bolt's nut seats on its shoulder: its stack is what lies before
        last = max((t1 for _, _, t1 in before), default=0.0)
        stack = gr.GripStack(nut=stack.nut, nut_h=stack.nut_h, last=last, turning=stack.turning, play=stack.play)
    return stack, found, None if nut is None else nut[0]


def run_grip(node: Built, decl, call):
    """`grip_ok(fastener)`'s measurer (`aicad.checks.Measured`)."""
    from aicad.parts import grip_rules as gr

    fastener = _find(node, decl.fastener)
    if fastener is None:
        return _result(node, decl, FAIL, f"{decl.label}: {decl.fastener.path} is not below {node.part.path}, which "
                                         f"checks it: yield grip_ok(...) from an assembly it is in",
                       code="not-measurable")
    stack, found, _ = stack_of(node, fastener)
    part = fastener.part
    v = gr.judge(part.spec, part.length.value, stack, part.pivot)
    passed = "; ".join(f"{_short(node, b.part.path)} {t0:.2f} to {t1:.2f}" for b, t0, t1 in found
                       if t0 < (stack.nut or stack.last) + 1e-6)
    message = f"{decl.label}: {v.message}" + (f" (on its axis from its head's face: {passed}mm)" if passed else "")
    origin, _ = axis_of(fastener)
    return _result(node, decl, PASS if v.ok else FAIL, message, v.grip * mm, None, location=tuple(origin),
                   code=None if v.ok else "grip")


def _short(node: Built, path: str) -> str:
    root = node.part.path
    return path[len(root) + 1:] if path.startswith(root + ".") else path


def placed_axes(root: Built) -> list[tuple[np.ndarray, np.ndarray, float, str]]:
    """`(origin, unit axis, length, path)` of every placed fastener part below `root` (a bolt with its nut is a placed
    part, so the fab pack's screws inferred from holes on its axis are its, not more screws)."""
    from aicad.core.part_fields import optional

    out = []

    def walk(node):
        if optional(node.part, "hardware_kind") == "fastener" and node.body is not None:
            o, e = axis_of(node)
            out.append((o, e / np.linalg.norm(e), float(node.part.length.value), node.part.path))
        for child in node.children.values():
            walk(child)

    walk(root)
    return out


def on_placed(point, axis, placed, tol: float = 0.2) -> str | None:
    """The path of the placed fastener (`placed_axes`) a screw entering at `point` along `axis` (world) lies on, within
    its length; None for none."""
    p, a = np.asarray(point, float), np.asarray(axis, float)
    for o, e, length, path in placed:
        if abs(abs(float(a @ e)) / (np.linalg.norm(a) or 1.0)) < 0.999:
            continue
        w = p - o
        t = float(w @ e)
        if np.linalg.norm(w - t * e) <= tol and -tol <= t <= length + tol:
            return path
    return None

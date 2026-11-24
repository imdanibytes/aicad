"""How a build order's sweep reads a unit's body (`_envelope`: a modelled thread filled to a tube, a coil spring as the
tube it fills, `_tube`), and a made screw in the tapped hole of its thread (`_thread_pair`, `_threaded`): the guide
`kernel.states.guides` unscrews it along. Out of `kernel.states` (its size)."""
import math

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.core.part_fields import optional
from aicad.core.units import as_mm as _mm
from aicad.core.vec import dot as _dot
from aicad.kernel.access import _turn
from aicad.kernel.nondestructive import nd_cut, nd_fuse

TUBE_IN = 0.05  # mm: a thread's envelope reaches this far inside its minor diameter, into the part's own body


def _envelope(unit, shape):
    """`shape` as a sweep reads `unit`: a part with a modelled `Thread` (the vise's lead screw) with each thread filled
    to a tube from its minor diameter to its major over its length, made once and kept on the unit. The tooth is a helical sweep:
    each step's cut against it took seconds, and a lead screw sliding along its bore and nut is stepped and cut its
    whole way out. The cylinder holds every tooth, so the sweep reads no less than the thread. A part that gives a
    `sweep_tube()` (`(inner radius, outer radius, length)` mm along its own +z from its origin: a coil spring, GitHub
    #68) is read as that tube in its place."""
    from aicad.thread.kernel.thread_checks import _direction
    from aicad.thread.feature import Thread

    tube_of = optional(unit.part, "sweep_tube")
    if callable(tube_of):
        found = unit.__dict__.get("_sweep_envelope")
        if found is None:
            inner, outer, length = tube_of()
            found = _tube(unit.to_world((0.0, 0.0, 0.0)), _turn((0.0, 0.0, 1.0), unit.placement), inner, outer, length)
            unit.__dict__["_sweep_envelope"] = found
        return found
    threads = [f for f in getattr(unit.part, "features", ()) if isinstance(f, Thread)]
    if not threads or not hasattr(unit, "drilled"):
        return shape
    found = unit.__dict__.get("_sweep_envelope")  # the unit's own shape each time: `Built.shape` is made anew
    if found is not None:
        return found
    out = shape
    for t in threads:
        frame = unit.drilled.get((t, None))
        if frame is None:
            continue
        o, d = unit.to_world(frame.origin), _direction(unit, frame.n)
        axis = gp_Ax2(gp_Pnt(*map(float, o)), gp_Dir(*map(float, d)))
        cyl = BRepPrimAPI_MakeCylinder(axis, _mm(t.spec.major_d) / 2, _mm(t.length)).Shape()
        # a tube from the thread's minor diameter out, not a solid: a thread on a hollow part (the valve's body round
        # its bore) leaves the bore open to what slides through it
        core = BRepPrimAPI_MakeCylinder(axis, _mm(t.spec.minor_d) / 2 - TUBE_IN, _mm(t.length)).Shape()
        cut = nd_cut(cyl, core)
        if cut.IsDone():
            cyl = cut.Shape()
        op = nd_fuse(out, cyl)
        if op.IsDone():
            out = op.Shape()
    unit.__dict__["_sweep_envelope"] = out
    return out


def _tube(origin, axis, inner: float, outer: float, length: float):
    """A tube along `axis` from `origin` (world): the solid a coil spring is swept as (`_envelope`)."""
    ax = gp_Ax2(gp_Pnt(*map(float, origin)), gp_Dir(*map(float, axis)))
    found = BRepPrimAPI_MakeCylinder(ax, outer, length).Shape()
    if inner > 0:
        cut = nd_cut(found, BRepPrimAPI_MakeCylinder(ax, inner, length).Shape())
        if cut.IsDone():
            found = cut.Shape()
    return found


def _threaded(a, b) -> tuple | None:
    """The world axis of `_thread_pair(a, b)` (a made screw in its tapped hole), else None."""
    pair = _thread_pair(a, b)
    return None if pair is None else pair[0]


def _thread_pair(a, b) -> tuple | None:
    """`(world axis, the screw unit)` of a modelled `Thread` of one of `a` and `b` in a tapped `Holes` of the other on
    the same thread (designation and hand), its hole coaxial with it as `threads_mate` holds them and its mouth within
    the thread's length and the hole's depth of the thread's start along the axis (a part may carry two threads on one
    axis, as the valve's bonnet does): a made lead screw in its nut, which a turn of the screw takes it out of along
    that axis (the vise's screw in its jaw); else None."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import _off_axis, _world, hole_axes
    from aicad.thread.kernel.thread_checks import COAXIAL, PARALLEL as COAX, _direction
    from aicad.thread import mate_fault, thread_of
    from aicad.thread.feature import Thread

    for screw, nut in ((a, b), (b, a)):
        threads = [f for f in screw.part.features if isinstance(f, Thread)]
        taps = [f for f in nut.part.features
                if isinstance(f, Holes) and f.spec is not None and f.spec.purpose == "tapped"] if threads else []
        for t in threads:
            frame = screw.drilled.get((t, None)) if hasattr(screw, "drilled") else None
            if frame is None:
                continue
            sp, sd = screw.to_world(frame.origin), _direction(screw, frame.n)
            for h in taps:
                try:
                    hs = h.spec.thread_spec if h.spec.thread_spec is not None else thread_of(h.spec.item)
                except Exception:  # noqa: BLE001 (a tapped hole with no thread aicad can name: not this pair)
                    continue
                if mate_fault(t.spec, hs) is not None:
                    continue
                reach = _mm(t.length) + (_mm(h.depth) if getattr(h, "depth", None) is not None else math.inf)
                for ax in hole_axes(nut, h):
                    hp, hd, _ = _world(nut, ax)
                    if abs(_dot(sd, hd)) >= COAX and _off_axis(sp, sd, hp) <= COAXIAL + 1e-9:
                        n = math.sqrt(_dot(sd, sd))
                        u = tuple(c / n for c in sd)
                        if abs(sum((p - q) * c for p, q, c in zip(hp, sp, u))) <= reach + 1e-6:
                            return u, screw
    return None


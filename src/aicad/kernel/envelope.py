"""How a build order's sweep reads a unit's body (`_envelope`: a modelled thread filled to a tube, a coil spring as the
tube it fills, `_tube`; a retaining ring held open or closed on its way, `sprung`). Out of `kernel.states` (its size); a made screw in its tapped hole is a thread relation
(`kernel.related.screwed`)."""
from dataclasses import replace

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.core.part_fields import optional
from aicad.core.units import as_mm as _mm
from aicad.kernel.access import _turn
from aicad.kernel.common import bnd_box
from aicad.kernel.nondestructive import nd_cut, nd_fuse
from aicad.thread.kernel.threads import cone_radii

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
        length = _mm(t.length)
        big, small = cone_radii(t) if t.spec.tapered else (_mm(t.spec.major_d) / 2,) * 2
        crest = (BRepPrimAPI_MakeCone(axis, big, small, length) if big != small
                 else BRepPrimAPI_MakeCylinder(axis, big, length)).Shape()
        # a tube from the thread's minor diameter out, not a solid: a thread on a hollow part (the valve's body round
        # its bore) leaves the bore open to what slides through it
        core = BRepPrimAPI_MakeCylinder(axis, _mm(t.spec.minor_d) / 2 - TUBE_IN, length).Shape()
        out = nd_fuse(out, nd_cut(crest, core).Shape()).Shape()
    unit.__dict__["_sweep_envelope"] = out
    return out


def sprung(body):
    """`body` (a `kernel.states._Body`) of a retaining ring (`sprung-ring`, `aicad.traits`) as it is held on its way to
    its groove or out of it: its `sprung_tube()` (`(inner radius, outer radius, length)` mm along its own +z), made
    once and kept on the unit."""
    unit = body.unit
    tube = unit.__dict__.get("_sprung")
    if tube is None:
        tube = _tube(unit.to_world((0.0, 0.0, 0.0)), _turn((0.0, 0.0, 1.0), unit.placement), *unit.part.sprung_tube())
        unit.__dict__["_sprung"] = tube
    placed = tube if body.trsf is None else tube.Moved(TopLoc_Location(body.trsf))
    return replace(body, shape=placed, box=bnd_box(placed), base=tube)


def _tube(origin, axis, inner: float, outer: float, length: float):
    """A tube along `axis` from `origin` (world): the solid a coil spring is swept as (`_envelope`)."""
    ax = gp_Ax2(gp_Pnt(*map(float, origin)), gp_Dir(*map(float, axis)))
    found = BRepPrimAPI_MakeCylinder(ax, outer, length).Shape()
    if inner > 0:
        found = nd_cut(found, BRepPrimAPI_MakeCylinder(ax, inner, length).Shape()).Shape()
    return found

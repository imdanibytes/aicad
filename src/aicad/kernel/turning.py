"""The line a part turns about, read off its body (`turn_line`): a turned or gear part's on its lathe, a wound part's on
its mandrel. Whoever asks what turns (the turning, gear and winding lints, a hole's edge distance, the blank) asks here."""
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import (GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_SurfaceOfRevolution,
                         GeomAbs_Torus)

from aicad.kernel.faces import FaceKey, area, faces_of, plane_normal
from aicad.process import declared_value, turn_axis_of

PARALLEL = 1 - 1e-6  # |cos| of two directions this close: the same line's
ON_AXIS = 0.01  # mm: an axis or a centre this near the turn axis is on it
AXES = {GeomAbs_Cylinder: lambda s: s.Cylinder().Axis(), GeomAbs_Cone: lambda s: s.Cone().Axis(),
        GeomAbs_Torus: lambda s: s.Torus().Axis(), GeomAbs_SurfaceOfRevolution: lambda s: s.AxeOfRevolution()}


@dataclass(frozen=True, eq=False)
class TurnLine:
    """The line along the unit vector `d` through `o`, its point nearest the part's origin (so `p @ d` is how far along
    it a point `p` lies)."""

    d: np.ndarray
    o: np.ndarray

    @classmethod
    def through(cls, d, p) -> "TurnLine":
        d = np.array(d, float) / float(np.linalg.norm(d))
        return cls(d, p - float(p @ d) * d)

    def out(self, p) -> np.ndarray:
        """From the line straight out to the point (or points) `p`."""
        q = p - self.o
        return q - np.multiply.outer(q @ self.d, self.d)

    def off(self, p) -> float:
        return float(np.linalg.norm(self.out(p)))

    def holds(self, p, d) -> bool:
        """Whether the line through `p` along `d` is this one."""
        return abs(float(d @ self.d)) > PARALLEL and self.off(p) < ON_AXIS

    def __str__(self) -> str:
        said = "(" + ", ".join(f"{c:g}" for c in self.d) + ")"
        for i, name in enumerate("xyz"):
            if abs(self.d[i]) > 1 - 1e-9:
                said = f"{'+' if self.d[i] > 0 else '-'}{name}"
        away = float(np.linalg.norm(self.o)) >= ON_AXIS
        return said + (" through (" + ", ".join(f"{round(c, 3) + 0.0:g}" for c in self.o) + ")mm" if away else "")


def turn_line(node, profile) -> TurnLine:
    """The line `node`'s part turns about, made once: its turn axis (`aicad.process.turn_axis_of`) through its origin where
    any round face lies about that; else, for a part drawn where it goes (#328: a throttle's shaft), the line most of
    its round faces lie about, by area, along the `turn_axis` its class sets where one does."""
    if "_turn_line" not in node.__dict__:
        node.__dict__["_turn_line"] = _found(node, profile)
    return node.__dict__["_turn_line"]


def _found(node, profile) -> TurnLine:
    own = TurnLine.through(turn_axis_of(node.part, profile).value, np.zeros(3))
    set_ = declared_value(node.part, "turn_axis")[1] is not None
    lines: list = []  # [line, the area about it]
    for f in faces_of(node.local_body.shape):
        axis = _axis(BRepAdaptor_Surface(f))
        if axis is None:
            continue
        if own.holds(*axis):
            return own
        if set_ and abs(float(axis[1] @ own.d)) <= PARALLEL:
            continue
        found = next((x for x in lines if x[0].holds(*axis)), None)
        if found is None:
            d = axis[1] if float(axis[1][np.argmax(np.abs(axis[1]))]) > 0 else -axis[1]
            found = [TurnLine.through(own.d if set_ else d, axis[0]), 0.0]
            lines.append(found)
        found[1] += area(f)
    return max(lines, key=lambda x: x[1])[0] if lines else own


def _axis(s) -> tuple[np.ndarray, np.ndarray] | None:
    """`(a point on it, its direction)` of the axis the surface `s` is turned round; None for one with none, or any (a
    sphere)."""
    if s.GetType() not in AXES:
        return None
    axis = AXES[s.GetType()](s)
    o, d = axis.Location(), axis.Direction()
    return np.array((o.X(), o.Y(), o.Z())), np.array((d.X(), d.Y(), d.Z()))


def turned(face, line: TurnLine, node) -> bool:
    """Whether a lathe turns `face` about `line`: a plane square to it, a cylinder or a cone on it, a sphere or a torus
    centred on it, a curve revolved about it (a `Revolve` of a spline: the COPV's domes), or a modelled `Thread`'s face
    (single-point cut on its axis). The winding lint reads it too."""
    from aicad.thread import Thread

    if any(isinstance(t.feature, Thread) for t in node.local_body.table.faces.get(FaceKey(face), ())):
        return True  # its tooth's flanks and run-out ends: single-point cut as the part turns
    s = BRepAdaptor_Surface(face)
    if s.GetType() == GeomAbs_Plane:
        return abs(float(np.array(plane_normal(face)) @ line.d)) > PARALLEL
    if s.GetType() == GeomAbs_Sphere:
        c = s.Sphere().Location()
        return line.off(np.array((c.X(), c.Y(), c.Z()))) < ON_AXIS
    axis = _axis(s)
    return axis is not None and line.holds(*axis)

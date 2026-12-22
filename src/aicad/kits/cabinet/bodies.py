"""The cabinet kit's parts (`aicad.kits.cabinet`): `Cabinet` (an assembly: the `Carcass`, its `DoorFrame`, the `Door`
on its hinges, and an `CableEntry` or `FilterVent` for each opening) and the parts inside it, each built from a `ShellSpec`
(`aicad.kits.cabinet.spec`) in the shell's own axes.

The door's parts are built in the door's axes: the shell's moved to the hinge axis (`ShellSpec.hinge_axis`), so the
`Door` turns about its own z by the shell's `door_angle` (0 shut, outward as it grows). A `Gasket` is drawn as it is
fitted (compressed to the gap its design leaves it), its free height and range its catalogue row's:
`cabinet.sealed_ok` measures the gap the model leaves it.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.checks import no_interference
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude
from aicad.core.part import Assembly, Part
from aicad.kits.sheet.features import Corner, Flange
from aicad.core.sketch import Sketch
from aicad.core.units import Angle, Length, Quantity, SignedLength, deg, mm
from aicad.kits.cabinet.rows import DOOR_GASKET, BrushRow, GasketRow, GlandRow
from aicad.kits.cabinet.spec import (
    AXIS,
    FRAME_FLANGE,
    HINGE_R,
    EntrySpec,
    ShellSpec,
    VentSpec,
    cut_size,
    shell,
)
from aicad.kits.devices import (
    CableGland,
    EarthStud,
    GlandNut,
)
from aicad.parts import Cable

_SAMPLE = shell((400 * mm, 300 * mm, 350 * mm))
_ENTRY = EntrySpec("entry", "bottom", (0.0, 0.0), GlandRow("gland", 16.2, (4.0, 10.0), DOOR_GASKET.source))
HINGE_LEN = 60.0  # mm: each hinge's knuckle, both halves
HINGE_LEAF = (20.0, 2.0)  # mm: each leaf's width from the axis and its thickness
HINGE_IN = 40.0  # mm: each hinge's end in from the door's top or bottom edge
GLAND_PROUD = 26.0  # mm: the M16 gland's dome over its panel (LAPP's 34mm overall less its 8mm thread)
LANE_R = 3.0  # mm: a sleeved gland's lanes on a circle this far from its axis (inside its 4 to 10mm range)
STRAP = "H07V_K_25_GNYE"  # the door's bonding strap: a 2.5mm² green-yellow single core (IEC 60204-1 8.2.2's least)
LUG = "RING_M5"  # its ring lugs on the two M5 studs
HANDLE = (140.0, 14.0, 28.0, 12.0, 25.0)  # mm: the grip's length and diameter, its feet's height and diameter, its
                                           # axis in from the door's latch edge
DENSITY = {"polycarbonate": 1.20, "filter_fan": 0.45, "brush_plate": 2.6}  # g/cm³, typical: PC 1.20 (the makers'
# 1.19 to 1.21); a filter fan's about 0.8kg over its housing's 1.7 litres; a brush plate's steel frame and bristles


def _q(x: float) -> Quantity:
    return float(x) * mm


def _rect_on(at: tuple, normal, size: tuple, depth: float, *, cut: bool = False, round_: float | None = None):
    """An extrusion of a rectangle (or a circle `round_` across) on a frame at `at` (shell axes, mm) with `normal`."""
    frame = Datum.frame(at=tuple(_q(c) for c in at), normal=normal)
    sketch = Sketch.circle(_q(round_ / 2)) if round_ is not None else Sketch.rect(_q(size[0]), _q(size[1]))
    return frame, Extrude(sketch.on(frame), _q(depth), cut=cut)


class Carcass(Part):
    """The cabinet's body, bent from one blank of the shell's sheet: the back, the four walls bent forward from it
    (their corners closed, `Corner` overlapped, and welded or sealed as the spec says), each wall's front edge
    returned inward as a lip (the side lips stopping short of the top and bottom ones), every bend of the shell's
    `radius`; and the cut-out of each opening (a gland's hole, a brush plate's or a vent's square). Cabinet axes."""

    process = "sheet"
    material = "steel"
    designation = "cabinet body"
    spec: ShellSpec = _SAMPLE

    def build(self):
        s = self.spec
        W, D, H, T, R = s.W, s.D, s.H, s.t, s.radius
        b = s.bend
        self.back_plane = Datum.frame(at=(_q(0), _q(D / 2), _q(H / 2)), normal="-y")
        self.back = Extrude(Sketch.rect(_q(W - 2 * b), _q(H - 2 * b)).on(self.back_plane), _q(T))
        wall = _q(D - b)  # each wall's lip lands its outer face on the front plane, y = -D/2
        self.left = Flange(self.back.side["-u"], height=wall, toward=self.back.end, radius=_q(R))
        self.right = Flange(self.back.side["+u"], height=wall, toward=self.back.end, radius=_q(R))
        self.bottom = Flange(self.back.side["-v"], height=wall, toward=self.back.end, radius=_q(R))
        self.top = Flange(self.back.side["+v"], height=wall, toward=self.back.end, radius=_q(R))
        self.corner_tl = Corner(self.top, self.left)
        self.corner_tr = Corner(self.top, self.right)
        self.corner_bl = Corner(self.bottom, self.left)
        self.corner_br = Corner(self.bottom, self.right)
        fl, fr, fb, ft = s.frame
        self.lip_top = Flange(self.top.end, _q(ft), toward=self.top.inner, radius=_q(R))
        self.lip_bottom = Flange(self.bottom.end, _q(fb), toward=self.bottom.inner, radius=_q(R))
        # the side lips run between the top and bottom ones, 0.5mm clear of each: inset from the side wall's front
        # edge (which runs from the bottom wall's inside to the top wall's, Corner's 0.2mm short of each)
        ends = (_q(R + fb + 0.3), _q(R + ft + 0.3))
        self.lip_left = Flange(self.left.end, _q(fl), toward=self.left.inner, radius=_q(R), ends=ends, relief=_q(T))
        self.lip_right = Flange(self.right.end, _q(fr), toward=self.right.inner, radius=_q(R), ends=ends,
                                relief=_q(T))
        for o in s.openings:
            kind, size = cut_size(o)
            at = s.at_point(o.panel, o.at)
            frame, cut = _rect_on(at, AXIS[o.panel], size if kind == "rect" else (0, 0), T, cut=True,
                                  round_=size if kind == "circle" else None)
            setattr(self, f"{o.name}_at", frame)
            setattr(self, f"{o.name}_cut", cut)
        # the roof's inside face: what an enclosing assembly reads its contents' clearance to (a hot-clearance check)
        self.roof_at = Datum.frame(at=(_q(0), _q(0), _q(H - T)), normal="-z")
        self.port("roof", self.roof_at)
        self.allow("sheet-bend-order", reason="a cabinet body: bent on a panel bender (or its walls bent one by one "
                                              "and the corners welded), not on a press brake's straight punch")


class DoorFrame(Part):
    """The door's frame: a ring of the shell's sheet set back behind the lips, its front face the gap the door's
    gasket is compressed to behind the door's inside face, its four flanges bent back along the walls inside
    (`FRAME_FLANGE`: the seam's overlap, welded), its opening clear of the gasket's inner edge, its bends the shell's
    `radius` (the one radius: its edges show through the reveal). Cabinet axes."""

    process = "sheet"
    material = "steel"
    designation = "cabinet door frame"
    spec: ShellSpec = _SAMPLE

    def build(self):
        s = self.spec
        W, H, T = s.W, s.H, s.t
        r = s.radius  # its bends: the shell's one inside radius
        y = s.frame_y()
        pw, ph = W - 2 * T - 2 * (r + T), H - 2 * T - 2 * (r + T)
        self.plane = Datum.frame(at=(_q(0), _q(y), _q(H / 2)), normal="+y")
        self.plate = Extrude(Sketch.rect(_q(pw), _q(ph)).on(self.plane), _q(T))
        for key, name in (("-u", "side_a"), ("+u", "side_b"), ("-v", "foot"), ("+v", "head")):
            setattr(self, name, Flange(self.plate.side[key], height=_q(FRAME_FLANGE), toward=self.plate.end,
                                       radius=_q(r)))
        self.corner_a = Corner(self.head, self.side_a)
        self.corner_b = Corner(self.head, self.side_b)
        self.corner_c = Corner(self.foot, self.side_a)
        self.corner_d = Corner(self.foot, self.side_b)
        x0, x1, z0, z1 = s.frame_opening()
        self.opening_at, self.opening = _rect_on(((x0 + x1) / 2, y + T, (z0 + z1) / 2), "+y", (x1 - x0, z1 - z0), T,
                                                 cut=True)
        # its front face, the door gasket's seat: the gasket's gap is read from the door's inside face to it
        self.seat_at = Datum.frame(at=(_q(0), _q(y), _q(H / 2)), normal="-y")
        self.port("seat", self.seat_at)


def _door_local(s: ShellSpec, x: float, y: float) -> tuple:
    """A shell point's (x, y) in the door's axes: from its hinge axis."""
    hx, hy = s.hinge_axis()
    return (x - hx, y - hy)


class DoorLeaf(Part):
    """The door: a plate of the shell's sheet flush with the lips, its four edges bent back (the shell's `radius`
    inside: its outer edges are on show, the one radius) to stiffen it short of the frame, its corners closed; the
    window's opening cut through it. Door axes."""

    process = "sheet"
    material = "steel"
    designation = "cabinet door"
    spec: ShellSpec = _SAMPLE

    def build(self):
        s = self.spec
        T, r = s.t, s.radius
        x0, x1, z0, z1 = s.door_rect()
        (a, front), (b, _) = _door_local(s, x0, -s.D / 2), _door_local(s, x1, -s.D / 2)
        e = r + T  # the flanges' bends grow out of the plate's edges: the plate is that much inside the outline
        self.plane = Datum.frame(at=(_q((a + b) / 2), _q(front), _q((z0 + z1) / 2)), normal="+y")
        self.plate = Extrude(Sketch.rect(_q(b - a - 2 * e), _q(z1 - z0 - 2 * e)).on(self.plane), _q(T))
        # its inside face, which the door gasket bears from (the gasket's gap is read from it to the frame's seat)
        self.inside_at = Datum.frame(at=(_q((a + b) / 2), _q(front + T), _q((z0 + z1) / 2)), normal="+y")
        self.port("inside", self.inside_at)
        depth = T + s.door.design_gap - 1.0  # 1mm short of the frame
        if depth > e + 0.5:
            for key, name in (("-u", "edge_a"), ("+u", "edge_b"), ("-v", "edge_foot"), ("+v", "edge_head")):
                setattr(self, name, Flange(self.plate.side[key], height=_q(depth), toward=self.plate.end,
                                           radius=_q(r)))
            self.corner_a = Corner(self.edge_head, self.edge_a)
            self.corner_b = Corner(self.edge_head, self.edge_b)
            self.corner_c = Corner(self.edge_foot, self.edge_a)
            self.corner_d = Corner(self.edge_foot, self.edge_b)
        w = s.window_rect()
        if w is not None:
            (wa, _), (wb, _) = _door_local(s, w[0], 0.0), _door_local(s, w[1], 0.0)
            self.window_at, self.window_cut = _rect_on(((wa + wb) / 2, front + T, (w[2] + w[3]) / 2), "+y",
                                                       (wb - wa, w[3] - w[2]), T, cut=True)


class Gasket(Part):
    """A sealing strip laid in a closed loop on a face, its centreline the rectangle `x0`..`x1` by `z0`..`z1`, its
    base on the plane y = `plane`, pressed toward +y: `row` its catalogue row (width, free height, range). Drawn as
    fitted, `height` high (the gap its design leaves it); `cabinet.sealed_ok` reads the gap the model leaves.
    Bought (trait `seal`)."""

    process = "none"
    material = "rubber"
    traits = frozenset({"seal"})
    row: GasketRow = DOOR_GASKET
    x0: Length = -100 * mm
    x1: SignedLength = 100 * mm
    z0: Length = -100 * mm
    z1: SignedLength = 100 * mm
    plane: Length = 0 * mm
    height: Length = 6 * mm

    def build(self):
        b = self.row.width
        x0, x1, z0, z1 = (v.value for v in (self.x0, self.x1, self.z0, self.z1))
        y, h = self.plane.value, self.height.value
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        self.base, self.strip = _rect_on((cx, y, cz), "+y", (x1 - x0 + b, z1 - z0 + b), h)
        self.top_at, self.inside = _rect_on((cx, y + h, cz), "+y", (x1 - x0 - b, z1 - z0 - b), h, cut=True)


class Pane(Part):
    """The window's glazing, a sheet `spec.door.window.t` thick of its material (6mm polycarbonate by default),
    behind the door, the window gasket between them. Door axes. Bought, cut to size."""

    process = "none"
    material = "polycarbonate"
    designation = "cabinet window pane"
    spec: ShellSpec = _SAMPLE
    not_checked = ("how the pane is held to the door (clamp bars on studs): the model places it",)

    def own_density(self, name):
        return Quantity(DENSITY[name], "density") if name in DENSITY else None

    def build(self):
        s = self.spec
        w = s.door.window
        x0, x1, z0, z1 = s.pane_rect()
        (a, front), (b, _) = _door_local(s, x0, -s.D / 2), _door_local(s, x1, -s.D / 2)
        y = front + s.t + s.window_gap()
        self.body = Box(_q(abs(b - a)), _q(w.t), _q(z1 - z0)).at(_q((a + b) / 2), _q(y + w.t / 2), _q(z0))


class Window(Assembly):
    """The door's window: its `Pane` and the `Gasket` between it and the door's inside face, round its opening."""

    spec: ShellSpec = _SAMPLE

    def build(self):
        s = self.spec
        w = s.door.window
        self.pane = Pane(spec=s, colour=w.colour, designation=f"{w.t:g}mm {w.material} pane")
        if w.gasket is not None:
            x0, x1, z0, z1 = s.window_loop()
            (a, front), (b, _) = _door_local(s, x0, -s.D / 2), _door_local(s, x1, -s.D / 2)
            self.gasket = _gasket(w.gasket, min(a, b), max(a, b), z0, z1, front + s.t, s.window_gap())


class Handle(Part):
    """The door's handle: a grip on two feet on the door's face by its latch edge, its colour the spec's
    `handle_colour` (the brand's one accent). Door axes."""

    process = "none"
    material = "aluminium_6061"
    designation = "cabinet door handle"
    spec: ShellSpec = _SAMPLE
    not_checked = ("the latch the handle turns (a quarter-turn cam behind the door): not modelled",)

    def build(self):
        s = self.spec
        length, d, foot, fd, inset = HANDLE
        x0, x1, z0, z1 = s.door_rect()
        latch = x1 - inset if s.door.hand > 0 else x0 + inset
        x, front = _door_local(s, latch, -s.D / 2)
        zc = (z0 + z1) / 2
        span = length - 2 * fd
        self.grip_at, self.grip = _rect_on((x, front - foot - d / 2, zc - length / 2), "+z", (0, 0), length, round_=d)
        for i, dz in enumerate((-span / 2, span / 2)):
            frame, foot_ = _rect_on((x, front, zc + dz), "-y", (0, 0), foot + d / 2, round_=fd)
            setattr(self, f"foot_{i}_at", frame)
            setattr(self, f"foot_{i}", foot_)


class DoorHinge(Part):
    """A hinge's door half: its upper knuckle on the hinge axis and its leaf on the door's face. Door axes (the
    axis is the door's own z)."""

    process = "none"
    material = "steel"
    designation = "cabinet hinge (door half)"
    spec: ShellSpec = _SAMPLE
    z0: Length = 0 * mm

    def build(self):
        s = self.spec
        z, half = self.z0.value + HINGE_LEN / 2, HINGE_LEN / 2
        leaf, t = HINGE_LEAF
        self.knuckle = Cylinder(_q(HINGE_R), _q(half)).at(_q(0), _q(0), _q(z))
        x = s.door.hand * leaf / 2
        self.leaf = Box(_q(leaf), _q(t), _q(half)).at(_q(x), _q(HINGE_R - t / 2), _q(z))


class BodyHinge(Part):
    """A hinge's body half: its lower knuckle on the hinge axis and its leaf on the hinge side's lip. Cabinet axes."""

    process = "none"
    material = "steel"
    designation = "cabinet hinge (body half)"
    spec: ShellSpec = _SAMPLE
    z0: Length = 0 * mm

    def build(self):
        s = self.spec
        hx, hy = s.hinge_axis()
        z, half = self.z0.value, HINGE_LEN / 2
        leaf, t = HINGE_LEAF
        self.knuckle = Cylinder(_q(HINGE_R), _q(half)).at(_q(hx), _q(hy), _q(z))
        x = hx - s.door.hand * leaf / 2
        self.leaf = Box(_q(leaf), _q(t), _q(half)).at(_q(x), _q(hy + HINGE_R - t / 2), _q(z))


class Door(Assembly):
    """The cabinet's door, in its own axes (the hinge axis its z): the `DoorLeaf`, its `Gasket` on the inside face
    bearing on the door frame, its `Window`, `Handle` and the hinges' door halves. The `Cabinet` places it at the
    hinge axis, turned by `door_angle`."""

    spec: ShellSpec = _SAMPLE

    def build(self):
        s = self.spec
        d = s.door
        self.leaf = DoorLeaf(spec=s, colour=d.colour) if d.colour else DoorLeaf(spec=s)
        if d.gasket is not None:
            x0, x1, z0, z1 = s.door_gasket_loop()
            (a, front), (b, _) = _door_local(s, x0, -s.D / 2), _door_local(s, x1, -s.D / 2)
            self.gasket = _gasket(d.gasket, min(a, b), max(a, b), z0, z1, front + s.t, d.design_gap)
        if d.window is not None:
            self.window = Window(spec=s)
        if d.handle:
            self.handle = Handle(spec=s, colour=d.handle_colour) if d.handle_colour else Handle(spec=s)
        for name, z in zip(("hinge_low", "hinge_high"), _hinge_levels(s)):
            setattr(self, name, DoorHinge(spec=s, z0=_q(z)))
        self.port("inside", self.leaf.inside)
        if s.earth is not None:  # its earth stud, welded on its inside face by the hinge, the strap's door end
            sx, sz = s.door_stud()
            x, y = _door_local(s, sx, -s.D / 2 + s.t)
            self.earth_stud = EarthStud(designation="M5 earth stud, welded (the door's bond)").at(
                _q(x), _q(y), _q(sz), axis="+y")
            self.port("earth", self.earth_stud.pe)


def _gasket(row: GasketRow, x0, x1, z0, z1, plane, height) -> Gasket:
    return Gasket(row=row, x0=_q(x0), x1=_q(x1), z0=_q(z0), z1=_q(z1), plane=_q(plane), height=_q(height),
                  colour=row.colour, designation=row.name, bought_source=row.source)


def _hinge_levels(s: ShellSpec) -> tuple:
    _, _, z0, z1 = s.door_rect()
    return (z0 + HINGE_IN, z1 - HINGE_IN - HINGE_LEN)


class Brush(Part):
    """A brush entry plate (`BrushRow`): a steel frame over the panel's cut-out, outside, its slot closed by two
    nylon brush strips whose bristles meet down its middle (not drawn: a cable passes them). `lanes` cable ports
    each side, spread along the slot: `inside_<i>` 5mm inside the panel and `outside_<i>` 5mm out past the frame,
    both their n outward (a cable running out through it; order its ends from inside). Cabinet axes."""

    process = "none"
    material = "brush_plate"
    spec: ShellSpec = _SAMPLE
    entry: EntrySpec = _ENTRY
    not_checked = ("the brush strips' bristles, which close round the cables: not drawn",)

    def own_density(self, name):
        return Quantity(DENSITY[name], "density") if name in DENSITY else None

    def build(self):
        s, e = self.spec, self.entry
        row = e.row
        n = AXIS[e.panel]
        fl, fw, ft = row.frame
        self.frame_at, self.plate = _rect_on(s.at_point(e.panel, e.at), n, (fl, fw), ft)
        self.slot_at, self.slot = _rect_on(s.at_point(e.panel, e.at, ft), n, row.slot, ft, cut=True)
        k = e.lanes
        for i in range(k):
            du = (i - (k - 1) / 2) * row.slot[0] / k
            at = (e.at[0] + du, e.at[1])
            inner = Datum.frame(at=tuple(_q(c) for c in s.at_point(e.panel, at, -s.t - 5.0)), normal=n)
            outer = Datum.frame(at=tuple(_q(c) for c in s.at_point(e.panel, at, ft + 5.0)), normal=n)
            setattr(self, f"lane_in_{i}", inner)
            setattr(self, f"lane_out_{i}", outer)
            self.port(f"inside_{i}", inner)
            self.port(f"outside_{i}", outer)


class BlankingPlug(Part):
    """A blanking plug in a gland's bore (an M16 gland's 7.2mm bore closed). Gland axes."""

    process = "none"
    material = "nylon"
    designation = "blanking plug for an M16 gland"

    def build(self):
        self.body = Cylinder(_q(3.6), _q(20.0))


class CableEntry(Assembly):
    """A cable entry (`cabinet.entry(...)`): a gland and its locknut in the panel's hole (`GlandRow`: ports `inside`
    and `outside`, the gland's own `cable` and `out`, n outward; on a sleeved bundle, `inside_<i>` and `outside_<i>`
    for each lane, on a circle `LANE_R` round its axis, 5mm inside the panel and 5mm out past the gland's dome), or a
    `Brush` plate over its cut-out (`BrushRow`: ports `inside_<i>` and `outside_<i>`)."""

    spec: ShellSpec = _SAMPLE
    entry: EntrySpec = _ENTRY

    def build(self):
        s, e = self.spec, self.entry
        if isinstance(e.row, BrushRow):
            self.brush = Brush(spec=s, entry=e, designation=e.row.name, bought_source=e.row.source)
            for i in range(e.lanes):
                self.port(f"inside_{i}", getattr(self.brush, f"inside_{i}"))
                self.port(f"outside_{i}", getattr(self.brush, f"outside_{i}"))
            return
        x, y, z = (_q(c) for c in s.at_point(e.panel, e.at))
        axis = AXIS[e.panel]
        self.gland = CableGland(wall=_q(s.t)).at(x, y, z, axis=axis)
        self.nut = GlandNut(wall=_q(s.t)).at(x, y, z, axis=axis)
        if e.plugged:
            self.plug = BlankingPlug().at(x, y, z, axis=axis)
        if e.sleeve is None:
            self.port("inside", self.gland.cable)
            self.port("outside", self.gland.out)
            return
        n, k = AXIS[e.panel], e.lanes
        proud = GLAND_PROUD
        for i in range(k):
            a = 2 * math.pi * i / k
            du, dv = (LANE_R * math.cos(a), LANE_R * math.sin(a)) if k > 1 else (0.0, 0.0)
            at = (e.at[0] + du, e.at[1] + dv)
            inner = Datum.frame(at=tuple(_q(c) for c in s.at_point(e.panel, at, -s.t - 5.0)), normal=n)
            outer = Datum.frame(at=tuple(_q(c) for c in s.at_point(e.panel, at, proud + 5.0)), normal=n)
            setattr(self, f"lane_in_{i}", inner)
            setattr(self, f"lane_out_{i}", outer)
            self.port(f"inside_{i}", inner)
            self.port(f"outside_{i}", outer)


class FilterVent(Part):
    """A wall vent (`cabinet.vent(...)`, a `FanRow`): a filter fan's or an outlet grille's louvred frame on the
    panel's outer face over its cut-out, its gasket bearing round it, and its body through the cut-out inside (a
    fan's motor and the filter mat's housing). Cabinet axes. Bought."""

    process = "none"
    material = "filter_fan"
    spec: ShellSpec = _SAMPLE
    vent: VentSpec = VentSpec("vent", "right", (0.0, 0.0), None)  # type: ignore[arg-type]

    def own_density(self, name):
        return Quantity(DENSITY[name], "density") if name in DENSITY else None

    def build(self):
        s, v = self.spec, self.vent
        row = v.row
        n = AXIS[v.panel]
        side, ft = row.frame
        self.frame_at, self.grille = _rect_on(s.at_point(v.panel, v.at), n, (side, side), ft)
        self.body_at, self.housing = _rect_on(s.at_point(v.panel, v.at, -row.depth), n, (row.cut - 1, row.cut - 1),
                                              row.depth)


class Cabinet(Assembly):
    """A cabinet built from a `cabinet.shell(...)` spec: `body`, `frame` (the door frame), `door` (turned
    `door_angle` about its hinge axis: 0 shut), the hinges' body halves `hinge_low` and `hinge_high`, and each
    opening by its name (an `CableEntry` or a `FilterVent`). An entry's cable ports are forwarded as `<name>_in` and
    `<name>_out` (a gland) or `<name>_in_<i>` and `<name>_out_<i>` (a brush plate's or a sleeved gland's lanes); with
    the spec's `earth`, its `earth_stud` on the floor, the door's own, the strap between them (`door_bond`) and the
    port `earth` (the body stud's bond: cable it to the protective earth); `body`, `frame` and `door`
    are exported, so an enclosing assembly's checks reach them (`no_interference(self.shell.door, self.machine)`), and
    so are three faces: `roof` (the roof's inside), `door_inside` (the door's inside face) and `frame_seat` (the door
    frame's front face, the gasket's seat: a hot-clearance check between `self.shell.door_inside` and `self.shell.frame_seat`).
    Its own checks: the door clear of the body and the frame at its pose."""

    spec: ShellSpec = _SAMPLE
    door_angle: Angle = 0 * deg

    def build(self):
        s = self.spec
        self.body = Carcass(spec=s, colour=s.colour) if s.colour else Carcass(spec=s)
        self.frame = DoorFrame(spec=s)
        hx, hy = s.hinge_axis()
        self.door = Door(spec=s).at(_q(hx), _q(hy), _q(0), turn=-s.door.hand * self.door_angle)
        for name, z in zip(("hinge_low", "hinge_high"), _hinge_levels(s)):
            setattr(self, name, BodyHinge(spec=s, z0=_q(z)))
        for name in ("body", "frame", "door"):
            self.port(name, getattr(self, name))
        if s.earth is not None:  # the body's earth stud on the floor inside, and the strap across the hinge
            x, y, _ = s.at_point("bottom", s.earth)
            self.earth_stud = EarthStud(designation="M5 earth stud, welded (the body's bond)").at(
                _q(x), _q(y), _q(s.t), axis="+z")
            self.door_bond = Cable(STRAP, ends=(self.door.earth, self.earth_stud.pe), terminals=(LUG, LUG))
            self.port("earth", self.earth_stud.pe)
        # the faces an enclosing assembly measures to: the roof's inside, the door's inside and the frame's seat
        self.port("roof", self.body.roof)
        self.port("door_inside", self.door.inside)
        self.port("frame_seat", self.frame.seat)
        for o in s.openings:
            if isinstance(o, VentSpec):
                setattr(self, o.name, FilterVent(spec=s, vent=o, designation=o.row.name, bought_source=o.row.source))
                continue
            entry = CableEntry(spec=s, entry=o)
            setattr(self, o.name, entry)
            if o.laned:
                for i in range(o.lanes):
                    self.port(f"{o.name}_in_{i}", getattr(entry, f"inside_{i}"))
                    self.port(f"{o.name}_out_{i}", getattr(entry, f"outside_{i}"))
            else:
                self.port(f"{o.name}_in", entry.inside)
                self.port(f"{o.name}_out", entry.outside)

    def checks(self):
        yield no_interference(self.door, self.body)
        yield no_interference(self.door, self.frame)


__all__ = [
    "BlankingPlug",
    "BodyHinge",
    "Brush",
    "CableEntry",
    "Carcass",
    "Door",
    "DoorFrame",
    "DoorHinge",
    "DoorLeaf",
    "Cabinet",
    "FilterVent",
    "Gasket",
    "Handle",
    "Pane",
    "Window",
]

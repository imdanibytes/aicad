"""A router's frame parts (R1 spec §2): `Extrusion` (a Misumi T-slot profile: its outline, its slots as channels a
T-nut's core sits in, its tapped ends; in `holds` its catalog section, never a slice), `TNut`, `Bracket` and
`DragChain`. Pure Python."""
import math

from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, require
from aicad.core.xyz import xyz
from aicad.errors import caller_source
from aicad.hole import tapped
from aicad.parts.data import PartError, _maker_holes, _plain, _screw_hardware
from aicad.parts.frame_data import (HBLFSN5, HFS5_2020, HNTT5_5, IGUS_08_CHAINS, NUT_FREE, TAP_DEPTH, BracketSpec,
                                    ChainSpec, ExtrusionSpec, TNutSpec, bracket, drag_chain, extrusion, t_nut)


class Extrusion(Part):
    """A T-slot extrusion (`Extrusion("HFS5-2040", length=400*mm)`, Misumi): its section in the part's xy plane
    (`w` along x, `h` along y, centred on the z axis), along +z from z = 0 to `length`; each slot a channel `slot`
    wide and `slot_depth` deep (a `TNut`'s core sits in it), each module's bore tapped for its `tap` at each end, 15mm
    deep (Holes `end_a` at z = 0, `end_b` at `length`, one tap per module: a 2040's two, a 4040's four;
    `screw_fits(M5, 20*mm, through=self.plate.holes, into=self.beam.end_a)`, the plate's holes at the same centres).
    Ports `bottom` (z = 0, n −z), `top` (z = length, n +z), and a frame on each slot's
    mouth at the middle of its length, n out of it: `slot_x0` (+x side), `slot_y0` (+y side), `slot_-x0`, `slot_-y0`,
    numbered along the side (a T-nut's place: `joint(self.beam.slot_y0, self.nut.slot)`). In `holds` it is its
    catalog section (A, Ix, Iy and J, each named by its source: Misumi's J a labelled typical), never a slice of this
    body. Its material is an effective density (a spec of your own carries its own), so it weighs Misumi's kg/m."""

    process = "none"
    spec: ExtrusionSpec = HFS5_2020
    length: Length = 300 * mm

    def __init__(self, name=None, length=None, **params):
        if name is not None:
            params["spec"] = extrusion(name)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    @property
    def material(self) -> str:
        return self.spec.material

    def own_density(self, name: str):
        """The density of its spec's own material (an `ExtrusionSpec` of your own: its mass per metre over its
        section), for `aicad.process.material_of`; None for any other (a catalogue profile's is in `MATERIALS`)."""
        s = self.spec
        if name != s.material or not name.startswith("extrusion_custom_"):
            return None
        return Quantity(s.effective_density(), "density")

    def catalog_section(self) -> dict:
        """Its section as `holds` reads it (R1 spec §2): the catalog's area, second moments about its own x and y (mm⁴)
        and torsion constant, and its outline (`w`, `h`), in its own axes; `source` the section's (its area's) and
        `j_source` its J's, each a `Source`, or the spec's own text for a plain value."""
        s = self.spec
        own = s.source or "your own (no source given)"
        return {"area": s.area.value, "ix": s.ix.value, "iy": s.iy.value, "j": s.j.value, "w": s.w.value,
                "h": s.h.value, "source": getattr(s.area, "source", own), "j_source": getattr(s.j, "source", own)}

    def build(self):
        s = self.spec
        if not self.length.value > 0:  # audit m10: else the kernel's "Box dz" refuses it
            raise PartError(f"Extrusion(\"{s.name}\", length={self.length}): length= is its cut length, above zero: "
                            f"Extrusion(\"{s.name}\", length=400*mm)", source=caller_source())
        s.effective_density()  # a spec with no mass or no section is refused, naming the fields
        w, h, L = _plain(s.w), _plain(s.h), self.length
        self.body = Box(w, h, L)
        slot, depth = _plain(s.slot), _plain(s.slot_depth)
        names = {"+x": "x", "-x": "-x", "+y": "y", "-y": "-y"}
        counts: dict = {}
        for side, offset in s.slots():
            k = counts.get(side, 0)
            counts[side] = k + 1
            normal = side
            u = offset * mm
            sign = 1 if side.startswith("+") else -1
            if side.endswith("x"):
                centre = (sign * (w / 2 - depth / 2), u, L / 2)
                mouth = (sign * w / 2, u, L / 2)
                size = (depth, slot, L)
            else:
                centre = (u, sign * (h / 2 - depth / 2), L / 2)
                mouth = (u, sign * h / 2, L / 2)
                size = (slot, depth, L)
            name = f"slot_{names[side]}{k}"
            setattr(self, f"{name}_cut_frame", Datum.frame(at=(centre[0], centre[1], L), normal="+z"))
            setattr(self, f"{name}_cut", Extrude(Sketch.rect(size[0], size[1]).on(getattr(self, f"{name}_cut_frame")),
                                                 L, cut=True))
            setattr(self, f"{name}_frame", Datum.frame(at=mouth, normal=normal))
            self.port(name, getattr(self, f"{name}_frame"))
        taps = [xyz(x=x * mm, y=y * mm) for x, y in s.taps()]  # one per module's bore (audit I13)
        self.end_a = Holes(tapped(s.tap), _plain(TAP_DEPTH), at=taps).through(self.body.bottom)
        self.end_b = Holes(tapped(s.tap), _plain(TAP_DEPTH), at=taps).through(self.body.top)
        self.port("bottom", self.body.bottom, hardware=s)
        self.port("top", self.body.top)


class TNut(Part):
    """A T-nut in a T-slot (`TNut("HNTT5-5")`, Misumi): its core, top at z = 0 (the slot's mouth, flush), the rest
    below it in the slot, `length` along y; tapped for its `screw` from the top down to the slot's floor (its height
    and the slot's free depth under it, 6mm on an HNTT5: a screw longer than its grip and that bottoms out on the
    profile). Ports `slot` (the top, n −z: `joint(self.beam.slot_y0, self.nut.slot)` sets it in that slot, along the
    profile with `turn=`) and `screws` (the tapped hole, its hardware the screw); Holes `thread`
    (`screw_fits(M5, 10*mm, through=self.bracket.holes_a, into=self.nut.thread)`: a 4mm bracket leg and 6mm in it)."""

    process = "none"
    material = "steel"
    spec: TNutSpec = HNTT5_5

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = t_nut(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        h = _plain(s.height)
        self.body = Box(_plain(s.width), _plain(s.length), h).at(0 * mm, 0 * mm, -h)
        # audit C1: tapped to the slot's floor (the nut's height and the free depth under it), not through: a screw
        # past it bottoms out on the profile
        self.thread = Holes(tapped(s.screw), h + _plain(NUT_FREE)).through(self.body.top)
        self.mouth = Datum.frame(normal="-z")
        self.port("slot", self.mouth, hardware=s)
        self.port("screws", self.thread, hardware=s.screw)


class Bracket(Part):
    """A corner bracket (`Bracket("HBLFSN5")`, Misumi's allowable load, a typical envelope): an L, leg `a` along +x on
    z = 0 (its underside on one profile), leg `b` up +z at x = 0 (its back on the other), `width` along y, each
    `thickness` thick; each leg's holes for its `screw` drilled from inside the L, so the heads bear on it. Ports
    `face_a` (leg a's underside, n −z), `face_b` (leg b's back, n −x), `screws_a`, `screws_b` (each leg's holes, its
    hardware the screw); Holes `holes_a`, `holes_b` (`screw_fits(M5, 10*mm, through=self.bracket.holes_a,
    into=self.nut_a.thread)`). Misumi rates it, every hole
    screwed, at `spec.allowable` (1176N for an HBLFSN5); no maker gives its stiffness: brace a corner that must not
    rack."""

    process = "none"
    material = "aluminium_6061"
    spec: BracketSpec = HBLFSN5

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = bracket(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        L, W, t = _plain(s.leg), _plain(s.width), _plain(s.thickness)
        self.leg_a = Box(L, W, t).at(L / 2, 0 * mm, 0 * mm)
        self.leg_b = Box(t, W, L).at(t / 2, 0 * mm, 0 * mm)
        mid = (t + L) / 2
        across = [0 * mm] if s.holes == 1 else [-W / 4, W / 4]
        made = _maker_holes(s.screw, s.hole_d)
        self.inside_a = Datum.frame(at=(mid, 0 * mm, t), normal="+z")
        self.inside_b = Datum.frame(at=(t, 0 * mm, mid), normal="+x")
        self.holes_a = Holes(made, at=[xyz(x=mid, y=y) for y in across]).through(self.inside_a)
        self.holes_b = Holes(made, at=[xyz(y=y, z=mid) for y in across]).through(self.inside_b)
        self.face_a_frame = Datum.frame(at=(mid, 0 * mm, 0 * mm), normal="-z")
        self.face_b_frame = Datum.frame(at=(0 * mm, 0 * mm, mid), normal="-x")
        self.port("face_a", self.face_a_frame, hardware=s)
        self.port("face_b", self.face_b_frame)
        self.port("screws_a", self.holes_a, **_screw_hardware(s.screw))
        self.port("screws_b", self.holes_b, **_screw_hardware(s.screw))


class DragChain(Part):
    """A cable drag chain's loop (`DragChain("IGUS_08_20_R38", stroke=300*mm)`): its bend, a half ring of its outer
    section round its radius `r` (to its pitch line), in the xz plane: the lower run's end at the origin, the upper
    run's 2·r above it, both running off along -x, the bend bulging +x, `outer_w` wide across y. Its `length` (igus':
    L = S/2 + K, whole links) and `links` for the `stroke`; `pitch` for a generic chain (unpublished). Placed where
    its bend sits with the carriage built (`bend(position)`: from the fixed end along the runs, for the moving end
    `position` from mid-stroke), it rolls at half the carriage's travel: `mech.Slide(..., chains=[self.chain])`.
    The runs are not modelled (keep their tray clear): `turns` sweeps the loop. Ports `lower`, `upper` (the runs'
    ends at the bend, n -x)."""

    process = "none"
    material = "pa"  # igus PA (an envelope: a solid half ring weighs about twice the real loop's)
    spec: ChainSpec = IGUS_08_CHAINS["IGUS_08_20_R38"]
    stroke: Length = 300 * mm
    pitch: Length = 0 * mm  # 0: the spec's

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = drag_chain(name)
        super().__init__(**params)

    @property
    def _pitch(self):
        if self.pitch.value < 0:
            raise PartError(f"DragChain(\"{self.spec.name}\") pitch is a link's length over 0 (0: the spec's), got "
                            f"{self.pitch}", source=caller_source())
        return self.pitch if self.pitch.value > 0 else self.spec.pitch

    @property
    def length(self):
        if self._pitch is None:
            raise PartError(f"DragChain(\"{self.spec.name}\"): its pitch is unpublished: give it, pitch=15*mm",
                            source=caller_source())
        return self.spec.length(self.stroke, self._pitch)

    @property
    def links(self) -> int:
        return round(self.length.value / self._pitch.value)

    def bend(self, position) -> Quantity:
        """How far the bend sits from the fixed end along the runs when the moving end is `position` from
        mid-stroke: (L - π·R + position)/2."""
        p = require(position, "length", "DragChain.bend position", caller_source()).value
        return Quantity((self.length.value - math.pi * self.spec.r.value + p) / 2, "length")

    def build(self):
        s = self.spec
        r, h, w = _plain(s.r), _plain(s.outer_h), _plain(s.outer_w)
        self.ring = Cylinder(r + h / 2, w).at(0 * mm, -w / 2, r, axis="+y")
        self.ring_frame = Datum.frame(at=(0 * mm, w / 2, r), normal="+y")
        self.inner = Holes(2 * r - h).through(self.ring_frame)
        self.half_frame = Datum.frame(at=(-(r + h), 0 * mm, 2 * r + h), normal="+z")
        self.half = Extrude(Sketch.rect(2 * (r + h), 2 * w).on(self.half_frame), 2 * r + 2 * h, cut=True)
        self.lower_frame = Datum.frame(normal="-x")
        self.upper_frame = Datum.frame(at=(0 * mm, 0 * mm, 2 * r), normal="-x")
        self.port("lower", self.lower_frame, hardware=s)
        self.port("upper", self.upper_frame)

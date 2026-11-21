"""A router's frame parts (R1 spec §2): `Extrusion` (a Misumi T-slot profile: its outline, its slots as channels a
T-nut's core sits in, its tapped ends; in `holds` its catalog section, never a slice), `TNut` and `Bracket` (the drag
chain is the cnc kit's, `aicad.kits.cnc.chains`). Pure Python."""

from aicad.core.datums import Datum
from aicad.core.features import Box, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, require, value_text
from aicad.core.xyz import xyz
from aicad.errors import caller_source
from aicad.hole import tapped
from aicad.parts.data import PartError, _maker_holes, _plain, _screw_hardware, check_size
from aicad.parts.frame_data import (HBLFSN5, HFS5_2020, HNTT5_5, NUT_FREE, TAP_DEPTH, TNUTS, BracketSpec,
                                    ExtrusionSpec, TNutSpec, bracket, extrusion, t_nut)


class Extrusion(Part):
    """A T-slot extrusion (`Extrusion("HFS5-2040", length=400*mm)`, Misumi): its section in the part's xy plane
    (`w` along x, `h` along y, centred on the z axis), along +z from z = 0 to `length`; each slot a channel `slot`
    wide and `slot_depth` deep (a `TNut`'s core sits in it), each module's bore tapped for its `tap` at each end, 15mm
    deep (Holes `end_a` at z = 0, `end_b` at `length`, one tap per module: a 2040's two, a 4040's four;
    `screw_fits(M5, 20*mm, through=self.plate.holes, into=self.beam.end_a)`, the plate's holes at the same centres).
    Ports `bottom` (z = 0, n −z), `top` (z = length, n +z), and a frame on each slot's
    mouth at the middle of its length, n out of it: `slot_x0` (+x side), `slot_y0` (+y side), `slot_nx0` (−x side),
    `slot_ny0` (−y side), numbered along the side (a T-nut's place: `joint(self.beam.slot_y0, self.nut.slot)`; a
    T-nut for another slot, an HNTT5 in an HFS6's 8mm slot, is refused at the joint). In `holds` it is its
    catalog section (A, Ix, Iy and J, each named by its source: Misumi's J a labelled typical), never a slice of this
    body. Its material is an effective density (a spec of your own carries its own), so it weighs Misumi's kg/m.
    `ends=("tap", None)` (F1) leaves an end untapped (`None`; the default is `("tap", "tap")`): its `end_a` or `end_b`
    is then not built, so a port or check naming it fails with the missing-feature message."""

    traits = frozenset({"section", "slotted"})  # `aicad.traits`

    process = "none"
    spec: ExtrusionSpec = HFS5_2020
    length: Length = 300 * mm
    ends = ("tap", "tap")  # F1: what each end (a, at z = 0; b, at `length`) is machined: "tap", or None for a plain end

    def __init__(self, name=None, length=None, *, ends=None, **params):
        source = caller_source()
        if name is not None:
            params["spec"] = extrusion(name)
        if length is not None:
            params["length"] = length
        super().__init__(**params)
        if ends is not None:  # external state, so the build cache keys on it and a fresh copy keeps it
            self.ends = ends
        if not (isinstance(self.ends, tuple) and len(self.ends) == 2 and all(e in ("tap", None) for e in self.ends)):
            raise PartError(f"Extrusion(\"{self.spec.name}\") ends is what each end is machined, a pair of \"tap\" "
                            f"(the default: tapped) or None (a plain end): ends=(\"tap\", None) leaves the second "
                            f"end untapped, got {value_text(self.ends)}", source=source)

    @property
    def material(self) -> str:
        return self.spec.material

    def own_density(self, name: str):
        """The density of its spec's own material (an `ExtrusionSpec` of your own: its mass per metre over its
        section), for `aicad.process.material_of`; None for any other (a catalogue profile's is
        registered, `aicad.materials`)."""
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

    def _joint_rule(self, name: str, other, source) -> None:
        """Batch 8 (carry-over 12): a T-nut jointed into one of its slots is one for its slot's width (an HNTT5 is
        for a 6mm slot, an HNTT6 for an 8mm one), or the joint is refused, naming the T-nuts that fit."""
        nut = other.owner
        if not (name.startswith("slot_") and isinstance(nut, TNut)):
            return
        slot, want = nut.spec.slot.value, self.spec.slot.value
        if abs(slot - want) < 1e-6:
            return
        fits = sorted((t for t in TNUTS.values() if abs(t.slot.value - want) < 1e-6),
                      key=lambda t: t.screw.d != nut.spec.screw.d)  # its own screw's first
        use = (" or ".join(f'TNut("{t.name}") (an {t.screw.name})' for t in fits) if fits else
               f"a TNut(spec=TNutSpec(...)) of your own for a {self.spec.slot} slot")
        raise PartError(f"the {nut.spec.name} T-nut is for a {nut.spec.slot} slot, and the {self.spec.name}'s slots "
                        f"are {self.spec.slot}: use {use}", source=source)

    def build(self):
        s = self.spec
        if not self.length.value > 0:  # audit m10: else the kernel's "Box dz" refuses it
            raise PartError(f"Extrusion(\"{s.name}\", length={self.length}): length= is its cut length, above zero: "
                            f"Extrusion(\"{s.name}\", length=400*mm)", source=caller_source())
        check_size(self.length, f"Extrusion(\"{s.name}\") length", caller_source())  # (fuzz B21)
        if not self.length.value > TAP_DEPTH.value:  # (fuzz B20): its second end tap cut nothing
            raise PartError(f"Extrusion(\"{s.name}\", length={self.length}): a cut length over {TAP_DEPTH}, its end "
                            f"taps' depth (each end is tapped {TAP_DEPTH} deep): a longer piece, or for a spacer a "
                            f"part of your own", source=caller_source())
        s.effective_density()  # a spec with no mass or no section is refused, naming the fields
        w, h, L = _plain(s.w), _plain(s.h), self.length
        self.body = Box(w, h, L)
        slot, depth = _plain(s.slot), _plain(s.slot_depth)
        names = {"+x": "x", "-x": "nx", "+y": "y", "-y": "ny"}  # attribute names, no "-"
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
        if self.ends[0] == "tap":
            self.end_a = Holes(tapped(s.tap), _plain(TAP_DEPTH), at=taps).through(self.body.bottom)
        if self.ends[1] == "tap":
            self.end_b = Holes(tapped(s.tap), _plain(TAP_DEPTH), at=taps).through(self.body.top)
        self.port("bottom", self.body.bottom, hardware=s)
        self.port("top", self.body.top)


class TNut(Part):
    """A T-nut in a T-slot (`TNut("HNTT5-5")`, Misumi): its core, top at z = 0 (the slot's mouth, flush), the rest
    below it in the slot, `length` along y; tapped for its `screw` from the top down to the slot's floor (its height
    and the slot's free depth under it, 6mm on an HNTT5: a screw longer than its grip and that bottoms out on the
    profile; `screw_fits` counts only its thread, its height, as engagement). Ports `slot` (the top, n −z:
    `joint(self.beam.slot_y0, self.nut.slot)` sets it in that slot, along the profile with `turn=`) and `screws` (the
    tapped hole, its hardware the screw); Holes `thread` (`screw_fits(M5, 10*mm, through=self.bracket.holes_a,
    into=self.nut.thread)`: a 4mm bracket leg, 5.8mm in its thread, its tip at the slot's floor)."""

    traits = frozenset({"slot-nut"})

    process = "none"
    material = "steel"
    spec: TNutSpec = HNTT5_5

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = t_nut(name)
        super().__init__(**params)

    def thread_length(self) -> float:
        """Its own thread (mm): its height; its tapped hole runs on to the slot's floor under it, air that
        `screw_fits` counts as room for the tip, not as engagement."""
        return self.spec.height.value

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
    `thickness` thick; each leg's holes for its `screw` drilled from inside the L, so the heads bear on it, each over
    its profile's slot centre, `spec.hole_at` from the corner's outside face (10mm on the 5 series, 15 on the 6).
    Ports `face_a` (leg a's underside, n −z), `face_b` (leg b's back, n −x), each at its leg's hole, so a face
    jointed to a slot's port lines the hole up on the slot (`joint(self.beam.slot_y0, self.bracket.face_a)`),
    `screws_a`, `screws_b` (each leg's holes, its hardware the screw); Holes `holes_a`, `holes_b`
    (`screw_fits(M5, 10*mm, through=self.bracket.holes_a, into=self.nut_a.thread)`). Misumi rates it, every hole
    screwed, at `spec.allowable` (1176N for an HBLFSN5); no maker gives its stiffness: brace a corner that must not
    rack. R3: `stiffness=` its rotational stiffness in its plane as you measured it (N·m per radian, a bracket coupon's:
    `stiffness=350*N*m`; `aicad help stiffness` says how to turn a dial's reading into it): `tip_ok` reads it in place
    of the joint table's row for this bracket, its in-plane row given (out of plane and in torsion still 0.25x it, a
    placeholder, so the term's kind is `placeholder`, its weakest row's)."""

    traits = frozenset({"bracket"})

    process = "none"
    material = "aluminium_6061"
    spec: BracketSpec = HBLFSN5
    stiffness = None  # R3: its rotational stiffness in its plane, N·m per radian (given: a coupon's; no maker's)

    def __init__(self, name=None, *, stiffness=None, **params):
        if name is not None:
            params["spec"] = bracket(name)
        super().__init__(**params)
        if stiffness is not None:  # external state, as Nema(holding=): a fresh copy and the build cache keep it
            source = caller_source()
            stiffness = require(stiffness, "torque", f"Bracket(\"{self.spec.name}\") stiffness= (its rotational "
                                f"stiffness in its plane, N·m per radian: stiffness=350*N*m)", source)
            if not stiffness.value > 0:
                raise PartError(f"Bracket(\"{self.spec.name}\", stiffness={stiffness}): stiffness= is its rotational "
                                f"stiffness in its plane, N·m per radian, over 0: a coupon's, 1kg on a 200mm arm "
                                f"about the bracket, k = F·L²/δ (aicad help stiffness)", source=source)
            self.stiffness = stiffness

    def build(self):
        s = self.spec
        L, W, t = _plain(s.leg), _plain(s.width), _plain(s.thickness)
        self.leg_a = Box(L, W, t).at(L / 2, 0 * mm, 0 * mm)
        self.leg_b = Box(t, W, L).at(t / 2, 0 * mm, 0 * mm)
        # each hole over its profile's slot centre, half the series from the corner's outside face (the
        # leg's middle, (t + L)/2, was 2mm off a 20-series slot)
        mid = _plain(s.hole_at)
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

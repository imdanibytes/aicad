"""The mains side's parts (W4): `IecInlet` (a fused, switched IEC inlet: the machine's mains source behind its fuse,
and its protective earth's origin), `MainsButton` (a 22mm panel pushbutton: an emergency stop or a start button, its
contact a pass-through), `Contactor` (its poles pass-throughs switched by its coil), `DinRail` (a TH35 rail) and
`EarthStud` (an M5 stud a frame's earth conductors land on). Each is a bought part (`process = "none"`) whose ports
carry the hardware and the `power=` the electrical checks read (facts sit on ports): every value is its row's
(`aicad.kits.devices.mains_catalogue`), a value no source gives labelled "assumed:" in its row's field `Source`.

Each panel part's origin is the panel's outer face at its hole's (or cut-out's) centre, +z out of the panel: it is
placed onto a panel with `.at(...)` turned so +z faces out, its body behind the panel along -z.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source
from aicad.catalog import M3, M5, PanelPart
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.pins import Pin
from aicad.core.power import Power
from aicad.core.sketch import Sketch
from aicad.core.units import A, Length, Quantity, V, mm
from aicad.core.xyz import xyz
from aicad.errors import caller_source
from aicad.hole import clearance
from aicad.parts.data import PartError
from aicad.parts.data import pin_source
from aicad.kits.devices.mains_catalogue import (
    COIL_LIMITS,
    EN_60715,
    IEC_MARKING,
    KD_TERMINALS,
    MAINS_SOCKETS,
    STUD_PE,
    ButtonSpec,
    ContactorSpec,
    InletSpec,
    button,
    button_pins,
    contactor,
    fuse,
    inlet,
    pole_pins,
)

MAINS = 230 * V  # the default line volts (a 230V machine); `mains=` gives another
MAINS_PLACE = Source("a mains part's terminals' places", "on its back, across its middle", "typical",
                     note="assumed: the rows give no terminal drawing; a cable's end is checked at the port's frame")
STUD_LENGTH = 20.0  # mm: an M5 x 20 stud out of its face (assumed: room for four lugs on their nuts, RING_M5)


def _volts(mains, who: str, source) -> Quantity:
    if not isinstance(mains, Quantity) or mains.dim != (1 * V).dim or not 0 < mains.value <= 1000:
        raise PartError(f"{who}: mains is the line's volts (mains=230*V), got {mains!r}", source=source)
    return mains


def _place() -> str:
    return f"; its terminals' place assumed ({MAINS_PLACE.title})"


class IecInlet(Part):
    """A fused, switched IEC inlet (`IecInlet("SCHURTER_KD", fuse="LF218_T10A")`; `aicad catalog inlet`): the
    machine's mains source behind its fuse. Ports: `mount` (its two M3 clearance holes through its flange, for
    screws from the front into the panel's M3 thread), `line` (`Power.out(mains, <the fuse's amps>, ac=True,
    margin=0.25)`: the fuse is the circuit's limit, kept to Littelfuse's 75%), `pe` (`Power.earth("source")`: its
    earth tab, the protective earth's origin). Its body behind the panel is its cut-out's size and its row's depth
    (`KD_DEPTH`, assumed), its flange in front. It refuses a fuse over its own rating, or a line over its volts."""

    process = "none"
    material = "pcb_assembly"  # assumed: a moulded module with its contacts, weighed as a board's envelope
    spec: InletSpec = inlet("SCHURTER_KD")
    fuse_name: str = "LF218_T10A"
    mains: Quantity = MAINS

    def __init__(self, name=None, *, fuse=None, mains=None, **params):
        if name is not None:
            params["spec"] = inlet(name)
        super().__init__(**params)
        if fuse is not None:
            self.fuse_name = fuse  # external state, as LimitSwitch(wiring=): the build cache keys on it
        if mains is not None:
            self.mains = mains

    def build(self):
        s, src = self.spec, caller_source()
        f = fuse(self.fuse_name)
        volts = _volts(self.mains, f'IecInlet("{s.name}")', src)
        if f.amps > s.amps + 1e-9:
            raise PartError(f'IecInlet("{s.name}"): its fuse {f.name} ({f.amps:g}A) is over its own {s.amps:g}A: '
                            f'the inlet would carry more than it is rated for: fuse= one of {s.amps:g}A or less',
                            source=src)
        if f.size != s.fuse_size:
            raise PartError(f'IecInlet("{s.name}"): its fuse {f.name} is {f.size[0]}x{f.size[1]}mm, its holder takes '
                            f'{s.fuse_size[0]}x{s.fuse_size[1]}', source=src)
        for what, rating in (("inlet", s.volts), (f"fuse {f.name}", f.volts)):
            if volts.value > rating + 1e-9:
                raise PartError(f'IecInlet("{s.name}"): the line\'s {volts.value:g}V is over its {what}\'s '
                                f'{rating:g}V rating', source=src)
        (cw, ch), (fw, fh, ft) = s.cutout, s.flange
        # its body behind the panel 0.75mm inside its cut-out each side (assumed: a cut-out's corners are rounded)
        self.body = Box((cw - 1.5) * mm, (ch - 1.5) * mm, s.depth * mm).at(0 * mm, 0 * mm, -s.depth * mm)
        self.flange = Box(fw * mm, fh * mm, ft * mm)
        if s.screws is not None:
            at = [xyz(x=u * s.screws / 2 * mm, y=0 * mm) for u in (-1, 1)]
            self.mount_holes = Holes(clearance(M3), ft * mm, at=at).through(self.flange.top)
            self.port("mount", self.mount_holes, face=self.flange.bottom, hardware=M3)
        else:
            self.port("mount", self.flange.bottom)
        tab = MAINS_SOCKETS["KD_TAB_48"]
        where = s.origin.title if s.origin is not None else (s.source or "your InletSpec")
        self.line_frame = Datum.frame(at=(-cw / 4 * mm, 0 * mm, -s.depth * mm), normal="-z")
        self.pe_frame = Datum.frame(at=(cw / 4 * mm, 0 * mm, -s.depth * mm), normal="-z")
        kd = pin_source(KD_TERMINALS, s.name)  # W5: its tabs, typical
        self.port("line", self.line_frame, hardware=tab, pins=(Pin("L", "L", source=kd), Pin("N", "N", source=kd)),
                  power=Power.out(volts, f.amps * A, ac=True, margin=0.25,
                                  source=f"{where}, behind its fuse {f.name} ({f.origin.title if f.origin else ''}): "
                                         f"kept to 75% of it (Littelfuse Fuseology){_place()}"))
        self.port("pe", self.pe_frame, hardware=tab, pins=(Pin("PE", "PE", source=kd),),
                  power=Power.earth("source", source=f"{where}: its earth tab, class I{_place()}"))


class MainsButton(Part):
    """A 22mm panel pushbutton (`MainsButton("XB5AS8444")`, an emergency stop; `MainsButton("XB5AA31")`, a start
    button; `aicad catalog pushbutton`): its first contact block's pole, `line` to `load`, a pass-through rated its
    AC-15 amps at the line's volts (`rating_at`; a line, or a circuit, over every row's is refused). An emergency stop's NC pole opens positively (`positive_opening`,
    IEC 60947-5-1 Annex K) and latches; a start button's NO pole is `momentary`. This part is its blocks, behind the
    panel; its head, through the panel's 22.3mm hole from the front, is a part of its own (`ButtonHead`, the same
    name), as it is fitted: the head from the front, the blocks clipped on it from behind (one rigid part through the
    hole is trapped: build_order finds no way out for it). Origin at the panel's face on the hole's axis, -z behind
    it. Plastic-bodied: double insulated (`class_ii`). `mount`: its blocks' front, on the panel's back face. A second
    block (the XB5AS8444's other NC) is not modelled: a spare."""

    process = "none"
    material = "pcb_assembly"  # assumed: its blocks and head, weighed as a board's envelope
    class_ii = True
    spec: ButtonSpec = button("XB5AA31")
    mains: Quantity = MAINS

    def __init__(self, name=None, *, mains=None, **params):
        if name is not None:
            params["spec"] = button(name)
        super().__init__(**params)
        if mains is not None:
            self.mains = mains  # external state, as LimitSwitch(wiring=): the build cache keys on it

    @property
    def positive_opening(self) -> bool:
        return self.spec.positive_opening

    @property
    def momentary(self) -> bool:
        return self.spec.momentary

    def build(self):
        s, src = self.spec, caller_source()
        volts = _volts(self.mains, f'MainsButton("{s.name}")', src)
        d, h = s.head
        bw, bh = s.body
        # its blocks behind the panel (the thickest panel it takes); the head and its collar: ButtonHead
        t = s.panel[1]
        self.blocks = Box(bw * mm, bh * mm, (s.depth - t) * mm).at(0 * mm, 0 * mm, -s.depth * mm)
        self.mount_frame = Datum.frame(at=(0 * mm, 0 * mm, -t * mm), normal="+z")
        self.port("mount", self.mount_frame)
        where = s.origin.title if s.origin is not None else (s.source or "your ButtonSpec")
        amps = s.rating_at(volts.value)
        if amps <= 0:
            raise PartError(f'MainsButton("{s.name}"): the line\'s {volts.value:g}V is over its contacts\' '
                            f'{max(v for _, v in s.ratings):g}V rating', source=src)
        block = MAINS_SOCKETS["XB5_TERMINAL"]
        self.line_frame = Datum.frame(at=(-bw / 4 * mm, 0 * mm, -s.depth * mm), normal="-z")
        self.load_frame = Datum.frame(at=(bw / 4 * mm, 0 * mm, -s.depth * mm), normal="-z")
        a, b = button_pins(s)  # W5: its first contact's terminals, IEC 60947-5-1's numbering (typical)
        what = f"{s.name}'s first {s.contacts[0]} contact"
        self.port("line", self.line_frame, hardware=block, pins=pole_pins(a, what),
                  power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                                   source=f"{where}: its {s.contacts[0]} pole, carrying what it feeds{_place()}"))
        self.port("load", self.load_frame, hardware=block, pins=pole_pins(b, what),
                  power=Power.out(None, amps * A, ac=True, passes="line", ratings=[(a * A, v * V) for a, v in s.ratings],
                                  source=f"{where}: AC-15 {amps:g}A at {volts.value:g}V{_place()}"))


class ButtonHead(Part):
    """A 22mm panel pushbutton's head (`ButtonHead("XB5AS8444")`): its head in front of the panel and its collar through
    the hole (the thickest panel the button takes), fitted from the front; its blocks are `MainsButton`, the same
    name, placed at the same origin (the panel's face on the hole's axis, +z out). `mount`: the head's back, on the
    panel round its hole."""

    process = "none"
    material = "pcb_assembly"  # assumed, as MainsButton's
    class_ii = True
    spec: ButtonSpec = button("XB5AA31")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = button(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        d, h = s.head
        t = s.panel[1]
        self.head = Cylinder(d / 2 * mm, h * mm)
        self.collar = Cylinder((s.hole - 0.3) / 2 * mm, t * mm).at(0 * mm, 0 * mm, -t * mm)
        self.mount_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("mount", self.mount_frame)


class Contactor(Part):
    """A contactor (`Contactor("FINDER_22_34_230")`; `aicad catalog contactor`): its main poles `l1`..`lN` to `t1`..
    `tN`, each a pass-through rated its row's amps, closed while its coil `a1` is fed (`coil="a1"`): the coil a load
    of its sealed VA over its rated volts, its window 85 to 110% of them (`COIL_LIMITS`, assumed). A pole wired from
    its own load side back to the coil, beside a start button, holds it in. Its auxiliary NO, where its row has one,
    is `n13` to `n14`. Line terminals on its top (+y), load terminals and the coil on its bottom (-y), origin at its
    back's centre (on its rail), +z out of it. Plastic-bodied, no PE terminal: double insulated (`class_ii`). The
    coil's return (A2) is on `a1`'s A2 pin: a return wire (`Cable(..., returns=True)`) to the neutral."""

    process = "none"
    material = "pcb_assembly"  # assumed: a moulded module with its contacts, weighed as a board's envelope
    class_ii = True
    spec: ContactorSpec = contactor("FINDER_22_34_230")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = contactor(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        w, h, d = s.size
        self.body = Box(w * mm, h * mm, d * mm)
        self.port("mount", self.body.bottom)
        where = s.origin.title if s.origin is not None else (s.source or "your ContactorSpec")
        screw = MAINS_SOCKETS["FINDER_TERMINAL"]
        z = d / 2 * mm
        for i in range(1, s.poles + 1):
            x = (i - (s.poles + 1) / 2) * w / (s.poles + 1) * mm
            setattr(self, f"l{i}_frame", Datum.frame(at=(x, h / 2 * mm, z), normal="+y"))
            setattr(self, f"t{i}_frame", Datum.frame(at=(x, -h / 2 * mm, z), normal="-y"))
            self.port(f"l{i}", getattr(self, f"l{i}_frame"), hardware=screw,  # W5: 1/L1, 3/L2, 5/L3
                      pins=pole_pins(f"{2 * i - 1}/L{i}", f"{s.name}'s pole {i}, its line side"),
                      power=Power.into(None, feeds=(f"t{i}",), share=1.0, ac=True,
                                       source=f"{where}: pole {i}'s line side{_place()}"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=screw,  # W5: 2/T1, 4/T2, 6/T3
                      pins=pole_pins(f"{2 * i}/T{i}", f"{s.name}'s pole {i}, its load side"),
                      power=Power.out(None, s.amps * A, ac=True, passes=f"l{i}", coil="a1",
                                      ratings=((s.amps * A, s.volts * V),),
                                      source=f"{where}: pole {i}, {s.amps:g}A at {s.volts:g}V, closed while its coil "
                                             f"is fed{_place()}"))
        if "NO" in s.aux:
            self.n13_frame = Datum.frame(at=(w / 2 * mm, h / 4 * mm, z), normal="+x")
            self.n14_frame = Datum.frame(at=(w / 2 * mm, -h / 4 * mm, z), normal="+x")
            self.port("n13", self.n13_frame, hardware=screw, pins=pole_pins("13", f"{s.name}'s NO auxiliary"),
                      power=Power.into(None, feeds=("n14",), share=1.0, ac=True, source=f"{where}: its NO auxiliary"))
            self.port("n14", self.n14_frame, hardware=screw, pins=pole_pins("14", f"{s.name}'s NO auxiliary"),
                      power=Power.out(None, s.aux_amps * A, ac=True, passes="n13", coil="a1",
                                      source=f"{where}: its NO auxiliary, {s.aux_amps:g}A{_place()}"))
        self.a1_frame = Datum.frame(at=(-w / 2 * mm + 4 * mm, -h / 2 * mm, z + d / 4 * mm), normal="-y")
        lo, hi = 0.85 * s.coil, 1.1 * s.coil
        coil = pin_source(IEC_MARKING, f"{s.name}'s coil: A1 its line, A2 its return (a cable may leave A2: W4 "
                                       f"models one line a circuit)")
        self.port("a1", self.a1_frame, hardware=screw,
                  pins=(Pin("A1", "L", source=coil), Pin("A2", "N", source=coil)),
                  power=Power.into((lo * V, hi * V), amps=s.coil_va / s.coil * A, ac=True, basis="typical",
                                   source=f"{where}: its coil, {s.coil:g}V {s.coil_va:g}VA sealed; its window "
                                          f"{lo:g} to {hi:g}V ({COIL_LIMITS.title}, assumed){_place()}"))


DIN_RAIL_STOCK = Source("TH35-7.5 rail as sold", "in 2m bars (Phoenix Contact NS 35/7,5 ... 2000MM), cut to "
                        "length with a hacksaw or rail cutter", "typical",
                        note="assumed: as remembered, the maker's page was not read (it refused this session's "
                             "fetch); 1m bars are sold too")


class DinRail(Part):
    """A TH35-7.5 top-hat rail (EN 60715), `length` long along x, origin at its base's centre: `mount` its base (two
    M5 clearance holes `pitch` apart, for screws into its panel, their heads down in the hat's channel), `top` the
    face a rail part clips on. Its section is a solid 35 x 7.5mm box. Cut from a 2m bar (`stock_length`)."""

    process = "none"
    material = "steel"
    stock_length = 2000 * mm
    stock_source = DIN_RAIL_STOCK
    designation = "TH35-7.5 DIN rail (EN 60715)"
    bought_source = EN_60715
    length: Length = 100 * mm
    pitch: Length = 80 * mm

    def build(self):
        if not isinstance(self.length, Quantity) or self.length.value <= 0:
            raise PartError(f"DinRail: length is how long it is (length=100*mm), got {self.length!r}",
                            source=caller_source())
        self.body = Box(self.length, 35 * mm, 7.5 * mm)
        at = [xyz(x=u * self.pitch / 2, y=0 * mm) for u in (-1, 1)]
        # the rail's 1mm base is all a screw clamps: its head sits down in the hat's channel, a counterbore here
        # 6.5mm deep (W4: the solid box's 7.5mm read as the grip, and no stock M5 fitted the panel's tap)
        self.mount_holes = Holes(clearance(M5, seat="counterbore", recess=1.5 * mm), 7.5 * mm, at=at
                                 ).through(self.body.top)
        self.port("mount", self.mount_holes, face=self.body.bottom, hardware=M5)
        self.port("top", self.body.top)
        self.rail_source = EN_60715


class EarthStud(Part):
    """An M5 earth stud screwed into a frame's tapped hole: `mount` its thread (into an M5 thread, `screw_fits`), `pe`
    (`Power.earth()`: the bond its conductors land on, each ring lug on its own nut, up to four: `EARTH_STUD_M5`). Its
    origin at the frame's face on its axis, its stud out along +z."""

    process = "none"
    material = "brass"

    def build(self):
        self.body = Cylinder(2.5 * mm, STUD_LENGTH * mm)
        self.port("mount", self.body.bottom, hardware=M5)
        self.pe_frame = Datum.frame(at=(0 * mm, 0 * mm, STUD_LENGTH * mm), normal="+z")
        self.port("pe", self.pe_frame, hardware=MAINS_SOCKETS["EARTH_STUD_M5"],
                  pins=(Pin("PE", "PE", source=pin_source(STUD_PE)),),
                  power=Power.earth(source="an M5 earth stud in the frame: the frame's bond"))


SPLICE_SIZE = (30.0, 19.0, 8.5)  # mm: a WAGO 221-415's length (its openings' row), depth and height (WAGO_221_5)


class Splice(Part):
    """A lever splice joining its conductors into one node (fab gaps 2026-11-07): `model` a socket of the catalogue
    (`aicad catalog socket`: "WAGO_221_415", five conductors), `role` the node's (`N`: the mains box's neutral, each
    supply's neutral and the coil's return on it). `mount` its underside (held in a carrier, or stuck down: not
    modelled), `n` its openings' face (`pins` one per opening, `<role>1` ..: one conductor each), out along -y. Its
    origin under the middle of its openings' face, its body up +z."""

    process = "none"
    material = "nylon"  # assumed: a moulded body, weighed as a gland's

    def __init__(self, model: str = "WAGO_221_415", *, role: str = "N"):
        from aicad.electrics.device_sockets import socket

        found = socket(model)
        if found.poles is None or found.poles < 2:
            raise PartError(f"a splice joins two conductors or more: {found.name} has {found.poles} poles",
                            source=caller_source())
        if role not in ("N", "L", "+", "-", "PE"):
            raise PartError(f"role is a rail's: N, L, +, - or PE, got {role!r}", source=caller_source())
        super().__init__()
        self.model = found  # external state, as IecInlet's fuse: the build cache keys on it
        self.bought_source = found.rating_source  # the BOM's source column: the splice's catalogue row
        self.role = role

    def build(self):
        length, depth, height = SPLICE_SIZE
        self.body = Box(length * mm, depth * mm, height * mm).at(0 * mm, depth / 2 * mm, 0 * mm)
        self.port("mount", self.body.bottom)
        self.n_frame = Datum.frame(at=(0 * mm, 0 * mm, height / 2 * mm), normal="-y")
        src = self.model.rating_source.title if self.model.rating_source is not None else self.model.name
        self.port("n", self.n_frame, hardware=self.model,
                  pins=tuple(Pin(f"{self.role}{i}", self.role, source=src) for i in range(1, self.model.poles + 1)))


GLAND_M16_SRC = Source("LAPP SKINTOP ST-M M16x1.5 (53111010) and its SKINTOP GMP-GL-M locknut (53119010), LAPP "
                       "online catalogue (product information, 02.02.2026)", "M16x1.5, cable 4 to 10mm, SW 19, overall "
                       "length 34mm, thread 8mm; IP68 5 bar; the locknut SW 22", "maker",
                       url="https://products.lappgroup.com/online-catalogue/cable-glands/skintop-cable-glands-plastic-"
                           "metric/standard/skintop-st-m.html",
                       note="read 2026-11-07 (the locknut's page: .../counter-nuts/skintop-gmp-gl-m.html); its 16.2mm "
                            "hole and the locknut's 5mm height are not on the pages (LAPP's appendix T21, not read): "
                            "assumed, the usual M16 clearance")
GLAND_PROUD = 26 * mm  # the gland over its panel: LAPP's 34mm overall less its 8mm thread
GLAND_M16 = PanelPart(name="GLAND_M16", thread="M16x1.5", hole_d=16.2 * mm, panel_min=1 * mm, panel_max=8 * mm,
                      source=GLAND_M16_SRC.title + ": " + GLAND_M16_SRC.note,
                      what="an M16 cable gland: a cord's way out of a box, its strain relief")


class CableGland(Part):
    """An M16 cable gland (`GLAND_M16`: LAPP's SKINTOP ST-M M16x1.5, its 34mm overall less its 8mm thread standing
    26mm proud, its SW 19 hex drawn round) in a panel `wall` thick: its dome outside and its thread
    through the panel, the cord clamped on its axis; its locknut inside is a part of its own (`GlandNut`, the same
    `wall`, the same origin), as it is fitted: the gland from outside, the nut run on from inside. `cable` and `out`:
    the cord's way into it (its thread's inner end) and out of it (its dome's tip), on its axis, the direction out of
    the panel: a cord's two vias (`Cable(..., via=[gland.cable, gland.out])`), so it runs straight through the gland
    between them, as its clamp holds it (reversed for a cord coming in). Origin at the panel's outer face on the hole's
    axis, +z out; drill its hole with `hole.panel(GLAND_M16)`."""

    process = "none"
    material = "nylon"
    wall: Length = 4 * mm
    designation = "LAPP SKINTOP ST-M M16x1.5 (53111010)"
    bought_source = GLAND_M16_SRC

    def build(self):
        w = self.wall
        self.dome = Cylinder(11 * mm, GLAND_PROUD)
        self.sleeve = Cylinder(8 * mm, w).at(0 * mm, 0 * mm, -w)
        self.bore = Extrude(Sketch.circle(3.6 * mm).at(0 * mm, 0 * mm, GLAND_PROUD, axis="+z"), GLAND_PROUD + w,
                            cut=True)
        self.cable_frame = Datum.frame(at=(0 * mm, 0 * mm, -w), normal="+z")
        self.port("cable", self.cable_frame)
        self.out_frame = Datum.frame(at=(0 * mm, 0 * mm, GLAND_PROUD), normal="+z")
        self.port("out", self.out_frame)


class GlandNut(Part):
    """A `CableGland`'s locknut (LAPP's SKINTOP GMP-GL-M M16x1.5: SW 22, drawn round; its 5mm height assumed), on the
    gland's thread inside a panel `wall` thick. Placed at its gland's origin."""

    process = "none"
    material = "nylon"
    wall: Length = 4 * mm
    designation = "LAPP SKINTOP GMP-GL-M M16x1.5 (53119010)"
    bought_source = GLAND_M16_SRC

    def build(self):
        w = self.wall
        self.nut = Cylinder(12.7 * mm, 5 * mm).at(0 * mm, 0 * mm, -w - 5 * mm)
        self.thread = Extrude(Sketch.circle(8 * mm).at(0 * mm, 0 * mm, -w, axis="+z"), 5 * mm, cut=True)
        self.mount_frame = Datum.frame(at=(0 * mm, 0 * mm, -w), normal="-z")
        self.port("mount", self.mount_frame)


__all__ = ["ButtonHead", "CableGland", "Contactor", "DinRail", "EarthStud", "GLAND_M16", "GlandNut", "IecInlet",
           "MainsButton"]

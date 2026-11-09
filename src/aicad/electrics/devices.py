"""The electrical parts (W3 spec §3, plan Decisions 19 and 20): `LimitSwitch` (an assembly of its `SwitchCase` and,
for a lever or a plunger, its `SwitchActuator`: the actuator's swept envelope, supplied with the case), and the
`PowerSupply`, `StepperDriver` and `SpeedController` boxes. Each is a bought part (`process = "none"`) whose ports
carry the hardware and the `power=` the electrical checks read: facts sit on ports, nothing reads a part's class.

Every dimension is its row's (`aicad.electrics.device_catalogue`) or the maker PDFs' read in research_notes/Electrical
parts/datasheets.md, named with its `Source` below; a dimension no source gives is labelled "assumed:" with its
basis in its `Source`'s note (a switch's case height, a terminal's place on a face, a box's mass).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.catalog import M2, M3, M4
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Assembly, Part
from aicad.core.power import Power, basis_of
from aicad.core.units import A, Quantity, V, mm, value_text
from aicad.core.units import W as WATT
from aicad.core.xyz import xyz
from aicad.errors import caller_source
from aicad.hole import tapped
from aicad.parts.data import PartError, _maker_holes
from aicad.electrics.device_catalogue import (
    BOX_TERMINALS,
    CASE_TOPS,
    DM556_OUTLINE,
    MW_LRS50_CURVE,
    MW_LRS50_HOLES,
    MW_LRS350_CURVE,
    MW_LRS350_HOLES,
    MW_LRS600_CURVE,
    MW_LRS600_HOLES,
    MW_RSP500_CURVE,
    MW_RSP500_HOLES,
    MW_SE600_CURVE,
    MW_SE600_HOLES,
    OWN_CASE,
    ControllerSpec,
    DriverSpec,
    SupplySpec,
    SwitchSpec,
    case_post,
    case_top,
    controller,
    controller_pins,
    driver,
    driver_pins,
    socket,
    supply,
    supply_pins,
    switch,
    switch_pins,
)

_SCREWS = {"M2": M2, "M3": M3, "M4": M4}


def _screw(text: str):
    """The catalogue screw a row's `fixing` or thread names first ("M2.3, 0.23 to 0.26 N·m" names none: the catalogue
    has no M2.3, so its holes are bare)."""
    word = (text or "").replace(",", " ").split()
    return _SCREWS.get(word[0]) if word else None


# --- a switch's case and actuator -------------------------------------------------------------------------------------

# the case tops (`CASE_TOPS`, `case_top`: by the row's origin, never its name) and their Sources (`SS_CASE`, `V_CASE`,
# `D2HW_CASE`, `OWN_CASE`) are `aicad.electrics.device_catalogue`'s, which the catalogue's reply names ("case")
SLOT_DEPTH = Source("a slot sensor's slot depth", "half its body's height", "typical",
                    note="assumed: no slot depth or beam height in the row; the beam at the slot's middle depth")
SENSOR_PARTS = "abs"  # assumed: a switch's or sensor's case and lever as one plastic (their mass is grams)
THREAD_D = {"M8": 8.0, "M12": 12.0, "M18": 18.0, "M30": 30.0}


@dataclass(frozen=True)
class SwitchGeometry:
    """Where a switch's solids lie, in mm in its own frame (`switch_geometry`): `case` and `travel` as (x0, x1, y0,
    y1, z0, z1) boxes (`travel` None for a sensor), `holes` the holes' x along the axis z = 0 (two, or one beside a
    `post`; empty for a sensor), `hole_d`, `tip` the actuator port's origin, `contacts` the contacts' frame origin,
    `case_source` the `Source` of the case's height (the catalogue's reply names it), `post` a locating post in place
    of the second hole as (x, diameter, length) out of the mounting face (-y), else None."""

    case: tuple
    travel: tuple | None
    holes: tuple
    hole_d: float | None
    tip: tuple
    contacts: tuple
    case_source: Source
    post: tuple | None = None


def _need(spec: SwitchSpec, names: tuple, source) -> None:
    lacking = [n for n in names if getattr(spec, n) is None]
    if lacking:
        what = {"body": "body=(length, width, height) (None where not published)", "hole_d": "hole_d=2.35",
                "hole_pitch": "hole_pitch=9.5", "length": "length=60 (its body's length behind its face, mm)",
                "fp": "fp=13.6 (or pt=)"}
        raise PartError(f"LimitSwitch(\"{spec.name}\"): its row has no {', '.join(lacking)}, which its part needs "
                        f"(the maker's drawing was not read): give {what.get(lacking[0], lacking[0] + '=')} from its "
                        f"drawing, LimitSwitch(spec=dataclasses.replace(switch(\"{spec.name}\"), ...))",
                        source=source)


def switch_geometry(spec: SwitchSpec, source=None) -> SwitchGeometry:
    """A switch's solids from its row (Decisions 18, 19, 22), pure. A lever or plunger: its holes' axes along y at
    z = 0, `hole_pitch` apart about x = 0 (the D2HW's -C: its M3 hole at +x, its 3mm post at -x, `case_post`); its
    case `body` long (x) and wide (y, from the mounting face y = 0 into +y), its top `CASE_TOPS`' height over the axis
    by its row's family, its `origin` (the maker's for D2F and D2HW; assumed for SS and V and your own);
    its actuator's envelope from its total travel (op - ot) to its free position (fp) along +z, over the case's
    length for a lever, a square of its width for a plunger (assumed: the rows give no lever width), the contact at
    its middle. An inductive sensor: a cylinder of its thread's diameter, `length` behind its face at z = 0. A slot
    sensor: its `body` with a slot `gap` wide across its middle, half its height deep (assumed)."""
    if spec.family in ("lever", "plunger"):
        _need(spec, ("body", "hole_d", "hole_pitch", "fp"), source)
        length, width, height = spec.body
        if length is None or width is None:
            raise PartError(f"LimitSwitch(\"{spec.name}\"): body= gives no length and width: body=(19.8, 6.4, None)",
                            source=source)
        ttp = spec.op - spec.ot
        top, over, src = case_top(spec)
        if top > ttp + 1e-9:
            raise PartError(f"LimitSwitch(\"{spec.name}\"): its total travel (op - ot = {ttp:g}) is below its case's "
                            f"top ({top:g} over the holes): check op= and ot= against its drawing", source=source)
        length = over or length
        hole_d = spec.hole_d  # the maker's (D2F's 2mm for M2: hole.clearance(..., named=True), never widened)
        r, half = hole_d / 2, spec.hole_pitch / 2
        if top <= r:
            raise PartError(f"LimitSwitch(\"{spec.name}\"): its case's top ({top:g}mm over its holes' axis: its total "
                            f"travel, op - ot) leaves no case over its {hole_d:g}mm holes: positions are mm from the "
                            f"holes' axis along the stroke; check op= and ot= against its drawing", source=source)
        if half + r >= length / 2:
            raise PartError(f"LimitSwitch(\"{spec.name}\"): its holes ({spec.hole_pitch:g} apart, {spec.hole_d:g}mm) "
                            f"break out of its {length:g}mm case: check body= and hole_pitch=", source=source)
        bottom = top - height if height is not None else -hole_d
        if bottom > -r:  # its holes stay inside its case (assumed: one hole's diameter below their axis)
            bottom = -hole_d
        case = (-length / 2, length / 2, 0.0, width, bottom, top)
        reach = length / 2 if spec.family == "lever" else width / 2
        travel = (-reach, reach, 0.0, width, ttp, spec.fp)
        post = case_post(spec)
        holes, post_at = ((half,), (-half, post[0], post[1])) if post is not None else ((-half, half), None)
        return SwitchGeometry(case, travel, holes, hole_d, (0.0, width / 2, spec.fp), (0.0, width / 2, bottom), src,
                              post_at)
    if spec.family == "inductive":
        _need(spec, ("length",), source)
        d = THREAD_D.get(spec.thread)
        if d is None:
            raise PartError(f"LimitSwitch(\"{spec.name}\"): thread= is its body's thread, one of "
                            f"{', '.join(THREAD_D)} (thread=\"M12\"), got {value_text(spec.thread)}", source=source)
        case = (-d / 2, d / 2, -d / 2, d / 2, -spec.length, 0.0)
        return SwitchGeometry(case, None, (), None, (0.0, 0.0, 0.0), (0.0, 0.0, -spec.length), OWN_CASE)
    _need(spec, ("body",), source)
    length, width, height = spec.body
    if None in spec.body:
        raise PartError(f"LimitSwitch(\"{spec.name}\"): its body= needs all three sizes, (length, width, height): "
                        f"body=(24.5, 6.3, 10.8)", source=source)
    if spec.gap >= length:
        raise PartError(f"LimitSwitch(\"{spec.name}\"): its gap ({spec.gap:g}) is no narrower than its body "
                        f"({length:g}): check gap= and body=", source=source)
    case = (-length / 2, length / 2, -width / 2, width / 2, 0.0, height)
    return SwitchGeometry(case, None, (), None, (0.0, 0.0, height * 3 / 4), (0.0, 0.0, 0.0), SLOT_DEPTH)


def _box(b: tuple) -> Box:
    x0, x1, y0, y1, z0, z1 = b
    return Box((x1 - x0) * mm, (y1 - y0) * mm, (z1 - z0) * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm, z0 * mm)


def _contact_power(s: SwitchSpec) -> Power:
    """The contacts' signal: a switch's every DC row (`ratings`: `rating` the highest-volts row, which covers every
    circuit up to its volts; `rating_for(volts)` the row for a circuit's), or none where its maker gives none (its
    `dc_note`); a sensor's supply window, residual volts and output rating."""
    where = s.origin.title if s.origin is not None else (s.source or "your SwitchSpec")
    if s.form == "contact":
        ratings = tuple((a * A, v * V) for v, a in s.dc) or None
        why = (f"; no DC rating: {s.dc_note or 'none given'}" if not s.dc else
               f"; DC rows {', '.join(f'{a:g}A at {v:g}V' for v, a in s.dc)}: rating the highest-volts row, "
               f"rating_for(volts) a circuit's" if len(s.dc) > 1 else "")
        return Power.signal("out", form="contact", ratings=ratings, source=f"{where}{why}")
    supply_v = None if s.supply is None else (s.supply[0] * V, s.supply[1] * V)
    rating = None if s.max_amps is None or s.supply is None else (s.max_amps * A, s.supply[1] * V)
    return Power.signal("out", form=s.form, supply=supply_v, rating=rating,
                        residual=None if s.residual is None else s.residual * V, source=where)


class SwitchCase(Part):
    """A limit switch's or sensor's case (the BOM row; `LimitSwitch` makes it). A lever or plunger switch: origin on
    its mounting face (y = 0, the case in +y) on the holes' axis midway between them, +z along the stroke out of the
    switch; its holes through it along y at the maker's diameter (`mount`, the screw its row's fixing names as
    hardware, `hole.clearance(..., named=True)`: M2 for D2F, whose 2mm (+0.12/0) holes take it at no clearance, which
    `screw_fits` says; M3 for V and D2HW; bare for SS's M2.3, which the catalogue lacks). The D2HW is its -C mount: one
    M3 hole (`mount`, at +x) and a Ø3 post 13 from it standing out of the mounting face (`post`, its frame on the
    face, -y, no hardware: a bracket cuts it a plain 3mm hole; its 1.5 length assumed, `D2HW_CASE`), so a bracket
    gets one tap and the BOM one screw. `contacts` on its terminal end (-z), no catalogue socket (its quick-
    connect, PCB pins or sealed leads: wire to them). An inductive sensor: its face at the origin, its body behind
    (-z), `actuator` the face's frame (+z), `mount` the face too (its two nuts clamp it in a hole of its thread),
    `contacts` its cable's end. A slot sensor: on its base (z = 0), its slot across x at the middle, `actuator` the
    beam's frame across the slot (+x), `mount` its base (PCB pins: no holes in its row)."""

    process = "none"
    material = SENSOR_PARTS
    spec: SwitchSpec = switch("D2HW_LONG_HINGE")

    def build(self):
        s = self.spec
        g = switch_geometry(s, caller_source())
        if s.family == "inductive":
            x0, x1, _, _, z0, z1 = g.case
            self.body = Cylinder((x1 - x0) / 2 * mm, (z1 - z0) * mm).at(0 * mm, 0 * mm, z0 * mm)
            self.face_frame = Datum.frame(normal="+z")
            self.mount_frame = Datum.frame(normal="-z")
            self.port("mount", self.mount_frame)
            self.port("actuator", self.face_frame)
        elif s.family == "slot":
            x0, x1, y0, y1, z0, z1 = g.case
            depth = (z1 - z0) / 2
            arm = ((x1 - x0) - s.gap) / 2
            self.body = _box((x0, x1, y0, y1, z0, z1 - depth))
            self.arm_a = _box((x0, x0 + arm, y0, y1, z1 - depth, z1))
            self.arm_b = _box((x1 - arm, x1, y0, y1, z1 - depth, z1))
            self.beam_frame = Datum.frame(at=tuple(v * mm for v in g.tip), normal="+x")
            self.port("mount", self.body.bottom)
            self.port("actuator", self.beam_frame)
        else:
            self.body = _box(g.case)
            screw = _screw(s.fixing)
            # drilled from its back (fix 5): a screw's head bears there and it runs out of the mounting face into a
            # bracket, gripping the case's width (drilled from the front, it gripped nothing)
            self.holes = Holes(_maker_holes(screw, g.hole_d * mm, named=True),
                               at=[xyz(x=x * mm, z=0 * mm) for x in g.holes]).through(self.body.back)
            self.port("mount", self.holes, face=self.body.front, **({} if screw is None else {"hardware": screw}))
            if g.post is not None:  # the D2HW's -C: a moulded post locates it, one screw holds it (review I2)
                x, d, length = g.post
                self.post_body = Cylinder(d / 2 * mm, length * mm).at(x * mm, 0 * mm, 0 * mm, axis="-y")
                self.post_frame = Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal="-y")
                self.port("post", self.post_frame)
        self.contacts_frame = Datum.frame(at=tuple(v * mm for v in g.contacts), normal="-z")
        self.port("contacts", self.contacts_frame, power=_contact_power(s), pins=switch_pins(s) or None)


class SwitchActuator(Part):
    """A lever's or plunger's swept envelope, from its total travel (op - ot) to its free position (fp), as one box
    (Decision 19): what a striker may press without a collision once `trips` names the switch. It comes with its case
    (`supplied_with`: the BOM's "comes with"). Port `tip`: the contact at its free position, +z along the stroke."""

    process = "none"
    material = SENSOR_PARTS
    supplied_with = "SwitchCase"
    spec: SwitchSpec = switch("D2HW_LONG_HINGE")

    def build(self):
        g = switch_geometry(self.spec, caller_source())
        self.body = _box(g.travel)
        self.tip_frame = Datum.frame(at=tuple(v * mm for v in g.tip), normal="+z")
        self.port("tip", self.tip_frame)


class LimitSwitch(Assembly):
    """A limit switch or homing sensor (`LimitSwitch("D2HW_ROLLER")`, `LimitSwitch("LJ12A3-4-Z/BX", wiring="no")`;
    `aicad catalog limit switch`): `case` (a `SwitchCase`, the BOM row) and, for a lever or plunger, `travel` (a
    `SwitchActuator`, its actuator's swept envelope from total travel to free position, which comes with the case).
    Positions are Omron's, from the mounting holes' axis along the stroke: origin on the mounting face (y = 0) on
    the holes' axis, +z the stroke out of the switch, the holes along y. Ports: `mount` (the case's holes, its screw
    as hardware: `joint(self.bracket.seat, self.x_switch.mount)`, `reach`), `post` (a D2HW's -C locating post, on its
    mounting face: a plain 3mm hole in the bracket takes it), `actuator` (the contact at its free
    position, +z along its stroke: the frame `trips` reads; an inductive sensor's face, a slot sensor's beam),
    `contacts` (its terminals, `power=Power.signal("out", ...)` with its DC rating or its sensor's supply window).
    `wiring` is "nc" (normally closed, grbl's advice: a broken wire reads as a trip) or "no"; a sensor whose output is
    NO only takes `wiring="no"`. `adjusted=True`: it sits on a slotted mount, set at assembly (`trips` takes no mount
    tolerance where the mount's screws pass slots along the travel, and fails one that cannot move; the fab pack notes
    the setting). A row with no drawn outline (EE-SX670's body, E2E-X4MD1's length) is
    refused naming the field to give."""

    spec: SwitchSpec = switch("D2HW_LONG_HINGE")
    wiring = "nc"
    adjusted = False

    def __init__(self, name=None, *, wiring=None, adjusted=None, **params):
        source = caller_source()
        if name is not None:
            params["spec"] = switch(name)
        super().__init__(**params)
        if wiring is not None:
            if wiring not in ("nc", "no"):
                raise PartError(f"LimitSwitch wiring= is \"nc\" (normally closed: a broken wire reads as a trip) or "
                                f"\"no\", got {value_text(wiring)}", source=source)
            self.wiring = wiring  # external state, as Nema(lead_at=): the build cache keys on it
        if adjusted is not None:
            if not isinstance(adjusted, bool):
                raise PartError(f"LimitSwitch adjusted= is True (a slotted mount, set at assembly) or False, got "
                                f"{value_text(adjusted)}", source=source)
            self.adjusted = adjusted
        if self.spec.contact == "NO" and self.wiring == "nc":
            raise PartError(f"LimitSwitch(\"{self.spec.name}\"): its output is normally open only: give "
                            f"wiring=\"no\" (electrics_ok warns limit-no), or a switch with an NC contact (SPDT: "
                            f"D2HW_ROLLER, SS-5GL)", source=source)

    def build(self):
        s = self.spec
        self.case = SwitchCase(spec=s)
        self.port("case", self.case)  # its holes for screw_fits(through=sw.case.holes) and reach
        self.port("mount", self.case.mount)
        if "post" in self.case.ports:
            self.port("post", self.case.post)
        self.port("contacts", self.case.contacts)
        if s.family in ("lever", "plunger"):
            self.travel = SwitchActuator(spec=s, designation=f"{s.name} actuator")
            self.port("actuator", self.travel.tip)
        else:
            self.port("actuator", self.case.actuator)


# --- supplies, drivers and speed controllers --------------------------------------------------------------------------

# BOX_TERMINALS (where a box's terminals sit), BOX_MASS (a box with no mass in its row) and DRIVER_EARS are
# `aicad.electrics.device_catalogue`'s, named in each row's catalogue reply ("assumed") and in its ports' power sources
# a Mean Well series' base holes as (x from the terminal end, y from the -y long edge) and the face they are in,
# from datasheets.md (each its `Source`); SE-600's are in its -y side (z from its base), none in its base
SUPPLY_HOLES = {
    "LRS-350": ("bottom", ((32.5, 32.5), (32.5, 82.5), (182.5, 32.5), (182.5, 82.5)), MW_LRS350_HOLES),
    "LRS-600": ("bottom", ((33.5, 37.5), (33.5, 87.5), (183.5, 37.5), (183.5, 87.5)), MW_LRS600_HOLES),
    "RSP-500": ("bottom", ((39.3, 19.0), (39.3, 108.0), (199.0, 19.0), (199.0, 108.0), (88.0, 69.0)), MW_RSP500_HOLES),
    "LRS-50": ("bottom", ((20.5, 40.5), (75.5, 40.5)), MW_LRS50_HOLES),
    "SE-600": ("front", ((11.0, 30.0), (11.0, 50.0), (231.0, 30.0), (231.0, 50.0)), MW_SE600_HOLES),
}
# a series' AC input window (VAC): the low end its low-line curve's first point (each curve's Source), the high end
# 264, read on the LRS-350's curve only (assumed for the others: the family's); the SE-600's is switch-selected (90 to
# 132 or 180 to 264): the window spans both. The AC input is never checked (mains, spec §9)
SUPPLY_AC = {"LRS-350": ((90, 264), MW_LRS350_CURVE, "read"), "LRS-600": ((90, 264), MW_LRS600_CURVE, "assumed"),
             "RSP-500": ((85, 264), MW_RSP500_CURVE, "assumed"), "LRS-50": ((85, 264), MW_LRS50_CURVE, "assumed"),
             "SE-600": ((90, 264), MW_SE600_CURVE, "assumed; switch-selected 90 to 132 or 180 to 264")}
STRIP_PITCH = 9.5  # mm: the Mean Well strips' drawn pitch (datasheets.md)
# a series' terminal blocks, from datasheets.md's terminal lines (Task 4 review M7): (the AC input's socket, its
# positions, the DC output's socket, its positions, the output block's end: -1 the input's end, 1 the far end); one
# strip where both name one socket (the LRS-350's and LRS-600's nine, the LRS-50's five), else two blocks side by
# side on one end (RSP-500's TB1 and TB2: assumed side by side) or one at each end (SE-600), each centred
SUPPLY_STRIPS = {"LRS-50": ("MW_BARRIER_5", (1, 2, 3), "MW_BARRIER_5", (4, 5), -1),
                 "RSP-500": ("MW_BARRIER_3", (1, 2, 3), "MW_BARRIER_6", (1, 2, 3, 4, 5, 6), -1),
                 "SE-600": ("MW_BARRIER_3", (1, 2, 3), "MW_BARRIER_6", (1, 2, 3, 4, 5, 6), 1)}
MW_STRIP = ("MW_BARRIER", (1, 2, 3), "MW_BARRIER", (4, 5, 6, 7, 8, 9), -1)  # the LRS-350's and LRS-600's nine


def _strip_across(ac: tuple, dc: tuple, one_strip: bool, same_end: bool) -> tuple:
    """The AC and DC terminals' places across the face (mm from its middle): one strip's positions at the pitch;
    two blocks on one end side by side as one row; one block at each end, each centred."""
    if one_strip or same_end:
        row = list(ac) + ([p + len(ac) for p in dc] if not one_strip else [])
        dc_pos = dc if one_strip else tuple(p + len(ac) for p in dc)
        n = max(row + list(dc_pos))
        mid = (n + 1) / 2
        return ((sum(ac) / len(ac) - mid) * STRIP_PITCH, (sum(dc_pos) / len(dc_pos) - mid) * STRIP_PITCH)
    return (0.0, 0.0)


def _series(name: str) -> str:
    return name.rsplit("-", 1)[0]


def _box_material(part, mass) -> str:
    return f"elec_{part.spec.name.lower().replace('-', '_')}" if mass else "pcb_assembly"


def _box_density(part, name: str, mass, cut: float = 0.0) -> Quantity | None:
    """The effective density of a device whose row gives its mass (g): its mass over its outline box, less `cut` (mm³:
    what its drawn solid leaves out of the box, a driver's space over its ears)."""
    if not mass or name != _box_material(part, mass):
        return None
    sx, sy, sz = part.spec.size
    return Quantity(mass / ((sx * sy * sz - cut) / 1000), "density")


def _sized(part, what: str, example: str):
    s = part.spec
    if s.size is None:
        raise PartError(f"{type(part).__name__}(\"{s.name}\"): its row has no size=, which its part needs: give "
                        f"{example} (length, width, height, mm) from its drawing", source=caller_source())
    return tuple(v * mm for v in s.size)


class PowerSupply(Part):
    """A mains supply (`PowerSupply("LRS-350-48")`; `aicad catalog psu`): its outline box, origin at its base's centre,
    its terminal strip's end at -x. Ports: `mount` (its tapped holes as the maker draws them, their thread as
    hardware: the LRS-350's 4 x M4 L = 3 in its base, so `screw_fits` holds a screw to 3mm of thread; the SE-600's in
    its -y side), `dc_out` (`Power.out(volts, amps, peak=)`, its block as hardware: rated at the port, Decision 14),
    `ac_in` (`Power.into((90*V, 264*V), ac=True, ac_amps=, feeds=("dc_out",), rated=)`: W4, its row's input current
    at rated load, scaled by its output's load; checked once a cable reaches it), `fg` (`Power.earth()`: W4, its FG
    terminal, the strip's position after its AC pair). The terminals sit on the -x end at
    mid-height (assumed, `BOX_TERMINALS`), the SE-600's output at its +x end. Its blocks are its series' (review M7):
    the LRS-350's and LRS-600's nine-position `MW_BARRIER`, the LRS-50's five (`MW_BARRIER_5`), the RSP-500's and
    SE-600's three-position input (`MW_BARRIER_3`) and six-position output (`MW_BARRIER_6`). It weighs as a board's
    envelope (`BOX_MASS`, assumed: the rows give no mass)."""

    process = "none"
    spec: SupplySpec = supply("LRS-350-48")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = supply(name)
        super().__init__(**params)

    @property
    def material(self) -> str:
        return _box_material(self, None)

    def thread_source(self, holes) -> str | None:
        """W3 fix batch 14: the maker's word for `holes`' drawn depth (`hole_checks`' bought-thread rule): a catalogue
        row's base_thread depth with its source; None where the depth is assumed (a supply of your own, drawn 3mm,
        or a row whose depth is unpublished)."""
        from aicad.electrics.device_catalogue import SUPPLIES

        s = self.spec
        if holes is not getattr(self, "mount_holes", None) or s.base_thread is None or s.base_thread[2] is None:
            return None
        if SUPPLIES.get(s.name.strip().upper()) is not s or _series(s.name) not in SUPPLY_HOLES:
            return None
        src = s.field_sources.get("base_thread")
        if src is None:
            return None
        return src.title

    def build(self):
        s = self.spec
        L, W, H = _sized(self, "size", "size=(215, 115, 30)")
        self.body = Box(L, W, H)
        holes = SUPPLY_HOLES.get(_series(s.name))
        thread = None if s.base_thread is None else _SCREWS.get(s.base_thread[1])
        depth = None if s.base_thread is None else s.base_thread[2]
        if holes is not None and thread is not None:
            face, points, _ = holes
            if face == "bottom":
                at = [xyz(x=(x - L.value / 2) * mm, y=(y - W.value / 2) * mm) for x, y in points]
                self.mount_holes = Holes(tapped(thread), depth * mm, at=at).through(self.body.bottom)
            else:
                at = [xyz(x=(x - L.value / 2) * mm, z=z * mm) for x, z in points]
                self.mount_holes = Holes(tapped(thread), depth * mm, at=at).through(self.body.front)
            self.port("mount", self.mount_holes, hardware=thread)
        elif s.holes is not None and thread is not None:  # a supply of your own: its spacing, centred (assumed)
            a, b = s.holes
            at = [xyz(x=u * a / 2 * mm, y=v * b / 2 * mm) for u in (-1, 1) for v in (-1, 1)]
            self.mount_holes = Holes(tapped(thread), (depth or 3) * mm, at=at).through(self.body.bottom)
            self.port("mount", self.mount_holes, hardware=thread)
        else:
            self.port("mount", self.body.bottom)
        ac_block, ac_pos, dc_block, dc_pos, out_end = SUPPLY_STRIPS.get(_series(s.name), MW_STRIP)
        ac_y, dc_y = _strip_across(ac_pos, dc_pos, ac_block == dc_block, out_end < 0)
        self.ac_frame = Datum.frame(at=(-L / 2, ac_y * mm, H / 2), normal="-x")
        self.dc_frame = Datum.frame(at=(out_end * L / 2, dc_y * mm, H / 2), normal="+x" if out_end > 0 else "-x")
        peak = None if s.peak is None else s.amps * s.peak[0] / 100 * A
        where = s.origin.title if s.origin is not None else (s.source or "your SupplySpec")
        window, _, high = SUPPLY_AC.get(_series(s.name), ((90, 264), None, "assumed: the Mean Well family's"))
        placed = f"; its terminals' place on the face assumed ({BOX_TERMINALS.title})"
        pins = supply_pins(s, _series(s.name))  # W5: its strip's terminals (a supply of your own: derived)
        self.port("dc_out", self.dc_frame, hardware=socket(dc_block), pins=pins.get("dc_out"), isolated=True,
                  power=Power.out(s.volts * V, s.amps * A, peak=peak,
                                  source=f"{where}: rated at its output port{placed}"))
        # W4: its input current at rated load (the row's at 115 and 230V), scaled by its output's load where the
        # circuit knows it; a row with none draws nothing found (the circuit says so)
        drawn = {} if s.ac_amps is None else dict(
            ac_amps=((115 * V, s.ac_amps[0] * A), (230 * V, s.ac_amps[1] * A)), feeds=("dc_out",),
            rated=s.watts * WATT, basis=basis_of(s.source_of("ac_amps")))
        current = "" if s.ac_amps is None else (f"; {s.ac_amps[0]:g}A at 115V, {s.ac_amps[1]:g}A at 230V at rated "
                                                f"load ({s.source_of('ac_amps').title})")
        self.port("ac_in", self.ac_frame, hardware=socket(ac_block), pins=pins.get("ac_in"),
                  power=Power.into((window[0] * V, window[1] * V), ac=True, **drawn,
                                   source=f"{where}: its AC input window, the low end its low-line curve's first "
                                          f"point, the 264V top {high}{current}{placed}"))
        # W4: its FG terminal, the strip's position after its AC pair (the Mean Well strips' L, N, FG), its bond
        self.fg_frame = Datum.frame(at=(-L / 2, (ac_y + STRIP_PITCH) * mm, H / 2), normal="-x")
        self.port("fg", self.fg_frame, hardware=socket(ac_block), pins=pins.get("fg"),
                  power=Power.earth(source=f"{where}: its FG terminal (class I){placed}"))


# the three catalogue drivers' base holes (x from one end, y from one long edge), DM556_OUTLINE's Figure 1: 112 apart
# lengthwise (centred on the 118: assumed), rows 25.3 and 47.8 from one long edge (the drawing's)
DRIVER_HOLES = (((3.0, 25.3), (3.0, 47.8), (115.0, 25.3), (115.0, 47.8)), DM556_OUTLINE)
DRIVER_P2 = 5.08  # mm: BLOCK_508_DEVICE's pitch (assumed by W3 Task 2)
EAR_LENGTH, EAR_THICK = 6.0, 3.0  # mm, DRIVER_EARS (assumed: Figure 1 draws neither): each end's ear, its hole 3 in


class StepperDriver(Part):
    """A stepper driver (`StepperDriver("DM556")`; `aicad catalog stepper driver`): its outline box, origin at its base's
    centre. Ports: `mount` (its four Ø3.5 base holes, 112 apart and 22.5 across, as Figure 1 draws them, for M3 from
    above through its end ears: each ear 6 long and 3 thick under the open space beside the case, `DRIVER_EARS`,
    assumed: Figure 1 draws neither, so `screw_fits(M3, ...)` grips 3mm, not the box's height (review M1); the
    recommended side slots are not modelled; a driver of your own with other `holes` keeps them through its box,
    centred, assumed), `dc_in` (`Power.into(volts, feeds=("motor",), share=0.67)`: Gecko's ceiling of the motor's
    current), `motor` (`Power.out(None, <its peak current>, set_by="motor")`: the motor's own current, within its
    range), both on its P2 block (`BLOCK_508_DEVICE`), and `control` (`Power.signal("in", form="logic")`: P1); `microsteps` its microstep setting (its switches; 0, the default,
    not set: `controller_ok` asks for it). The blocks
    sit on its -y long side at mid-height, P2 toward +x, P1 toward -x (assumed). Its material weighs its row's mass;
    a row with none weighs as a board's envelope (assumed)."""

    process = "none"
    spec: DriverSpec = driver("DM556")
    microsteps = 0  # its microstep setting (its DIP switches): 0 not set; `controller_ok` reads it

    def __init__(self, name=None, *, microsteps=None, **params):
        source = caller_source()
        if name is not None:
            params["spec"] = driver(name)
        super().__init__(**params)
        if microsteps is not None:
            if isinstance(microsteps, bool) or not isinstance(microsteps, int) or not 1 <= microsteps <= 512:
                raise PartError(f"StepperDriver microsteps= is the microstep setting on its switches, a whole number "
                                f"from 1 (full steps) to 512 (microsteps=8: 1600 pulses a turn of a 200-step motor), "
                                f"got {value_text(microsteps)}", source=source)
            self.microsteps = microsteps  # external state, as LimitSwitch(wiring=): the build cache keys on it

    @property
    def material(self) -> str:
        return _box_material(self, self.spec.mass)

    def own_density(self, name: str):
        s = self.spec
        cut = 0.0 if not s.ears else 2 * EAR_LENGTH * s.size[1] * (s.size[2] - EAR_THICK)
        return _box_density(self, name, s.mass, cut)

    def build(self):
        s = self.spec
        L, W, H = _sized(self, "size", "size=(118, 75.5, 34)")
        ears = s.ears  # its base plate, the ears 3 thick (DRIVER_EARS, assumed), the case on it between them
        self.body = Box(L, W, EAR_THICK * mm if ears else H)
        if s.holes is not None:
            if s.holes == (112, 22.5):  # the catalogue's drawing (DM556, DM556T, DM542T)
                pts = [((x - L.value / 2), (y - W.value / 2)) for x, y in DRIVER_HOLES[0]]
            else:  # your own: its spacing, centred (assumed)
                pts = [(u * s.holes[0] / 2, v * s.holes[1] / 2) for u in (-1, 1) for v in (-1, 1)]
            self.mount_holes = Holes(_maker_holes(M3, 3.5 * mm), at=[xyz(x=x * mm, y=y * mm) for x, y in pts]
                                     ).through(self.body.top)
            self.port("mount", self.mount_holes, face=self.body.bottom, hardware=M3)
        else:
            self.port("mount", self.body.bottom)
        if ears:  # after the holes: drilled from the ears' top, which the case does not cover
            self.case = Box((L.value - 2 * EAR_LENGTH) * mm, W, H - EAR_THICK * mm).at(0 * mm, 0 * mm, EAR_THICK * mm)
        p2 = [L.value / 2 - 30 + i * DRIVER_P2 for i in range(6)]  # +Vdc, GND, A+, A-, B+, B-
        self.dc_frame = Datum.frame(at=((p2[0] + p2[1]) / 2 * mm, -W / 2, H / 2), normal="-y")
        self.motor_frame = Datum.frame(at=(sum(p2[2:]) / 4 * mm, -W / 2, H / 2), normal="-y")
        self.control_frame = Datum.frame(at=(-L / 4, -W / 2, H / 2), normal="-y")
        where = s.origin.title if s.origin is not None else (s.source or "your DriverSpec")
        placed = f"; its terminals' place on the face assumed ({BOX_TERMINALS.title})"
        block = socket(s.socket)
        pins = driver_pins(s)  # W5: P1 and P2's terminals (a driver of your own: derived)
        self.port("dc_in", self.dc_frame, hardware=block, pins=pins.get("dc_in"),
                  power=Power.into((s.volts[0] * V, s.volts[1] * V), feeds=("motor",), share=s.share,
                                   basis=basis_of(s.source_of("share")),  # W3 fix batch 16: its share's own kind
                                   source=f"{where}; share {s.share:g}: Gecko's ceiling of the motor's current"
                                          f"{placed}"))
        self.port("motor", self.motor_frame, hardware=block, pins=pins.get("motor"),
                  power=Power.out(None, s.amps[1] * A, set_by="motor", basis=basis_of(s.source_of("amps")),
                                  source=f"{where}: {s.amps[0]:g} to {s.amps[1]:g}A peak, set by its switches"
                                         f"{placed}"))
        self.port("control", self.control_frame, pins=pins.get("control"), isolated=True,  # opto inputs
                  power=Power.signal("in", form="logic", source=f"{where}: P1, PUL/DIR/ENA (opto inputs){placed}"))


class SpeedController(Part):
    """A spindle's speed controller (`SpeedController("KIT_GOVERNOR_500W")`; `aicad catalog governor`): its outline box
    (the kit governor's is assumed: GOVERNOR_SIZE), origin at its base's centre. Ports on its -x end at mid-height
    (assumed; W4: `places=` gives a port's place where you know it): `ac_in` (`Power.into(window, ac=True, ac_amps=,
    feeds=("spindle",), rated=)`, a mains-in governor, its input current at its rated output scaled by its spindle's
    draw; with `pe`, its case's earth, class I assumed) or `dc_in` (`Power.into(window,
    feeds=("spindle",), share=1.0)`: assumed, a PWM board draws at most its load's current), `spindle` (`Power.out(
    <its top volts>, amps)`), and `control` (`Power.signal("in", form="analog", volts=<its control_volts>)`: 0 to
    10V) where its row gives `control_volts`, an external analog input (a knob-only board has none). `mount`: its
    base (no holes are published). Its in and spindle terminals are a `DEVICE_BLOCK` (fab gaps 2026-11-07: a
    ferrule on each core; their type, pitch and rating unpublished, rated at the port). Its material weighs its row's mass, else a board's envelope (assumed)."""

    process = "none"
    spec: ControllerSpec = controller("KIT_GOVERNOR_500W")
    places: dict = {}  # W4: a port's place where you know it, {"ac_in": ((x, y, z), "+z")}: mm in its own frame

    def __init__(self, name=None, *, places=None, **params):
        if name is not None:
            params["spec"] = controller(name)
        super().__init__(**params)
        if places is not None:
            if not isinstance(places, dict):
                raise PartError(f"SpeedController places= is {{port: ((x, y, z), normal)}}, got "
                                f"{value_text(places)}", source=caller_source())
            self.places = places  # external state, as LimitSwitch(wiring=): the build cache keys on it

    def _frame(self, name: str, at: tuple, normal: str):
        """W4: port `name`'s frame: its `places` entry where given (its place known), else the assumed one."""
        if name not in self.places:
            return Datum.frame(at=at, normal=normal), False
        got = self.places[name]
        ok = (isinstance(got, (tuple, list)) and len(got) == 2 and isinstance(got[0], (tuple, list))
              and len(got[0]) == 3 and all(isinstance(v, (int, float)) for v in got[0]) and isinstance(got[1], str))
        if not ok:
            raise PartError(f'SpeedController("{self.spec.name}"): places["{name}"] is ((x, y, z), normal): mm in its '
                            f'own frame, origin at its base\'s centre, and the way its terminal faces, '
                            f'places={{"{name}": ((-57.5, -38, 41), "+z")}}; got {got!r}', source=caller_source())
        return Datum.frame(at=tuple(v * mm for v in got[0]), normal=got[1]), True

    @property
    def material(self) -> str:
        return _box_material(self, self.spec.mass)

    def own_density(self, name: str):
        return _box_density(self, name, self.spec.mass)

    def build(self):
        s = self.spec
        L, W, H = _sized(self, "size", "size=(145, 91, 41)")
        self.body = Box(L, W, H)
        self.port("mount", self.body.bottom)
        where = s.origin.title if s.origin is not None else (s.source or "your ControllerSpec")
        placed = f"; its terminals' place on the face assumed ({BOX_TERMINALS.title})"
        window = (s.volts_in[0] * V, s.volts_in[1] * V)
        pins = controller_pins(s)  # W5: its terminals, typical (a controller of your own: derived)
        self.in_frame, own = self._frame("ac_in" if s.ac_in else "dc_in", (-L / 2, -W / 4, H / 2), "-x")
        self.spindle_frame = Datum.frame(at=(-L / 2, 0 * mm, H / 2), normal="-x")
        if s.ac_in:
            # W4: its input current at its rated output, scaled by its spindle's draw; its case's earth (`pe`, class
            # I assumed: a metal case on mains), beside its input
            drawn = {} if s.ac_amps is None else dict(
                ac_amps=((115 * V, s.ac_amps[0] * A), (230 * V, s.ac_amps[1] * A)), feeds=("spindle",),
                rated=s.volts_out[1] * s.amps * WATT, basis=basis_of(s.source_of("ac_amps")))
            current = "" if s.ac_amps is None else (f"; {s.ac_amps[0]:g}A at 115V, {s.ac_amps[1]:g}A at 230V at its "
                                                    f"rated output ({s.source_of('ac_amps').title})")
            at = "; its place given (places=)" if own else placed
            self.port("ac_in", self.in_frame, hardware=socket("DEVICE_BLOCK"), pins=pins.get("ac_in"), power=Power.into(window, ac=True, **drawn,
                                                               source=f"{where}: mains in{current}{at}"))
            if own:  # beside a given input, 10mm toward +x of its own frame (assumed)
                (x, y, z), n = self.places["ac_in"]
                self.pe_frame, _ = self._frame("pe", ((x + 10) * mm, y * mm, z * mm), n)
            else:
                self.pe_frame, _ = self._frame("pe", (-L / 2, -3 * W / 8, H / 2), "-x")
            self.port("pe", self.pe_frame, pins=pins.get("pe"),
                      power=Power.earth(source=f"{where}: its case's earth (class I assumed: a metal case on "
                                               f"mains){placed}"))
        else:
            self.port("dc_in", self.in_frame, hardware=socket("DEVICE_BLOCK"), pins=pins.get("dc_in"),
                      power=Power.into(window, feeds=("spindle",), share=1.0, basis="assumed",
                                       source=f"{where}; share 1.0 assumed: a PWM board draws at most its load's "
                                              f"current{placed}"))
        # W5 fix batch 3: its spindle output is low-side switched (common=False): its M- is the switching MOSFET's
        # drain, not its 0V, so the nets never join it to its control's GND (controller_pins says so in M-'s source)
        self.port("spindle", self.spindle_frame, hardware=socket("DEVICE_BLOCK"), pins=pins.get("spindle"),
                  common=False,
                  power=Power.out(s.volts_out[1] * V, s.amps * A,
                                  source=f"{where}: {s.volts_out[0]:g} to {s.volts_out[1]:g}V, {s.amps:g}A{placed}"))
        if s.control_volts is not None:  # review M6: its external analog input, by its field, never its text
            self.control_frame = Datum.frame(at=(-L / 2, W / 4, H / 2), normal="-x")
            self.port("control", self.control_frame, pins=pins.get("control"),
                      power=Power.signal("in", form="analog", volts=s.control_volts * V,
                                         source=f"{where}: {s.control or 'its analog input'}, 0 to "
                                                f"{s.control_volts:g}V{placed}"))


__all__ = ["CASE_TOPS", "LimitSwitch", "PowerSupply", "SpeedController", "StepperDriver", "SwitchActuator",
           "SwitchCase", "SwitchGeometry", "switch_geometry"]

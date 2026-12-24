"""Motors and couplers (D1 spec §1): `Nema` and `Coupler`, bought-in parts with sourced dimensions
(`aicad.kits.mech.catalogue.data`). Pure Python."""
import math

from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.power import Power, basis_of
from aicad.core.sketch import Sketch
from aicad.core.units import A, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.hole import tapped
from aicad.kits.mech.catalogue.data import CouplerSpec, NemaSpec, coupler, nema
from aicad.cards import plain
from aicad.parts.bought import PartError, maker_holes, screw_hardware
from aicad.parts import set_screw

# How far a NEMA 23's body stands back from each flange hole's axis behind the flange: an M5 washer's Ø10 (typical,
# so a nut and washer fit behind; the drawings read give the flange, not the body's corners)
NUT_ROOM = 5 * mm

# `Nema(lead_at=)`: each side its lead may leave, square to the shaft, as (u, v) in its own x, y, and the turn about
# its shaft from the drawing's -y (counterclockwise seen from +z), which turns the D-flat (+y as drawn) with it
LEAD_SIDES = {"-y": ((0, -1), 0), "+x": ((1, 0), 90), "+y": ((0, 1), 180), "-x": ((-1, 0), -90)}


def _lead_side(side, source) -> tuple:
    """`((u, v), turn)` of a `lead_at=` side, else `bad-part` naming the four."""
    if not (isinstance(side, str) and side in LEAD_SIDES):
        raise PartError(f'Nema lead_at is the side its lead leaves, square to its shaft, in its own axes: "+x", "-x", '
                        f'"+y" or "-y" (the drawing\'s -y unless given; it turns the motor on its square of screws), '
                        f"got {value_text(side)}", source=source)
    return LEAD_SIDES[side]


class Nema(Part):
    """A NEMA 14, 17 or 23 stepper (`Nema(17, length=40*mm)`; the body lengths are the drawings' families;
    `torque=` (holding, N·m) and `inertia=` (rotor, g·cm²) from your motor's datasheet replace the NEMA 17 table's).
    Origin the flange face's centre, +z out of it: the body behind (−z), the pilot boss and the shaft in front,
    the D-flat the shaft's last `flat_length` facing +y, the connector's keep-out at the rear on −y. Ports: `face`
    (the flange face, n +z: `joint(self.plate.seat, self.motor.face)`), `shaft` (the boss face on the axis, n along the
    shaft), `shaft_tip`, `screws` (the tapped holes, the Holes `screw_holes`: `screw_fits(M3, 8*mm, through=plate.holes,
    into=motor.screw_holes)`), `lead` (W1: where its cable leaves, the connector keep-out's face, n out of the motor:
    a `Cable`'s end). `lead=` names its stock lead (`Nema(17, 40*mm, lead="LEAD_17HS19")`; a NEMA 23 model's own).
    `lead_at=` the side its lead leaves, square to the shaft in its own axes ("+x", "-x", "+y" or "-y"; the drawing's
    "-y" unless given): the motor turned on its shaft a quarter or half turn, as its
    square of screws lets you mount it, so its connector keep-out and `lead` port leave that side and the shaft's
    D-flat turns with them (it faces away from the lead); its face, screws and body read the same. It saves turning
    the motor's placement to bring the junction where the route wants it. W3: its `lead` carries
    `power=Power.into(None, amps=<its winding current>)` where its spec gives one (its driver sets the volts).
    R1: a NEMA 23 `model` (`Nema(23, model="23HS22-2804S")`, `Nema(23, model="PKP268D28M-L")`: `aicad catalog
    nema23`) brings its length, shaft, holding torque, rotor inertia and Novanta's pull-out curves by supply (read by
    `drives(..., supply=)`), a braked model its `spec.brake`; `brake=` a power-off brake's static torque from your
    datasheet. R2: `holding=` its holding stiffness at standstill (N·m per radian, `holding=60*N*m`): no maker
    publishes it, so `tip_ok` ends a ball-screw drive's spring at its coupler and names the motor's break-even when it
    is absent.
    NEMA 23 is through-bolted: its `screws` are the drawing's Ø5.0 holes through its `flange_t` flange (typical
    5mm), each `hole.clearance(M4, d=5*mm)` (R1: Novanta's 5.0 +/-0.25 clears an M4, not an M5), and the body behind
    is relieved at the corners so a nut and washer (up to M5's) sit behind each hole.

    Its material is `stepper_motor`, an effective density: the solid body weighs what a motor does (280g for a
    NEMA 17-40, Leison/Hanpose 17HS4401)."""

    traits = frozenset({"motor", "drive", "lead"})  # `aicad.traits`

    process = "none"
    material = "stepper_motor"
    spec: NemaSpec = nema(17)
    lead_at = "-y"  # the side its lead leaves (`Nema(..., lead_at="+x")`): the drawing's
    holding = None  # R2: its holding stiffness at standstill, N·m per radian (given: no maker publishes it)

    def __init__(self, size=None, length=None, torque=None, inertia=None, *, model=None, brake=None, lead=None,
                 lead_at=None, holding=None, **params):
        source = caller_source()
        if any(v is not None for v in (size, length, torque, inertia, model, brake, lead)):
            # a model with no size is refused naming Nema(23, model=...): the models are NEMA 23s
            params["spec"] = nema(17 if size is None and model is None else size, length, torque, inertia,
                                  model=model, brake=brake, lead=lead)
        super().__init__(**params)
        if lead_at is not None:  # external state, so the build cache keys on it and a fresh copy keeps it
            self.lead_at = lead_at
        _lead_side(self.lead_at, source)
        if holding is not None:  # R2: its stiffness holding the shaft, in a ball-screw drive's series (tip_ok)
            holding = require(holding, "torque", "Nema holding= (its holding stiffness, N·m per radian: "
                              "holding=60*N*m)", source)
            if not holding.value > 0:
                raise PartError(f"Nema holding={holding}: holding= is its holding stiffness, N·m per radian, over 0 "
                                f"(no maker publishes it: measure the shaft's turn under a known torque at its holding "
                                f"current)", source=source)
            self.holding = holding

    def build(self):
        s = self.spec
        (lu, lv), turn = _lead_side(self.lead_at, self._call_source)
        f, L = plain(s.flange), plain(s.length)
        if s.flange_hole is None:  # NEMA 14 and 17: the screws go into the body's tapped holes
            self.body = Box(f, f, L).at(0 * mm, 0 * mm, -L)
        else:  # NEMA 23: a flange, and a body behind it with its corners cut back clear of a nut on each hole
            t = plain(s.flange_t)
            self.body = Box(f, f, t).at(0 * mm, 0 * mm, -t)
            cut = f.value - s.bolts.value + NUT_ROOM.value * math.sqrt(2)  # each corner's chamfer leg
            h, a = f.value / 2, f.value / 2 - cut
            corners = [(h, -a), (h, a), (a, h), (-a, h), (-h, a), (-h, -a), (-a, -h), (a, -h)]
            self.back_frame = Datum.frame(at=(0 * mm, 0 * mm, -t), normal="-z")
            self.stack = Extrude(Sketch.polygon(points=[(u * mm, v * mm) for u, v in corners]).on(self.back_frame),
                                 L - t)
        self.pilot = Cylinder(plain(s.pilot) / 2, plain(s.pilot_h))
        round_part = plain(s.shaft_length) - plain(s.flat_length)
        self.shaft_round = Extrude(Sketch.circle(plain(s.shaft) / 2).on(self.pilot.top), round_part)
        flat_on = self.shaft_round.end
        if turn:  # lead_at=: the flat turns with the lead (the motor turned on its shaft)
            self.flat_frame = Datum.frame(self.shaft_round.end, turn=turn * deg)
            flat_on = self.flat_frame
        self.shaft_flat = Extrude(Sketch.d_shape(plain(s.shaft), plain(s.flat)).on(flat_on), plain(s.flat_length))
        w, h, proud = (plain(c) for c in s.connector)
        sx, sy = (w, proud) if lu == 0 else (proud, w)  # its x and y sizes: its width along the side, its proud out
        self.connector = Box(sx, sy, h).at((f / 2 + proud / 2) * lu, (f / 2 + proud / 2) * lv, -L)
        # W1: where its cable leaves, the connector keep-out's outer face, n out of the motor (typical: MOONS' callouts
        # put the exit there; no drawing gives the spot), on the side lead_at= names
        self.lead_frame = Datum.frame(at=((f / 2 + proud) * lu, (f / 2 + proud) * lv, -L + h / 2),
                                      normal=self.lead_at)
        if s.tapped is not None:
            self.screw_holes = Holes(tapped(s.screw), plain(s.tapped), at=s.pattern()).through(self.body.top)
        else:  # NEMA 23 (R1): the drawing's Ø5.0 for its screw (M4), from the flange's back: the bolt's head behind
            # the flange, in the relieved corner, its shank through into the plate (a spec naming no screw: bare)
            self.screw_holes = Holes(maker_holes(s.screw, s.flange_hole), at=s.pattern()).through(self.back_frame)
        self.face_frame = Datum.frame(normal="+z")
        self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, plain(s.pilot_h)), normal="+z")
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, plain(s.pilot_h) + plain(s.shaft_length)), normal="+z")
        self.port("face", self.face_frame, hardware=s)
        self.port("shaft", self.shaft_frame)
        self.port("shaft_tip", self.tip_frame)
        self.port("screws", self.screw_holes, **screw_hardware(s.screw))
        # W5: its four coil ends, named by its stock lead's colours where its row gives them (lead_pins)
        from aicad.kits.wiring.device_pins import lead_pins

        self.port("lead", self.lead_frame, power=_lead_power(s), pins=lead_pins(s.lead))

    def turns_with(self, port) -> tuple | None:
        """The volume that turns with what is fixed on its shaft (a hub or pulley in `mech.Spin(hub,
        about=motor.shaft)`): `(radius, from, to)`, mm along `port`'s n from its origin, for its `shaft` and
        `shaft_tip` ports; None for any other. The shaft stays part of its one body (its BOM, mass and drawings as
        before): a spin leaves this volume out of the motor's still body instead."""
        return shaft_turns(self, port)


def shaft_turns(motor, port) -> tuple | None:
    """`(radius, from, to)` (mm along `port`'s n from its origin) of the shaft of `motor` (its `spec.shaft` and
    `spec.shaft_length`) for its `shaft` and `shaft_tip` ports; None for any other: what turns with a hub on it."""
    if port.owner is not motor or port.name not in ("shaft", "shaft_tip"):
        return None
    r, length = motor.spec.shaft.value / 2, motor.spec.shaft_length.value
    return (r, 0.0, length) if port.name == "shaft" else (r, -length, 0.0)


def _lead_power(s) -> Power | None:
    """W3: a motor's lead draws its winding current at the volts its driver sets (`Power.into(None, amps=)`); None
    for a motor whose spec gives no winding current (no figure, no power). Its source names the current's own
    `Source` (the row's listing), never its pull-out curve's."""
    current = getattr(s.torque, "current", None)
    if current is None:
        return None
    src = getattr(s.torque, "current_source", None)
    return Power.into(None, amps=current * A, basis=basis_of(src), source=f"its winding current {current:g}A "
                                                    f"({src.title if src else 'no source given with it'})")


class Coupler(Part):
    """A helical shaft coupler (`Coupler(5*mm, 8*mm)`, vendor-typical Ø19 x 25mm): z 0 to its length, the d1 bore
    from the bottom, d2 from the top. Ports `end_a`/`end_b` (its end faces), `seat_a`/`seat_b` (where each shaft's
    tip sits, 0.5mm either side of the middle: `joint(self.motor.shaft_tip, self.coupler.seat_a)`), `set_a`/`set_b`
    (the set screws' sockets on its side, n +x, hardware an M3 set screw, ISO 4026's 1.5mm key; M4 with a 6.35mm
    bore: `reach(self.coupler.set_a)`). R1: Misumi's clamping slit, Oldham and jaw couplings with their rated torque
    and stiffness, `Coupler(6.35*mm, 8*mm, kind="slit")` (the 25mm class, 2N·m; `od=20*mm` the 20mm's 1N·m), their
    `set_a`/`set_b` the clamp screws (cap screws, M2.5 or M3)."""

    traits = frozenset({"drive"})

    process = "none"
    material = "aluminium_6061"
    spec: CouplerSpec = coupler()

    def __init__(self, d1=None, d2=None, kind="helical", od=None, spider=None, **params):
        if d1 is not None or d2 is not None or kind != "helical" or od is not None or spider is not None:
            params["spec"] = coupler(5 * mm if d1 is None else d1, 8 * mm if d2 is None else d2, kind, od, spider)
        super().__init__(**params)

    def build(self):
        s = self.spec
        L, r = plain(s.length), plain(s.od) / 2
        self.body = Cylinder(r, L)
        self.bore_a = Holes(plain(s.d1), L / 2 + 1 * mm).through(self.body.bottom)
        self.bore_b = Holes(plain(s.d2), L / 2).through(self.body.top)
        e = plain(s.set_from_end)
        self.end_a_frame = Datum.frame(normal="-z")
        self.end_b_frame = Datum.frame(at=(0 * mm, 0 * mm, L), normal="+z")
        self.seat_a_frame = Datum.frame(at=(0 * mm, 0 * mm, L / 2 - 0.5 * mm), normal="-z")
        self.seat_b_frame = Datum.frame(at=(0 * mm, 0 * mm, L / 2 + 0.5 * mm), normal="+z")
        self.set_a_frame = Datum.frame(at=(r, 0 * mm, e), normal="+x")
        self.set_b_frame = Datum.frame(at=(r, 0 * mm, L - e), normal="+x")
        self.port("end_a", self.end_a_frame, hardware=s)
        self.port("end_b", self.end_b_frame)
        self.port("seat_a", self.seat_a_frame)
        self.port("seat_b", self.seat_b_frame)
        # a grub screw (ISO 4026's key), or a clamping hub's cap screw (R1: DIN 912's key)
        screw = s.set_screw if s.clamped else set_screw(s.set_screw)
        self.port("set_a", self.set_a_frame, hardware=screw)
        self.port("set_b", self.set_b_frame, hardware=screw)

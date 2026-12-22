"""The `Bed` that `tests/test_trips.py` and `tests/test_fuzz_trips.py` check `mech.trips_ok` on (W3 Task 8): a base
plate, a carriage on a `mech.Slide` (0 to 100mm along +x), a switch on a bracket past the high end, an end block (the
hard stop) beyond it, and, by `layout`, a dog or an aluminium flag on the carriage. Every figure in mm, the Bed's axes.

- `layout="head"`: the switch's stroke along -x, struck head-on by the carriage's +x face (y -15 to 15, z 2 to 22),
  its actuator's tip at z 12; by default the carriage meets the tip 0.5mm before the travel's end (s 99.5), and the end
  block stops it at s 103.4 (`STOP`).
- `layout="dog"`: the switch over the carriage, its stroke down, struck by a dog on the carriage's top: a 30deg ramp then
  a `flat` (8mm), at the height that presses it 2.2mm on the flat; the dog's ramp meets the line at s 101; the end
  block at s 112.
  `ramp` is its ramp's angle (30deg); `rib` adds a 0.5mm-wide rib `rib_dx` long on the carriage's top, its middle at
  `rib_y` (0: on the contact line), its front `rib_at` behind the dog's front, `rib_h` over the carriage (5.2: 0.2mm
  over the flat), fix batch 10.
- `layout="prox"`: an inductive sensor beside the carriage, its face toward +y, `gap` from an aluminium flag (4mm thick)
  on the carriage's side, whose front edge passes the sensor's axis at s 102.
- `layout="headprox"` (fix batch 9): an inductive sensor facing the carriage's +x face head-on (its axis along -x at
  y 0, z 12), `gap` from that face at the travel's end; give `stop` so the end block stops the carriage first.
- `layout="slot"` (fix batch 9): a slot sensor (TCST2103, or a user-sized row) standing on the base beside the
  carriage (its slot along x, at y `SLOT_Y`), a thin aluminium fin hung from an arm on the carriage passing through
  its slot, the fin's front crossing the beam at s 102; `fin` its thickness (across the slot).

`bolt` (fix batch 9, the Task 8 review's probe) carries a 3x2x2mm bolt head on the carriage's +x face, 3mm proud, its
middle at (`bolt_y`, `bolt_z`): (8, 12) by default, 8mm off the head-on contact line; `end_at` is the travel's end
(default 100); `mirror` runs the slide along -x
from 0 to -`end_at` (each layout as drawn, so its end is "low" and it trips at s -101.7 head-on).

`skid` (fix batch 13) carries a 4x4x3mm skid under the carriage's -x end (its middle at x 10, y -10, s 0) dipping 1mm
into the base, in contact all along the travel and past it; with `bump_at` a 4x4x1mm bump on the base's top that the
skid's +x face (x 12 + s) meets at s `bump_at` (under the carriage's bottom, 1mm clear of it); with `ledge_at` (fix batch
15) the same bump made one solid with the base (a shoulder on the part the skid already rides in: one pair, not two).

`toward` moves the switch toward the striker along its stroke, `side` sideways (+y), `stop` the end block toward the
carriage; `host` is the bracket's process ("cnc", tapped M3; "fdm", an M3 heat-set insert)."""
import math

from aicad import (
    Angle,
    Assembly,
    Box,
    Datum,
    Extrude,
    Holes,
    Length,
    Part,
    SignedLength, Sketch,
    deg,
    hole,
    mm,
    xyz,
)
from aicad.catalog import M3, M3_HEATSET
from aicad.kits import mech
from aicad.kits.devices import LimitSwitch
from aicad.kits.devices.devices import switch_geometry
from aicad.kits.devices.device_catalogue import switch

S_END = 100.0
TIP_Z = 12.0  # the head-on tip's height (the carriage's middle)
CONTACT = 99.5  # head-on: where the carriage's face meets the tip
STOP_X = 143.4  # head-on and prox: the end block's face (the carriage's +x face at 40 + s): s_hs 103.4
DOG_STOP_X = 152.0  # dog: s_hs 112
RAMP = 30.0  # deg
DOG_H = 5.0  # the dog's height over the carriage's top
DOG_PRESS = 2.2  # the depression on its flat
DOG_MEETS = 101.0  # where the ramp meets the line
DOG_X0 = 130.0  # the dog switch's line, world x
PROX_X = 142.0  # the sensor's axis, world x: the flag's front (40 + s) there at s 102
SLOT_Y = -30.0  # the slot sensor's middle, world y (its body from y -42.25 to -17.75: clear of the carriage)
SLOT_X = 142.0  # its beam, world x: the fin's front (40 + s) there at s 102


class Block(Part):
    """A plain block, its bottom's centre at its origin."""

    dx: Length = 10 * mm
    dy: Length = 10 * mm
    dz: Length = 10 * mm
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.body = Box(self.dx, self.dy, self.dz)


class LedgedBase(Block):
    """W3 fix batch 15: the base with a 4x4x1mm ledge on its top, its middle `lx` along x from the base's middle at y
    -10 (one solid with it)."""

    lx: Length = 0 * mm

    def build(self):
        self.body = Box(self.dx, self.dy, self.dz)
        self.ledge = Box(4 * mm, 4 * mm, 1 * mm).at(self.lx, -10 * mm, self.dz)


class Flag(Block):
    material = "aluminium_6061"


class CncBracket(Part):
    """A block with the switch's screw hole drilled from its top (`hz` 0) or its back (+y, `hz` over 0),
    at (`hx`, `hy`, `hz`) in its own axes: tapped M3 (cnc) or an M3 heat-set insert's hole (fdm). With `slot` (W3 fix
    batch 14: an adjusted switch's), the screw's hole is a clearance slot `slot` free along x (the travel) through the
    block, a nut beyond, and the switch's locating post (a D2HW's -C, at `px`, `py`, `pz` like the screw's) sits in a
    `pd` (3.1mm) slot as long along x, 2mm deep (Omron's mating hole: 3 (+0.1/0), 1.5 deep at least): cut by
    hole.clearance's slot (no screw goes in it)."""

    dx: Length = 10 * mm
    dy: Length = 10 * mm
    dz: Length = 10 * mm
    hx: Length = 0 * mm
    hy: Length = 0 * mm
    hz: Length = 0 * mm
    slot: Length = 0 * mm
    pd: Length = 0 * mm  # the post's hole (0: no post)
    px: Length = 0 * mm
    py: Length = 0 * mm
    pz: Length = 0 * mm
    material = "aluminium_6061"
    process = "cnc"
    slot_along = "x"  # the slots' direction (a test's subclass turns them across the travel)
    post_round = False  # the post's hole round in a slotted bracket (a test's subclass: the post pins the case)

    def build(self):
        self.body = Box(self.dx, self.dy, self.dz)
        face, at = (self.body.top, xyz(x=self.hx, y=self.hy)) if self.hz.value == 0 else \
            (self.body.back, xyz(x=self.hx, z=self.hz))
        if self.slot.value > 0:
            self.holes = Holes(hole.clearance(M3, slot=self.slot, along=self.slot_along), at=[at]).through(face)
            if self.pd.value > 0:
                post_at = xyz(x=self.px, y=self.py) if self.hz.value == 0 else xyz(x=self.px, z=self.pz)
                spec = (hole.clearance(M3, d=self.pd) if self.post_round else
                        hole.clearance(M3, d=self.pd, slot=self.slot, along=self.slot_along))
                self.post_hole = Holes(spec, 2 * mm, at=[post_at]).through(face)
            return
        spec = hole.tapped(M3) if self.process == "cnc" else hole.insert(M3_HEATSET)
        self.holes = Holes(spec, 6 * mm, at=[at]).through(face)


class FdmBracket(CncBracket):
    material = "petg"
    process = "fdm"


class Dog(Part):
    """A dog: a ramp at `ramp` (`RAMP` by default) rising `DOG_H` from its front (+x), then a `flat` to its back at
    x = 0, `width` wide (z, its extrusion; placed so that runs across the carriage)."""

    flat: Length = 8 * mm
    width: Length = 6 * mm
    ramp: Angle = RAMP * deg
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        r = DOG_H / math.tan(math.radians(self.ramp.value))
        f = self.flat.value
        self.body = Extrude(Sketch.polygon(points=[(0 * mm, 0 * mm), ((f + r) * mm, 0 * mm),
                                                    (f * mm, DOG_H * mm), (0 * mm, DOG_H * mm)]), self.width)


class Bed(Assembly):
    layout = "head"
    name_of_switch = "D2HW_LONG_HINGE"
    adjusted = True
    host = "cnc"
    toward: Length = 0 * mm
    side: Length = 0 * mm
    stop: Length = 0 * mm
    flat: Length = 8 * mm
    gap: SignedLength = 1 * mm
    fin: Length = 1.5 * mm
    end_at: Length = S_END * mm
    bolt_y: SignedLength = 8 * mm
    bolt_z: Length = TIP_Z * mm
    ramp: Angle = RAMP * deg
    rib_at: Length = 0 * mm
    rib_y: Length = 0 * mm
    rib_dx: Length = 0.5 * mm
    rib_h: Length = 5.2 * mm
    bump_at: Length = 0 * mm
    ledge_at: Length = 0 * mm
    bolt = False
    mirror = False
    rib = False
    skid = False

    def __init__(self, layout="head", switch_name="D2HW_LONG_HINGE", adjusted=True, host="cnc", bolt=False,
                 mirror=False, rib=False, skid=False, **params):
        super().__init__(**params)
        self.layout, self.name_of_switch, self.adjusted, self.host = layout, switch_name, adjusted, host
        self.bolt, self.mirror, self.rib, self.skid = bolt, mirror, rib, skid

    cnc_bracket = CncBracket  # a test's subclass gives its own (slots across the travel, a round post hole)

    def _slotted(self, g) -> dict:
        """W3 fix batch 14: an adjusted switch's bracket is slotted along the travel (x), 2mm free (+/-1mm: over
        a printed host's +/-0.4), its post's hole with it; a fixed one keeps its tap or insert."""
        return {"slot": 2 * mm, "pd": 3.1 * mm if g.post is not None else 0 * mm} if self.adjusted else {}

    def build(self):
        if self.ledge_at.value:  # the ledge's -x face (12 + ledge_at) meets the skid's +x face at s ledge_at
            self.base = LedgedBase(dx=260 * mm, dy=100 * mm, dz=10 * mm, lx=(14 + self.ledge_at.value - 100) * mm).at(
                100 * mm, 0 * mm, -10 * mm)
        else:
            self.base = Block(dx=260 * mm, dy=100 * mm, dz=10 * mm).at(100 * mm, 0 * mm, -10 * mm)
        self.carriage = Block(dx=40 * mm, dy=30 * mm, dz=20 * mm).at(20 * mm, 0 * mm, 2 * mm)
        carried = []
        stop_x = (DOG_STOP_X if self.layout == "dog" else STOP_X) - self.stop.value
        self.end = Block(dx=6 * mm, dy=5 * mm, dz=22 * mm).at((stop_x + 3) * mm, 12.5 * mm, 0 * mm)
        Bracket = self.cnc_bracket if self.host == "cnc" else FdmBracket
        spec = switch(self.name_of_switch)
        if self.layout == "head":
            g = switch_geometry(spec)
            x0 = CONTACT + 40 + spec.fp - self.toward.value
            ys = self.side.value
            z0 = TIP_Z - g.tip[1]
            self.sw_frame = Datum.frame(at=(x0 * mm, ys * mm, z0 * mm), normal="-x")
            self.sw = LimitSwitch(spec.name, adjusted=self.adjusted).on(self.sw_frame)
            top, bottom = g.case[5], g.case[4]
            length = g.case[1] - g.case[0]
            lip = 2 if self.host == "fdm" else 0  # a printed bracket 2mm past the case: its insert's wall
            cx = x0 - top - lip + (top - bottom + 4 + lip) / 2  # flush with the case on the carriage's side
            hx = g.holes[-1] if g.holes else 0.0
            self.bracket = Bracket(dx=(top - bottom + 4 + lip) * mm, dy=(length + 4) * mm, dz=z0 * mm,
                                   hx=(x0 - cx) * mm, hy=-hx * mm, px=(x0 - cx) * mm,
                                   py=-(g.post[0] if g.post else 0.0) * mm, **self._slotted(g)).at(
                cx * mm, ys * mm, 0 * mm)
        elif self.layout == "dog":
            g = switch_geometry(spec)
            ys = -g.tip[1] + self.side.value  # the tip over y = 0
            z_tip = 22 + DOG_H - DOG_PRESS
            z0 = z_tip + spec.fp - self.toward.value
            x0 = DOG_X0
            self.sw_frame = Datum.frame(at=(x0 * mm, ys * mm, z0 * mm), normal="-z")
            self.sw = LimitSwitch(spec.name, adjusted=self.adjusted).on(self.sw_frame)
            top, bottom = g.case[5], g.case[4]
            zb = z0 - top - 1  # the bracket from 1 under the case's lowest point
            hx = g.holes[-1] if g.holes else 0.0
            height = (top - bottom) + 2
            self.bracket = Bracket(dx=20 * mm, dy=6 * mm, dz=height * mm, hx=-hx * mm, hz=(z0 - zb) * mm,
                                   px=-(g.post[0] if g.post else 0.0) * mm, pz=(z0 - zb) * mm,
                                   **self._slotted(g)).at(x0 * mm, (ys - 3) * mm, zb * mm)
            r = DOG_H / math.tan(math.radians(self.ramp.value))
            # the ramp meets the line q behind its front
            q = (DOG_H - DOG_PRESS) / math.tan(math.radians(self.ramp.value))
            front = x0 - DOG_MEETS + q  # the dog's front, world x, at s = 0
            back = front - r - self.flat.value
            self.dog_frame = Datum.frame(at=(back * mm, 3 * mm, 22 * mm), normal="-y")
            self.dog = Dog(flat=self.flat, ramp=self.ramp).on(self.dog_frame)
            carried.append(self.dog)
            if self.rib:  # a rib on the carriage's top beside the dog, its back `rib_at` behind the dog's front
                self.rib_part = Block(dx=self.rib_dx, dy=0.5 * mm, dz=self.rib_h).at(
                    (front - self.rib_at.value - self.rib_dx.value / 2) * mm, self.rib_y, 22 * mm)
                carried.append(self.rib_part)
        elif self.layout == "headprox":  # an inductive sensor facing the carriage's +x face
            self.sw_frame = Datum.frame(at=((40 + S_END + self.gap.value) * mm, 0 * mm, TIP_Z * mm), normal="-x")
            self.sw = LimitSwitch(spec.name, wiring="no", adjusted=self.adjusted).on(self.sw_frame)
        elif self.layout == "slot":  # a slot sensor on the base, its slot along x; a fin through it on an arm
            from aicad import deg

            g = switch_geometry(spec)
            self.sw_frame = Datum.frame(at=(SLOT_X * mm, SLOT_Y * mm, 0 * mm), normal="+z", turn=90 * deg)
            self.sw = LimitSwitch(spec.name, wiring="no", adjusted=self.adjusted).on(self.sw_frame)
            height = g.case[5]
            fin_lo = height / 2 + 0.6  # 0.6 over the slot's floor, past the beam (3/4 of the height)
            self.arm = Block(dx=10 * mm, dy=(-SLOT_Y - 15 + 2) * mm, dz=4 * mm).at(
                (SLOT_X - 102 - 25) * mm, (SLOT_Y - 2 - 15) / 2 * mm, (height + 1.2) * mm)
            self.flag = Flag(dx=30 * mm, dy=self.fin, dz=(height + 1.2 - fin_lo) * mm).at(
                (SLOT_X - 102 - 15) * mm, SLOT_Y * mm, fin_lo * mm)
            carried += [self.arm, self.flag]
        else:  # prox: an inductive sensor beside the carriage, its face toward +y
            y_face = -19 - self.gap.value
            self.sw_frame = Datum.frame(at=(PROX_X * mm, y_face * mm, TIP_Z * mm), normal="+y")
            self.sw = LimitSwitch(spec.name, wiring="no", adjusted=self.adjusted).on(self.sw_frame)
            self.flag = Flag(dx=30 * mm, dy=4 * mm, dz=12 * mm).at(25 * mm, -17 * mm, 6 * mm)
            carried.append(self.flag)
        if self.bolt:
            self.bolt_head = Block(dx=3 * mm, dy=2 * mm, dz=2 * mm).at(41.5 * mm, self.bolt_y, self.bolt_z - 1 * mm)
            carried.append(self.bolt_head)
        if self.skid:  # in the base from the start: a contact the slide carries, no stop
            self.skid_part = Block(dx=4 * mm, dy=4 * mm, dz=3 * mm).at(10 * mm, -10 * mm, -1 * mm)
            carried.append(self.skid_part)
            if self.bump_at.value:  # the skid's +x face (x 12 + s) meets its -x face at s bump_at: a stop
                self.bump = Block(dx=4 * mm, dy=4 * mm, dz=1 * mm).at((14 + self.bump_at.value) * mm, -10 * mm, 0 * mm)
        if self.mirror:
            self.slide = mech.Slide(self.carriage, along="-x", range=(-self.end_at, 0 * mm), at=0 * mm,
                                    carried=carried)
        else:
            self.slide = mech.Slide(self.carriage, along="+x", range=(0 * mm, self.end_at), carried=carried)


class Checked(Bed):
    """A `Bed` whose checks() yield `trips(sw, slide, "high", **trips_kw)` ("low" when `mirror`; none when
    `with_trips` is False; its `homing` grbl's, `cnc.GRBL`, unless given) and `turns` over the slide when `turns` is
    True."""

    def __init__(self, trips_kw=None, turns=False, with_trips=True, **params):
        from aicad.kits.cnc import GRBL

        super().__init__(**params)
        self.trips_kw, self.with_turns, self.with_trips = {"homing": GRBL, **(trips_kw or {})}, turns, with_trips

    def checks(self):
        if self.with_trips:
            yield mech.trips_ok(self.sw, self.slide, "low" if self.mirror else "high", **self.trips_kw)
        if self.with_turns:
            yield mech.turns_ok(self, self.slide)


def bed(**kw):
    """A `Checked` Bed: the layout's arguments (`layout`, `switch_name`, `adjusted`, `host`, `toward`, `side`,
    `stop`, `flat`, `gap`, `fin`, `end_at`, `bolt`, `bolt_y`, `bolt_z`, `mirror`, `skid`, `bump_at`, `ledge_at`), `turns=True` for a turns of the
    slide, `trips=False` for none; the rest trips'."""
    turns = kw.pop("turns", False)
    with_trips = kw.pop("trips", True)
    layout = {k: kw.pop(k) for k in ("layout", "switch_name", "adjusted", "host", "toward", "side", "stop", "flat",
                                     "gap", "fin", "end_at", "bolt", "bolt_y", "bolt_z", "mirror", "ramp", "rib",
                                     "rib_at", "rib_y", "rib_dx", "rib_h", "skid", "bump_at", "ledge_at")
              if k in kw}
    return Checked(trips_kw=kw, turns=turns, with_trips=with_trips, **layout)

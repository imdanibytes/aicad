"""The garden hose regulator's diaphragm variant (fluids round two, 2026-10-28): the hollow piston's head and its
O-ring replaced by a fabric-reinforced diaphragm clamped between a housing and a cap, so nothing slides at the
sensing element and the dead band is the tube's ring's alone.

Intake: as `valve.py`'s (a G3/4 tap at 3 to 8 bar, 1.7 bar out, 15 L/min), the lower half shared with it: the body
with its socket, hose washer, seat, pad and guide, the tube's rim on a 0.3mm land at its outside (the seal line
Ø11.7 against the tube's ring at Ø12, so the inlet barely moves the set point).

Options considered:
1. A diaphragm on the hollow tube (chosen): the tube carries a plate (Ø30) and a pressed-on retainer that clamp the
   diaphragm's centre; the outlet chamber is above it, the vented spring chamber below. One more part than the
   piston, and a wider housing.
2. A diaphragm driving a poppet through the seat: the usual layout of a gas regulator, but the inlet then acts on the
   whole poppet unless a second seal balances it.

Layout (z up the axis, mm): the body and guide as `valve.py`'s (the guide's top at 42); the housing screwed on the
body's M36x1.5, the spring chamber Ø28 to z 60, then Ø44 up to its top face at 74 that clamps the diaphragm's rim,
with an M64x1.5 thread outside it for the cap; the spring (2.5 x 22, 6 coils, 58 free) from 42 to the plate's
underside at 70 when shut; the plate 70 to 73 on the tube; the diaphragm (Ø44 clamp, Ø30 plate, 1.2mm, a 3mm
convolution hanging into the spring chamber), its rim's mid-plane at 74.45, its centre 1mm below the rim when shut;
the retainer 73.9 to 75.9; the cap's shoulder at 74.9, the outlet chamber to 80, its top wall to 86 and the G3/4
nipple to 98. Drawn at `lift` (shut: lift 0, which `checks` then reads as the shut state: the diaphragm's bending
is no rigid shift, so `passages(moved=)` can't close it).

What aicad checks: the passages open (lift > 0: joined, sealed, vented) or shut (lift 0: apart), the walls at 15 bar,
the diaphragm over its travel (rolling, its effective area's change, the membrane's stress at 10 bar) and its rim
and centre clamped (`fluid.seated_ok`), the glands, the spring, the two threads and the regulation with the
diaphragm's effective area at each lift."""
from parts.valve import (
    BETWEEN,
    G34,
    NIPPLE,
    SEAT_D,
    SEAT_PORTS,
    SPOUT_GAP,
    STATIC,
    WASHER,
    Body,
    Guide,
    Pad,
    Seat,
    Turned,
)

from aicad import (
    Assembly,
    Datum,
    Holes,
    N,
    SignedLength, Thread,
    hole,
    mm,
    no_interference,
    thread,
    threads_mate,
)
from aicad.kits import fluid, mech

bar = fluid.bar
M64 = thread.metric("M64x1.5")  # the cap's thread on the housing

DIAPHRAGM = fluid.diaphragm(44 * mm, 30 * mm, 1.2 * mm, depth=3 * mm)  # fabric-reinforced NBR, hanging into the vent
ROD_X = fluid.Gland(fluid.xring(11.6 * mm, 1.78 * mm), "rod", 12 * mm)  # the tube's seal: an X-ring, less friction
SPRING = mech.CompressionSpring(2.5 * mm, 22 * mm, 6, 58 * mm)
SHUT = 28.0  # mm: the spring's length shut (the guide's top at 42, the plate's underside at 70)
LIFT = 1.0  # mm: the working lift, as drawn
STOP = 4.0  # mm: the lift at which the retainer meets the cap's top wall
TRAVEL_SHUT = -1.0  # mm: the diaphragm's centre below its rim when shut
RIM_Z = 74.45  # the rim's mid-plane
SQUEEZE = 0.15  # mm the clamping faces press into the diaphragm each side (a quarter of 1.2mm all told)
PLATE_TOP = RIM_Z + TRAVEL_SHUT - 0.6 + SQUEEZE  # 73.0 when shut
REGULATOR = fluid.regulator(DIAPHRAGM, seat_d=SEAT_D * mm, stem_d=ROD_X.d, spring=SPRING, shut=SHUT * mm,
                            travel=TRAVEL_SHUT * mm, glands=[(ROD_X, "inlet")],
                            upstream=fluid.Line(SEAT_PORTS, name="seat"), between=BETWEEN,
                            downstream=NIPPLE)


class XGuide(Guide):
    """valve.py's guide with an X-ring's groove round the tube."""

    def build(self):
        od = STATIC.part_d.value / 2
        self.shape = self.turned([(11, 24), (od, 24), (od, 40), (16, 40), (16, 42), (6.05, 42), (6.05, 31),
                                  (11, 31)])
        self.rod_groove = self.groove(ROD_X, 32.5)
        self.static_groove = self.groove(STATIC, 36.2)


class Stem(Turned):
    """The tube (Ø12/Ø8) whose rim closes on the pad on a 0.3mm land at its outside, and the plate (Ø30) the
    diaphragm's centre lies on. Drawn shut (its rim 0.2mm into the pad); the assembly lifts it."""

    def build(self):
        land = 6 - 0.3
        top = PLATE_TOP + 0.9 - SQUEEZE + 2  # the tube's top, SQUEEZE under the retainer's
        self.shape = self.turned([(4, 30.3), (land, 28.3), (6, 28.3), (6, PLATE_TOP - 3), (15, PLATE_TOP - 3),
                                  (15, PLATE_TOP), (6, PLATE_TOP), (6, top), (4, top)])


class Retainer(Turned):
    """The retainer, pressed on the tube's top: it clamps the diaphragm's centre on the plate."""

    def build(self):
        z = PLATE_TOP + 0.9  # the clamped centre's top: 1.2mm less a quarter
        self.shape = self.turned([(6, z), (15, z), (15, z + 2), (6, z + 2)])


class Housing(Turned):
    """The housing: screwed onto the body (M36x1.5), clamping the guide's flange; the spring chamber (Ø28), vented;
    the diaphragm chamber (Ø44) up to its top face at 74 that clamps the diaphragm's rim, and the M64x1.5 thread for
    the cap. Port `vent`, a point in the spring chamber by the vent hole."""

    def build(self):
        face = RIM_Z - 0.6 + SQUEEZE  # 74.0
        self.blank = self.turned([(0, 28), (22, 28), (22, 56), (33, 56), (33, face - 12), (0, face - 12)])
        self.thread = Thread(M64, 12 * mm).on(self.blank.side[4])
        self.tapped = Holes(hole.tapped(thread.metric("M36x1.5"), thread_length=12 * mm),
                            depth=12 * mm).through(self.blank.side[0])
        self.inside = self.bore([(0, 39.9), (16.2, 39.9), (16.2, 42), (14, 42), (14, 58), (22, 60), (22, face + 1),
                                 (0, face + 1)])
        self.vent_at = Datum.frame(at=(22 * mm, 0 * mm, 50 * mm), normal="+x")
        self.vent_hole = Holes(2.5 * mm).through(self.vent_at)
        self.allow("turn-off-axis", on=self.vent_hole, reason="drilled on the lathe's live tooling")
        self.chamber_at = Datum.frame(at=(13.2 * mm, 0 * mm, 50 * mm), normal="+x")
        self.port("vent", self.chamber_at)


class Cap(Turned):
    """The cap: screwed onto the housing (M64x1.5), its shoulder clamping the diaphragm's rim; the outlet chamber over
    the diaphragm, its top wall and the G3/4 nipple. Port `outlet`, the nipple's end (n up, out of the water)."""

    def build(self):
        bottom = RIM_Z - 0.6 + SQUEEZE - 12  # 62.0, where the housing's thread starts
        shoulder = RIM_Z + 0.6 - SQUEEZE  # 74.9
        self.blank = self.turned([(0, bottom), (36, bottom), (36, 86), (0, 86)])
        self.nipple = Thread(G34, 12 * mm).on(self.blank.side[2])
        self.tapped = Holes(hole.tapped(M64, thread_length=12 * mm),
                            depth=(shoulder - bottom) * mm).through(self.blank.side[0])
        self.inside = self.bore([(0, shoulder - 0.5), (22, shoulder - 0.5), (22, 80), (7, 80), (7, 99), (0, 99)])
        self.outlet_at = Datum.frame(at=(0 * mm, 0 * mm, 98 * mm), normal="+z")
        self.port("outlet", self.outlet_at)


class DiaphragmRegulator(Assembly):
    """The diaphragm regulator, lifted `lift` off its seat (0: shut)."""

    lift: SignedLength = LIFT * mm

    def build(self):
        up = (0 * mm, 0 * mm, self.lift)
        self.body = Body()
        self.washer = fluid.SealWasher(WASHER, 14 * mm)
        self.seat = Seat()
        self.pad = Pad()
        self.guide = XGuide()
        self.housing = Housing()
        self.cap = Cap()
        self.stem = Stem().at(*up)
        self.retainer = Retainer().at(*up)
        self.diaphragm = fluid.Diaphragm(DIAPHRAGM, RIM_Z * mm, travel=(TRAVEL_SHUT * mm + self.lift), rim=58 * mm,
                                         hole=12 * mm)
        self.spring = mech.CoilSpring(SPRING, (SHUT + self.lift.value) * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.rod_ring = fluid.ORing(ROD_X, 32.5 * mm)
        self.static_ring = fluid.ORing(STATIC, 36.2 * mm)
        self.ride(self.rod_ring, on=self.guide)  # each ring rides the part whose groove holds it
        self.ride(self.static_ring, on=self.guide)

    def checks(self):
        inlet = fluid.opening(self.body.inlet, 24 * mm)
        outlet = fluid.opening(self.cap.outlet, 20 * mm)
        if self.lift.value > 0:
            yield fluid.passages_ok(inlet, outlet, vents=[self.housing.vent])
        else:  # shut on its seat: the inlet and the outlet apart
            yield fluid.passages_ok(inlet, outlet, joined=(), apart=[("inlet", "outlet")], vents=[self.housing.vent])
        yield fluid.walls_ok(inlet, outlet, pressure=15 * bar, safety=4)
        yield fluid.seated_ok(self.diaphragm, pressure=10 * bar)
        yield from DIAPHRAGM.checks(10 * bar, (TRAVEL_SHUT * mm, (TRAVEL_SHUT + STOP) * mm))
        yield from ROD_X.checks(10 * bar, name="tube X-ring")
        yield from STATIC.checks(10 * bar, name="guide O-ring")
        yield from SPRING.checks(SHUT * mm, (SHUT + STOP) * mm, axis_guided=True, name="spring")
        yield from WASHER.checks(SPOUT_GAP, 10 * bar, name="hose washer under the tap's spout")
        yield threads_mate(self.body.thread, self.housing.tapped, engagement=9 * mm)
        yield threads_mate(self.housing.thread, self.cap.tapped, engagement=9 * mm)
        yield from fluid.thread_holds_ok(M64, 12 * mm, 15 * bar, DIAPHRAGM.D, yield_strength=200 * N / mm / mm,
                                      name="the cap's M64x1.5")
        yield from REGULATOR.checks(inlet=(3 * bar, 8 * bar), target=(1.5 * bar, 2.0 * bar), drift=0.1 * bar,
                                    flow=15 * fluid.lpm, stop=STOP * mm, droop=0.3 * bar, band=0.3 * bar)
        yield no_interference(self.stem, self.guide)
        yield no_interference(self.stem, self.housing)
        yield no_interference(self.stem, self.seat)
        yield no_interference(self.retainer, self.cap)
        yield no_interference(self.spring, self.stem)


__main_part__ = DiaphragmRegulator

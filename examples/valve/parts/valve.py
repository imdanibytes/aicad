"""A garden hose pressure regulator, 1.7 bar: aicad's sealed-passage example (the hose valve generality test,
2026-10-28).

Intake (assumed: this is an example):
- Purpose: screwed onto a garden tap, it feeds a drip-irrigation line at about 1.7 bar (25psi) whatever the tap gives,
  3 to 8 bar (the mains' usual range; 10 bar the most it must hold, tested at 15). Up to 15 L/min.
- Connections: a female G3/4 (ISO 228-1, BSPP: the hose-tap thread outside North America) inlet with a flat EPDM
  washer the tap's spout seals on, and a male G3/4 outlet nipple for a hose coupling, whose own washer seals on the
  nipple's end. (The North American garden hose thread, ANSI B1.20.7's 3/4-11.5 NH, is not in aicad; G3/4 is the
  ISO thread hose fittings use elsewhere, and either would do here.)
- Materials: free-cutting brass CW614N, turned, for the body, the bonnet, the guide, the seat and the piston (brass
  holds tap water and turns cleanly); NBR 70 Shore A O-rings; EPDM for the hose washer and the seat pad; a stainless
  1.4310 spring.
- Plain, not fancy: a fixed set point, no gauge port, no filter screen.

Options considered:
1. A hollow piston (chosen): the water flows through a tube on the piston, whose rim closes on a rubber pad on the
   seat. The outlet pressure on the piston's head closes it against the spring; the inlet pressure acts only on the
   tube's rim outside the seal line, so the set point barely moves with the tap's pressure: the rim is chamfered
   inside to a narrow land at its outside, so the seal line (Ø11.7) nearly matches the tube's O-ring (Ø12), which
   balances it (`fluid.regulator`'s drift check names the diameters). Every part is turned, and the flow goes
   straight through.
2. A diaphragm regulator: a rubber diaphragm in place of the head's O-ring has no sliding friction, so it holds its
   set point closer (an O-ring's friction gives a piston regulator a dead band of a few tenths of a bar). Its body is
   wider, the diaphragm clamped between the bonnet and a cap: `parts/diaphragm.py` is that variant.
3. A poppet on a stem through the seat: the inlet pressure acts on the whole poppet, so the set point falls as the
   tap's pressure rises unless it is balanced, which takes a second seal.

Layout (z up the axis, the inlet at the bottom, mm): the body z 0 to 40 (the G3/4 socket 0 to 14, the washer 14 to
16, a plenum to 20, the seat disc 20 to 24 with its pad's top at 28.5, the guide's bore 20 to 40, and the M36x1.5
thread for the bonnet 28 to 40); the guide 24 to 42 (its sleeve, then the partition the piston's tube slides through
with the rod O-ring, a static O-ring round it, and a flange the bonnet clamps); the spring chamber 42 to 66, vented;
the piston's head 66 to 74 in the bonnet's Ø28 bore with its O-ring; the outlet chamber above it to 80; the bonnet's
top wall 80 to 86 and the nipple to 98. The piston is drawn at `lift` (its rim's height over the closed position).
For the spanners that screw the bonnet on: a hex 36 across flats on the body over its socket (0 to 16) and two flats
41 across on the bonnet (64 to 82), each milled after turning (`WrenchFlats`).

What aicad checks: the chambers (`fluid.passages_ok`: the inlet reaches the outlet through the piston, every chamber
holding water is sealed from the outside, the spring chamber is vented; with the piston moved onto its seat, the
inlet and the outlet are apart), every wetted wall at 15 bar (`fluid.walls_ok`) and its fatigue over 10^6 cycles of 0
to 10 bar (Kt at its ports and thread roots, Goodman), the three O-ring glands at 10 bar, the spring over its working
range (EN 13906-1) and its fatigue over 10^7 strokes (its Goodman diagram), the bonnet's thread holding the end load,
the hose washer's compression under the tap's spout, the flats each long enough for its spanner's jaw
(`spanner_fits`), and the regulation (`fluid.regulator`): the set point at 3 and 8 bar and its drift, the dead band
from the O-rings' friction, the lift the full flow needs and the droop at the hose, with the drops through the seat's
ports and the piston's tube summed (`fluid.Line`). Its probes (simulation mode) read the outlet over the tap's
pressure: `aicad sim parts/valve.py --sweep inlet=1bar..8bar`. What it does not: CFD, cavitation and noise, water
hammer, the rubber's ageing, and the threads' sealing (the hose washers do it)."""
from aicad import (Assembly, Datum, Holes, N, Part, Pressure, Revolve, SignedLength, Sketch, Thread, WrenchFlats, build_order,
                   deg, hole, mm, no_interference, polar, sim, spanner_fits, thread, threads_mate)
from aicad.kits import fluid, mech

bar = fluid.bar
G34 = thread.pipe("G3/4")  # the hose-tap thread, ISO 228-1
M36 = thread.metric("M36x1.5")  # the body-bonnet joint

# --- the seals: each gland's groove from its ring and the cylinder it seals on -------------------------------------
HEAD = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm)  # on the head: a thin section, little friction
ROD = fluid.Gland(fluid.oring(12 * mm, 1.5 * mm), "rod", 12 * mm)  # in the guide, round the piston's tube: thin too, the
# inlet presses it on the tube, and at 8 bar a 2mm section drags past the dead band
STATIC = fluid.Gland(fluid.oring(22.4 * mm, 2 * mm), "piston", 26 * mm, service="static")  # the guide in the body

# --- the spring: 1.4310 wire, guided on the tube --------------------------------------------------------------------
SPRING = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)
CLOSED = 24.0  # the spring's length with the piston on its seat (the guide's top at 42, the head's bottom at 66)
LIFT = 1.5  # mm: the piston's working lift, as drawn
STOP = 6.0  # mm: the lift at which the head meets the bonnet's top wall

# --- the force balance: the outlet on the head less the seat line closes it; the inlet on the rim between the seat
# line and the tube's O-ring opens it (nearly nothing: the rim's land is at its outside)
TUBE_OD, TUBE_ID = 12.0, 8.0
LAND = 0.3  # mm: the rim's land, at its outside; the seal line its middle
SEAT_D = TUBE_OD - LAND
WASHER = fluid.washer(24 * mm, 15 * mm, 2 * mm)  # the hose washer the tap's spout seals on
SPOUT_GAP = 1.5 * mm  # assumed: a hand-tight hose tap leaves the washer this much room (a quarter of it squeezed)
SEAT_PORTS = fluid.holes(6, 3 * mm, 4 * mm, name="the seat's ports")
TUBE = fluid.pipe(TUBE_ID * mm, 38 * mm, name="the piston's tube")
BETWEEN = fluid.Line(TUBE, fluid.fitting(1.0, TUBE_ID * mm, name="out of the tube into the chamber"),
                     name="seat to chamber")  # the seat's far side sits above the chamber by this line's drop
NIPPLE = fluid.Line(fluid.pipe(14 * mm, 19 * mm, name="the nipple"), name="chamber to hose")
OUTLET = fluid.Line(*BETWEEN.elements, *NIPPLE.elements, name="tube to hose")
REGULATOR = fluid.regulator(HEAD, seat_d=SEAT_D * mm, stem_d=ROD.d, spring=SPRING, shut=CLOSED * mm,
                            glands=[HEAD, (ROD, "inlet")], upstream=fluid.Line(SEAT_PORTS, name="seat"),
                            between=BETWEEN, downstream=NIPPLE)


def ring(points):
    """A turned part's half-section: (r, z) points in mm, for `Revolve(...on(Datum.axial("+z")))`."""
    return Sketch.polygon(points=[(r * mm, z * mm) for r, z in points])


class Turned(Part):
    """A part turned from brass bar about its z, drawn in the regulator's own z."""

    def turned(self, points):
        self.axial = Datum.axial("+z")
        return Revolve(ring(points).on(self.axial))

    def bore(self, points):
        """Cut the inside: a half-section from the axis out."""
        return Revolve(ring(points).on(self.axial), cut=True)

    def groove(self, gland, z):
        return Revolve(gland.section(z * mm).on(self.axial), cut=True)


class Body(Turned):
    """The body: the G3/4 socket for the tap, the washer's pocket, a plenum, the seat's and the guide's bore (Ø26),
    and the M36x1.5 thread the bonnet screws onto. Its port `inlet` is the washer's underside, n down out of the
    water."""

    def build(self):
        self.blank = self.turned([(0, 0), (20, 0), (20, 28), (0, 28)])
        self.thread = Thread(M36, 12 * mm).on(self.blank.side[2])
        self.mouth = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.socket = Holes(hole.tapped(G34, thread_length=13 * mm), depth=14 * mm).through(self.mouth)
        self.inside = self.bore([(0, 13.5), (12.3, 13.5), (12.3, 16), (11, 16), (11, 20), (13, 20), (13, 41),
                                 (0, 41)])
        # a hex 36 across flats (ISO 272's, an M24 nut's) over the G3/4 socket, 16mm up from the inlet end: on the
        # Ø40 round its corners stay round (a hex 36 is 41.6 across corners), the wall over the socket's thread
        # (Ø26.4) is still 4.8mm, and a 36mm spanner holds the body while the bonnet is screwed on
        self.flats = WrenchFlats(36 * mm, 16 * mm, flats=6)
        self.inlet_at = Datum.frame(at=(0 * mm, 0 * mm, 14 * mm), normal="-z")
        self.port("inlet", self.inlet_at)


class Seat(Turned):
    """The seat: a disc with six Ø3 holes the water rises through, and a boss holding the pad the piston's rim closes
    on. Held on the body's shoulder by the guide."""

    def build(self):
        self.disc = self.turned([(0, 20), (12.95, 20), (12.95, 24), (7.6, 24), (7.6, 28), (0, 28)])
        self.pocket = self.bore([(0, 26.5), (6.7, 26.5), (6.7, 29), (0, 29)])
        self.underside = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="-z")
        self.holes = Holes(3 * mm, at=polar(6, 9.2 * mm)).through(self.underside)
        self.allow("turn-off-axis", on=self.holes, reason="drilled on the lathe's live tooling")


class Pad(Turned):
    """The seat pad, EPDM, Ø13.2 x 2mm, in the seat's pocket, 0.5mm proud: a seal (the rim presses into it when shut)."""

    process = "none"
    material = "rubber"
    traits = frozenset({"seal"})

    def build(self):
        self.body = self.turned([(0, 26.5), (6.6, 26.5), (6.6, 28.5), (0, 28.5)])


class Guide(Turned):
    """The guide: a sleeve on the seat, the partition the piston's tube slides through (the rod O-ring inside, the
    static O-ring round it), and the flange the bonnet clamps on the body's top."""

    def build(self):
        od = STATIC.part_d.value / 2  # 25.9
        self.shape = self.turned([(11, 24), (od, 24), (od, 40), (16, 40), (16, 42), (6.05, 42), (6.05, 31),
                                  (11, 31)])
        self.rod_groove = self.groove(ROD, 32.5)
        self.static_groove = self.groove(STATIC, 36.2)


class Piston(Turned):
    """The piston: the tube (Ø12/Ø8) whose rim closes on the pad on a 0.3mm land at its outside (chamfered inside, so
    the seal line nearly matches the tube's O-ring and the inlet barely pushes on it), and the head (Ø27.9) with its
    O-ring in the bonnet's bore. Drawn closed (its rim 0.2mm into the pad); the assembly lifts it."""

    def build(self):
        head = HEAD.part_d.value / 2
        land = TUBE_OD / 2 - LAND
        self.shape = self.turned([(4, 30.3), (land, 28.3), (6, 28.3), (6, 66), (head, 66), (head, 74), (4, 74)])
        self.groove = self.groove(HEAD, 70 - HEAD.width.value / 2)


class Bonnet(Turned):
    """The bonnet: screwed onto the body (M36x1.5), clamping the guide's flange; the head's Ø28 bore, the vent to the
    spring chamber, the top wall and the G3/4 nipple. Ports: `outlet`, the nipple's end (n up, out of the water);
    `vent`, a point in the spring chamber by the vent hole."""

    def build(self):
        self.blank = self.turned([(0, 28), (22, 28), (22, 86), (0, 86)])
        self.nipple = Thread(G34, 12 * mm).on(self.blank.side[2])
        self.tapped = Holes(hole.tapped(M36, thread_length=12 * mm), depth=12 * mm).through(self.blank.side[0])
        self.inside = self.bore([(0, 39.9), (16.2, 39.9), (16.2, 42), (14, 42), (14, 80), (7, 80), (7, 99),
                                 (0, 99)])
        # two flats 41 across (ISO 272's, an M27 nut's) on the Ø44 round over the head's Ø28 bore and the top wall,
        # z 64 to 82 (a 41mm spanner's jaw is about 17mm thick): the M36x1.5 is tightened by them; the wall at a
        # flat is 6.5mm, and they face ±y, clear of the vent on +x
        self.flats = WrenchFlats(41 * mm, 18 * mm, angle=90 * deg).at(0 * mm, 0 * mm, 64 * mm)
        self.vent_at = Datum.frame(at=(22 * mm, 0 * mm, 50 * mm), normal="+x")
        self.vent_hole = Holes(2.5 * mm).through(self.vent_at)
        self.allow("turn-off-axis", on=self.vent_hole, reason="drilled on the lathe's live tooling")
        self.outlet_at = Datum.frame(at=(0 * mm, 0 * mm, 98 * mm), normal="+z")
        self.chamber_at = Datum.frame(at=(12.5 * mm, 0 * mm, 50 * mm), normal="+x")
        self.port("outlet", self.outlet_at)
        self.port("vent", self.chamber_at)


class Regulator(Assembly):
    """The regulator, its piston lifted `lift` off the seat, fed at the tap's pressure `inlet` (which only its
    probes read: `aicad sim parts/valve.py --sweep inlet=1bar..8bar`)."""

    lift: SignedLength = LIFT * mm
    inlet: Pressure = 3 * bar

    def build(self):
        self.body = Body()
        self.washer = fluid.SealWasher(WASHER, 14 * mm)
        self.seat = Seat()
        self.pad = Pad()
        self.guide = Guide()
        self.bonnet = Bonnet()
        self.piston = Piston().at(0 * mm, 0 * mm, self.lift)
        self.spring = mech.CoilSpring(SPRING, (CLOSED + self.lift.value) * mm).at(0 * mm, 0 * mm, 42 * mm)
        self.head_ring = fluid.ORing(HEAD, (70 + self.lift.value) * mm - HEAD.width / 2)
        self.rod_ring = fluid.ORing(ROD, 32.5 * mm)
        self.static_ring = fluid.ORing(STATIC, 36.2 * mm)
        # each ring rides the part whose groove holds it: moved with it, fitted with it
        self.ride(self.head_ring, on=self.piston)
        self.ride(self.rod_ring, on=self.guide)
        self.ride(self.static_ring, on=self.guide)

    def checks(self):
        inlet = fluid.opening(self.body.inlet, 24 * mm)
        outlet = fluid.opening(self.bonnet.outlet, 20 * mm)
        yield fluid.passages_ok(inlet, outlet, vents=[self.bonnet.vent])
        down = (0 * mm, 0 * mm, -self.lift)  # the piston on its seat, its O-ring riding with it
        yield fluid.passages_ok(inlet, outlet, joined=(), apart=[("inlet", "outlet")], moved={self.piston: down})
        yield fluid.walls_ok(inlet, outlet, pressure=15 * bar, safety=4)
        # the pressure comes and goes each time the tap or the line is opened and shut: 10^6 cycles of 0 to 10 bar
        # (the mains' 3 to 8 and a closing's hammer; 40 a day for 70 years), drilled ports and thread roots at Kt
        yield fluid.walls_ok(inlet, outlet, pressure=10 * bar, cycles=1e6)
        yield from HEAD.checks(10 * bar, name="head O-ring")
        yield from ROD.checks(10 * bar, name="tube O-ring")
        yield from STATIC.checks(10 * bar, name="guide O-ring")
        yield from SPRING.checks(CLOSED * mm, (CLOSED + STOP) * mm, axis_guided=True, name="spring")
        # each turn of the tap strokes it from the stop (no flow: the piston up) to shut (a closed line), and it hunts
        # as it regulates: the 10^7 line, the diagrams' endurance
        yield from SPRING.fatigue_checks(CLOSED * mm, (CLOSED + STOP) * mm, cycles=1e7, name="spring")
        yield from WASHER.checks(SPOUT_GAP, 10 * bar, name="hose washer under the tap's spout")
        # six turns engaged, a fitter's rule for a fine thread; its strength is thread_holds' below
        yield threads_mate(self.body.thread, self.bonnet.tapped, engagement=9 * mm)
        yield from fluid.thread_holds_ok(M36, 12 * mm, 15 * bar, STATIC.seal_d, yield_strength=200 * N / mm / mm,
                                      name="the bonnet's M36x1.5")
        yield spanner_fits(self.body.flats, name="body flats take a 36mm spanner")
        yield spanner_fits(self.bonnet.flats, name="bonnet flats take a 41mm spanner")
        yield from self.regulation()
        yield no_interference(self.piston, self.guide)
        yield no_interference(self.piston, self.bonnet)
        yield no_interference(self.piston, self.seat)
        yield no_interference(self.spring, self.piston)
        yield build_order(self)

    def regulation(self):
        """The set point at the tap's lowest and highest pressure and its drift, the lift and droop at 15 L/min
        through the seat's ports and out through the tube and nipple, and the O-rings' dead band (a piston's: the
        diaphragm variant has none)."""
        yield from REGULATOR.checks(inlet=(3 * bar, 8 * bar), target=(1.5 * bar, 2.0 * bar), drift=0.1 * bar,
                                    flow=15 * fluid.lpm, stop=STOP * mm, droop=0.3 * bar, band=1.0 * bar)
        yield from OUTLET.checks(15 * fluid.lpm, most=0.2 * bar)

    def probes(self):
        """Simulation mode: the outlet at the tap's pressure `inlet`. Below the set point the piston stands open and
        the outlet follows the inlet; above it the outlet holds the set point (`REGULATOR`), within the dead band
        either side (the outlet rising to close the piston, falling to open it); and the lift 15 L/min needs there,
        with the outlet's droop at that lift."""
        p1 = self.inlet.value
        p2 = REGULATOR.set_point(self.inlet).value
        band = REGULATOR.band(p1, p2)
        yield sim.probe("outlet pressure", min(p1, p2) / bar.value * bar, unit="bar")
        yield sim.probe("outlet, rising (closes)", min(p1, p2 + band / 2) / bar.value * bar, unit="bar")
        yield sim.probe("outlet, falling (opens)", min(p1, p2 - band / 2) / bar.value * bar, unit="bar")
        if p1 > p2:  # regulating: the full flow's lift, while the curtain can pass it
            lift, p_out = REGULATOR.lift_for(15 * fluid.lpm.value, p1)
            yield sim.probe("lift for 15 L/min", min(lift, STOP) * mm)
            yield sim.probe("droop at 15 L/min", (p2 - p_out) / bar.value * bar, unit="bar")


__main_part__ = Regulator

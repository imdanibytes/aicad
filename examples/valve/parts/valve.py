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
   tube's rim, so the set point barely moves with the tap's pressure. Every part is turned, and the flow goes
   straight through.
2. A diaphragm regulator: a rubber diaphragm in place of the head's O-ring has no sliding friction, so it holds its
   set point closer (an O-ring's friction gives a piston regulator a dead band of a few tenths of a bar). But aicad
   has no diaphragm (a flexible, clamped membrane), and the body would be a wider two-piece casting.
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

What aicad checks: the chambers (`fluid.passages`: the inlet reaches the outlet through the piston, every chamber
holding water is sealed from the outside, the spring chamber is vented; with the piston moved onto its seat, the
inlet and the outlet are apart), every wetted wall at 15 bar (`fluid.walls`), the three O-ring glands at 10 bar, the
spring over its working range (EN 13906-1), the bonnet's thread holding the end load, the flats each long enough
for its spanner's jaw (`spanner_fits`), and the regulation: the set
point at 3 and 8 bar, its dead band from the O-rings' friction, and the lift the full flow needs. Its probes
(simulation mode) read the outlet over the tap's pressure: `aicad sim parts/valve.py --sweep inlet=1bar..8bar`. What it
does not: the flow through the passages beyond the seat's curtain (no CFD), cavitation and noise, water hammer, the rubber's
ageing, and the threads' sealing (the hose washers do it)."""
from aicad import (Assembly, Datum, Holes, Length, N, Part, Pressure, Revolve, Sketch, Thread, WrenchFlats, build_order,
                   check, deg, hole, mm, no_interference, polar, sim, spanner_fits, thread, threads_mate)
from aicad.kits import fluid, mech

bar = fluid.bar
G34 = thread.pipe("G3/4")  # the hose-tap thread, ISO 228-1
M36 = thread.metric("M36x1.5")  # the body-bonnet joint

# --- the seals: each gland's groove from its ring and the cylinder it seals on -------------------------------------
HEAD = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm)  # on the head: a thin section, little friction
ROD = fluid.Gland(fluid.oring(11.6 * mm, 2 * mm), "rod", 12 * mm)  # in the guide, round the piston's tube
STATIC = fluid.Gland(fluid.oring(22.4 * mm, 2 * mm), "piston", 26 * mm, service="static")  # the guide in the body

# --- the spring: 1.4310 wire, guided on the tube --------------------------------------------------------------------
SPRING = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)
CLOSED = 24.0  # the spring's length with the piston on its seat (the guide's top at 42, the head's bottom at 66)
LIFT = 1.5  # mm: the piston's working lift, as drawn
STOP = 6.0  # mm: the lift at which the head meets the bonnet's top wall

# --- the piston's areas (mm²): the outlet pressure closes it on its head less its bore; the inlet pressure opens it
# on the tube's rim outside the seal line (the pad's contact, half the rim)
TUBE_OD, TUBE_ID = 12.0, 8.0
RIM_SEAL = 10.0  # the seal line's diameter on the rim, the rim's middle
HEAD_AREA = 3.14159265 / 4 * (HEAD.d.value ** 2 - TUBE_ID ** 2)
RIM_AREA = 3.14159265 / 4 * (TUBE_OD ** 2 - RIM_SEAL ** 2)


def set_point(p1: float) -> float:
    """The outlet pressure (bar) the piston holds at a tap pressure `p1` (bar), regulating: the spring's force on its
    seat and the inlet's on the tube's rim balanced by the outlet's on the head."""
    return (SPRING.force(CLOSED * mm).value + p1 / 10 * RIM_AREA) / HEAD_AREA * 10


def dead_band() -> float:
    """The O-rings' friction over the head (bar): the outlet moves this far between opening and closing."""
    return (HEAD.friction(1.7 * bar) + ROD.friction(3 * bar)).value / HEAD_AREA * 10


def lift_for(flow: float, drop: float) -> float:
    """The lift (mm) the rim's curtain (pi x bore x lift) needs to pass `flow` L/min at a pressure `drop` (bar)."""
    area = flow * fluid.lpm / fluid.orifice_flow(1 * mm * mm, drop * bar).value  # mm²
    return area.value / (3.14159265 * TUBE_ID)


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


class Washer(Turned):
    """The hose washer, EPDM, 24 x 15 x 2mm: the tap's spout seals on it."""

    process = "none"
    material = "rubber"

    def build(self):
        self.body = self.turned([(7.5, 14), (12, 14), (12, 16), (7.5, 16)])


class Seat(Turned):
    """The seat: a disc with six Ø3 holes the water rises through, and a boss holding the pad the piston's rim closes
    on. Held on the body's shoulder by the guide."""

    def build(self):
        self.disc = self.turned([(0, 20), (12.95, 20), (12.95, 24), (7, 24), (7, 28), (0, 28)])
        self.pocket = self.bore([(0, 26.5), (6.1, 26.5), (6.1, 29), (0, 29)])
        self.underside = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="-z")
        self.holes = Holes(3 * mm, at=polar(6, 8.6 * mm)).through(self.underside)
        self.allow("turn-off-axis", on=self.holes, reason="drilled on the lathe's live tooling")


class Pad(Turned):
    """The seat pad, EPDM, Ø12 x 2mm, in the seat's pocket, 0.5mm proud."""

    process = "none"
    material = "rubber"

    def build(self):
        self.body = self.turned([(0, 26.5), (6, 26.5), (6, 28.5), (0, 28.5)])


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
    """The piston: the tube (Ø12/Ø8) whose rim closes on the pad, and the head (Ø27.9) with its O-ring in the bonnet's
    bore. Drawn closed (its rim 0.2mm into the pad); the assembly lifts it."""

    def build(self):
        head = HEAD.part_d.value / 2
        self.shape = self.turned([(4, 28.3), (6, 28.3), (6, 66), (head, 66), (head, 74), (4, 74)])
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

    lift: Length = LIFT * mm
    inlet: Pressure = 3 * bar

    def build(self):
        self.body = Body()
        self.washer = Washer()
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
        yield fluid.passages(inlet, outlet, vents=[self.bonnet.vent])
        down = (0 * mm, 0 * mm, -self.lift)  # the piston on its seat, its O-ring riding with it
        yield fluid.passages(inlet, outlet, joined=(), apart=[("inlet", "outlet")], moved={self.piston: down})
        yield fluid.walls(inlet, outlet, pressure=15 * bar, safety=4)
        yield from HEAD.checks(10 * bar, name="head O-ring")
        yield from ROD.checks(10 * bar, name="tube O-ring")
        yield from STATIC.checks(10 * bar, name="guide O-ring")
        yield from SPRING.checks(CLOSED * mm, (CLOSED + STOP) * mm, axis_guided=True, name="spring")
        # six turns engaged, a fitter's rule for a fine thread; its strength is thread_holds' below
        yield threads_mate(self.body.thread, self.bonnet.tapped, engagement=9 * mm)
        yield from fluid.thread_holds(M36, 12 * mm, 15 * bar, STATIC.seal_d, yield_strength=200 * N / mm / mm,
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
        """The set point at the tap's lowest and highest pressure, the O-rings' dead band, and the lift 15 L/min
        needs."""
        for p1 in (3, 8):
            p2 = set_point(p1)
            yield check(f"set point at {p1}bar", 1.5 <= p2 <= 2.0, measured=f"{p2:.2f}bar", expected="1.5 to 2.0bar")
        band = dead_band()
        yield check("dead band", band <= 0.6, measured=f"±{band / 2:.2f}bar",
                    expected="±0.3bar or less (the O-rings' friction over the head)")
        lift = lift_for(15, 3 - 1.7)  # the lowest tap pressure less the set point
        yield check("lift for 15 L/min at 3bar", lift <= STOP, measured=f"{lift:.2f}mm", expected=f"<= {STOP:g}mm")
        droop = SPRING.rate.value * lift / HEAD_AREA * 10
        yield check("droop at 15 L/min", droop <= 0.2, measured=f"{droop:.3f}bar", expected="<= 0.2bar")

    def probes(self):
        """Simulation mode: the outlet at the tap's pressure `inlet`. Below the set point the piston stands open and
        the outlet follows the inlet; above it the outlet holds the set point, rising a little with the inlet (its
        push on the tube's rim), within the dead band either side (the outlet rising to close the piston, falling to
        open it); and the lift 15 L/min needs there, with the outlet's droop at that lift."""
        p1 = self.inlet.value / bar.value
        p2 = set_point(p1)
        band = dead_band()
        yield sim.probe("outlet pressure", min(p1, p2) * bar, unit="bar")
        yield sim.probe("outlet, rising (closes)", min(p1, p2 + band / 2) * bar, unit="bar")
        yield sim.probe("outlet, falling (opens)", min(p1, p2 - band / 2) * bar, unit="bar")
        if p1 > p2:  # regulating: the full flow's lift, while the curtain can pass it
            lift = lift_for(15, p1 - p2)
            yield sim.probe("lift for 15 L/min", min(lift, STOP) * mm)
            yield sim.probe("droop at 15 L/min", SPRING.rate.value * min(lift, STOP) / HEAD_AREA * 10 * bar, unit="bar")


__main_part__ = Regulator

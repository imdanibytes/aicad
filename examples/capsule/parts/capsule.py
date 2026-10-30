"""A crew capsule and its service module: aicad's spacecraft generality test (2026-10-30), a CST-100 Starliner-class
vehicle "but actually works": the systems that flew with trouble in 2024 are the ones checked hardest here.

    uv run aicad build examples/capsule

Intake (assumed: Daniel's "maybe we need to make a space ship next", then "Cst100 but actually works?"):
- Purpose: carry four crew to a space station in low Earth orbit and back, landing on land under parachutes. An
  original design of the class, not a copy: the size, the layout and the figures below are this example's own, held
  against the class's public figures (Boeing's and NASA's press figures for CST-100, read from memory): a 4.56m
  capsule, 5.03m tall with its service module, about 13,000kg at launch, 11m³ pressurised, landing under three
  mains on airbags.
- Size: a 4.5m capsule (the class's width, on a 5m launcher's adapter), 4.85m tall with its service module (`TOP`
  to `SM_BOTTOM`), the abort engines' nozzles below that.
- Loads: the cabin at 1.05 bar (15.2psi, a station's air plus its regulator's band), a pressure shell factored 2.0
  on ultimate and 1.5 on yield (crewed pressurised structure, typical: NASA-STD-5001's, from memory), an entry from
  LEO, landing on two of three mains.
- Process and material: the pressure shell spun-formed 2219-T87 aluminium in two halves, machined and bolted at a
  girth flange on an O-ring (no welds: the class's "weldless" shell), an ablative heat shield on a carbon honeycomb
  carrier, a carbon sandwich backshell; titanium propellant tanks and titanium-lined carbon helium bottles (the
  composite kit); niobium thrusters, steel abort engines.

Options considered:
1. A blunt capsule on a service module, landing on land (chosen): what the class is. The heat shield a sphere
   section (radius 1.2 x the diameter), the backshell a 29deg cone over a pressure shell of a dome, a cone and a
   flat forward bulkhead round the docking tunnel; pusher abort engines on the service module.
2. A lifting body (a small spaceplane): lighter on the crew in entry, but its aerodynamics, wings and tiles are far
   past anything aicad reads, and nothing in it would test a revolved shell.
3. A CubeSat: an open spec (CDS rev 14) and very checkable, but not what Daniel asked for.

Pieces: the crew module (`CrewModule`): the heat shield's ablator and carrier, the pressure shell's two halves bolted
on 96 M10 at a girth O-ring (the upper's holes drilled under the lower's), the docking tunnel's hatch on its own
O-ring, two windows, the backshell, a forward cover, the docking ring, three main and two drogue parachute packs,
four crew seats and the cabin's equipment (lumped). The service module (`ServiceModule`): its shell, an aft deck,
four titanium propellant tanks, two helium bottles, four thruster pods (doghouses) each with six RCS thrusters and an
orbital manoeuvring thruster, and four abort engines. 59 parts, about 45s cold.

How it is laid out: z up the capsule's axis, 0 at the heat shield's lowest point (mm); the service module below, its
shell rising round the heat shield to just under its rim. Lumped parts (seats, equipment, pods, packed parachutes)
are envelopes at an effective density named in project.toml, and what has no body at all is `UNMODELLED`'s
estimates: their masses are estimates, kept apart from the structure's.

What aicad checks (`flight.py` holds the sums aicad has no kit for): the pressure shell as membranes (the cone's
hoop stress 79MPa and the aft dome's at 2 x MDP, of 2219's 434MPa), the flat forward bulkhead as a clamped plate
(152MPa: 40mm thick, the heaviest piece of the shell), the girth bolts (20kN each at 2 x MDP, of an M10 12.9's 56kN)
and their pitch, the girth, hatch and helium-flange O-ring glands (the kit's squeeze, compression, fill and
extrusion), that the hatch seats with the pressure and the docking passage is 800mm, the hatch plate and the window
panes as plates; the propellant tanks' walls; the helium bottles by the composite kit (to ISO 11119-2: burst 988bar
in the hoop plies, past three times their 310bar) and the 11.3kg of helium they give up against the 10.6kg the tanks
need; delta-v (806m/s) and the abort engines' thrust to weight (7.6) and propellant from the model's mass; the entry
of the crew module at its own mass (4.4g, 34W/cm² at the nose, 4.6kJ/cm²) and the ablator's thickness from it (55mm
of 50mm needed); the parachutes' descent (7.8m/s on two of three 25m mains) and their packs; the crew module's
centre of mass (0.29 D over the nose). Two checks fail on purpose, as comparisons with the class's public figures:
the mass at launch (9.2t of the class's 13t) and the pressurised volume (13.9m³ of its 11m³). A mismatch is a
mismatch: this vehicle is not CST-100, and what the model draws no body for is listed, not fitted.

What it does not: anything thermal (the doghouses' heat soak that overheated the 2024 flight's thrusters and swelled
their poppet seals, the cabin, radiators), any seal's compound against the propellants (aicad's O-rings are NBR
only), launch and landing loads and the vehicle's modes, the junctions' bending between dome, cone and bulkhead,
the shoulder's and backshell's heating, a trimmed entry's lift (the centre of mass is on the axis: the entry flies a
fixed lift share), the side hatch, the docking mechanism, the airbags, the thruster pods' plumbing, guidance; see
docs/superpowers/practice/2026-10-30-capsule-findings.md."""
import math

from aicad import (M10, Assembly, Box, Cylinder, Datum, Holes, Length, Part, Revolve, Sketch, centre_of_mass, check,
                   deg, drill, hole, joint, mass, mm)
from aicad.kits import composite, fluid
from parts import flight

bar = composite.bar


def P(r, z):
    """A section point (r, z) in mm."""
    return (r * mm, z * mm)


class Line:
    """A generator of a cone in the (r, z) half-plane: through `p` along the unit `d` (upward); `n` its inward
    normal (toward the axis)."""

    def __init__(self, p, q):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        self.p, self.d = p, ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        self.n = (-self.d[1], self.d[0]) if self.d[0] < 0 else (self.d[1], -self.d[0])

    def offset(self, k):
        """The parallel generator `k` mm inward."""
        p = (self.p[0] + k * self.n[0], self.p[1] + k * self.n[1])
        return Line(p, (p[0] + self.d[0], p[1] + self.d[1]))

    def r(self, z):
        return self.p[0] + (z - self.p[1]) / self.d[1] * self.d[0]


def through(p0, p1, centre):
    """The middle of the short arc from `p0` to `p1` (r, z) round `centre`: `arc_to(..., through=)` goes the short
    way whichever way round it turns."""
    cx, cy = centre
    rad = math.hypot(p1[0] - cx, p1[1] - cy)
    a0, a1 = math.atan2(p0[1] - cy, p0[0] - cx), math.atan2(p1[1] - cy, p1[0] - cx)
    if a1 - a0 > math.pi:
        a1 -= 2 * math.pi
    elif a0 - a1 > math.pi:
        a1 += 2 * math.pi
    mid = (a0 + a1) / 2
    return P(cx + rad * math.cos(mid), cy + rad * math.sin(mid))


def meets_sphere(line, zc, radius, lo, hi):
    """The z where `line` meets the sphere about (0, zc) of `radius`, its lower half, between `lo` and `hi`."""
    f = lambda z: line.r(z) ** 2 - (radius ** 2 - (z - zc) ** 2)
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


# --- the outline ----------------------------------------------------------------------------------------------------
R = 2250.0  # the capsule's radius (4.5m across)
RS = 1.2 * 2 * R  # the heat shield's sphere (5.4m: 1.2 x the diameter, Apollo's and the class's proportion)
T_ABL, T_CAR = 55.0, 25.0  # the ablator and its carrier's sandwich
Z_EDGE = RS - math.sqrt(RS ** 2 - R ** 2)  # the shield's rim
BS_BOTTOM, BS_TOP, BS_TOP_R, T_BS = 570.0, 2650.0, 1100.0, 30.0  # the backshell's cone and thickness
BACKSHELL = Line((R, BS_BOTTOM), (BS_TOP_R, BS_TOP))
GAP = 150.0  # the backshell's stand-off from the pressure shell (stringers, insulation, lines)
T_PS = 6.0  # the pressure shell's cone, an isogrid smeared to its mass (assumed)
PS_OUT, PS_IN = BACKSHELL.offset(T_BS + GAP), BACKSHELL.offset(T_BS + GAP + T_PS)
ZD, RD = 250.0, 4500.0  # the aft dome's lowest point and its sphere
ZC = ZD + RD
Z_DOME_OUT = meets_sphere(PS_OUT, ZC, RD, ZD, ZC)
Z_DOME_IN = meets_sphere(PS_IN, ZC, RD - T_PS, ZD, ZC)
Z_GIRTH, FL_OUT, FL_T = 1200.0, 110.0, 30.0  # the girth flange: its face, its reach past the cone, each half's depth
ZF, T_BF = 2050.0, 40.0  # the forward bulkhead's top and its depth: a flat plate (see its check)
TUN_R, T_TUN, LIP_R, T_LIP = 450.0, 8.0, 400.0, 25.0  # the docking tunnel: inside radius, wall, the hatch's lip
Z_TT = 2700.0  # the tunnel's top
TOP = Z_TT + 200.0  # the docking ring's top



def cabin_volume(steps=4000):
    """The pressure shell's inside, m³: its inside radius integrated up the axis (the aft dome, the cone, the tunnel
    to the hatch)."""
    lo, hi = ZD + T_PS, Z_TT - T_LIP - T_HATCH
    total, dz = 0.0, (hi - lo) / steps
    for i in range(steps):
        z = lo + (i + 0.5) * dz
        if z < Z_DOME_IN:
            r = math.sqrt(max((RD - T_PS) ** 2 - (z - ZC) ** 2, 0.0))
        elif z < ZF - T_BF:
            r = PS_IN.r(z)
        else:
            r = TUN_R
        total += math.pi * r * r * dz
    return total / 1e9


# --- the pressures --------------------------------------------------------------------------------------------------
MDP = 1.05 * bar  # the cabin's most pressure (15.2psi)
ULTIMATE, PROOF = 2.0, 1.5  # factors on MDP: ultimate against the tensile strength, yield against the proof
AL2219 = {"yield": 352.0, "uts": 434.0}  # 2219-T87 plate, MPa (typical: MMPDS's B-basis, from memory)
GIRTH_SEAL = fluid.Gland(fluid.oring(3444 * mm, 5.3 * mm), "face", 3420 * mm, pressure="internal",
                         opens="+z")
HATCH_SEAL = fluid.Gland(fluid.oring(820 * mm, 5.3 * mm), "face", 820 * mm, pressure="external", opens="+z")
GIRTH_BOLTS, GIRTH_BOLT_R = 96, 1760.0  # M10 12.9 through both flanges
M10_PROOF = 970.0 * 58.0  # N: an M10 12.9's proof load (ISO 898-1: 970MPa on its 58mm² stress area)
T_HATCH, HATCH_R = 30.0, 440.0
WINDOW_D, WINDOW_T, WINDOW_Z = 300.0, 22.0, 1650.0  # the windows' clear opening, their pane, their centre's height
SILICA_ALLOW = 7.0  # MPa: fused silica's long-term design stress (typical: a third of its 20MPa or so)

# --- the service module ---------------------------------------------------------------------------------------------
SM_TOP, SM_BOTTOM, T_SM = Z_EDGE - 30, -1950.0, 4.0  # its shell rises round the heat shield to 30mm under its rim
DECK_T = 40.0
TANK_R, TANK_T, TANK_AT, TANK_Z = 500.0, 2.0, 1250.0, -1390.0  # Ti-6Al-4V spheres
TANK_MEOP = 24 * bar  # the tanks' most expected operating pressure (pressure-fed, typical)
TI = {"yield": 880.0, "uts": 950.0}
POD_AT, POD_Z = 2450.0, -1700.0  # the thruster pods' boxes: centre radius, bottom

# the helium bottles (composite kit): a 250mm Ti-lined carbon bottle at 310 bar (4500psi)
HE_MEOP = 310 * bar
HE_DOME = composite.Dome.isotensoid(240 * mm, 25 * mm)
HE_LENGTH = 560 * mm
HE = composite.Vessel(HE_DOME, HE_LENGTH,
                      liner=composite.Liner(composite.TI6AL4V, 0.8 * mm, neck=30 * mm, boss=15 * mm),
                      helical=composite.Plies(composite.T700_EPOXY, 8, 0.6 * mm),
                      hoop=composite.Plies(composite.T700_EPOXY, 18, 0.6 * mm),
                      band=12 * mm)

# the pods' helium manifold: each flange a face O-ring at the bottles' full pressure, on a back-up ring (the 2024
# flight's leaks were at such flanges); the manifold itself is not drawn
HE_FLANGE = fluid.Gland(fluid.oring(14.2 * mm, 2.62 * mm), "face", 22 * mm, pressure="internal", backups=1)

# the thrusters: (chamber radius, chamber length, throat radius, exit radius, length, wall), mm; thrust N; Isp s
RCS = (30.0, 70.0, 8.0, 50.0, 170.0, 1.5)
OMAC = (70.0, 140.0, 22.0, 150.0, 450.0, 2.5)
LAE = (200.0, 350.0, 95.0, 380.0, 1100.0, 8.0)
LAE_THRUST, LAE_ISP, LAE_CANT = 178e3, 260.0, 15.0  # 40,000lbf each (the class's), sea level; canted out
ABORT_DROP = 60.0  # the abort engines' chambers hang this far under the deck: their canted thrust mounts not modelled
OMAC_THRUST, ISP = 6.7e3, 290.0  # the manoeuvring thrusters: 1,500lbf, MMH/NTO pressure-fed
MMH, NTO = 880.0, 1440.0  # kg/m³

MAIN_D, CANOPY_KG_M2 = 25.0, 0.10  # the mains' nominal diameter, m; a ringsail's canopy, lines and riser, kg/m²

# what the model draws no body for, kg (estimates, typical of the class: assumed, none read)
UNMODELLED = {"the crew module's RCS: twelve thrusters, hydrazine tanks and propellant": 250,
              "six landing airbags": 150, "the crew module's harness": 300, "insulation and debris shielding": 150,
              "crew cargo": 100, "the service module's batteries, solar cells and avionics": 400,
              "propellant lines, valves and regulators": 200, "radiator loops and their fluid": 150,
              "the service module's harness": 150, "the service module's tank supports and stringers": 300}

# --- the class's public figures (Boeing's and NASA's press figures, from memory) -----------------------------------
LISTED_MASS, LISTED_VOLUME = 13000.0, 11.0  # kg at launch, m³ pressurised


class HeatShield(Part):
    """The ablator: an Avcoat-class epoxy novolac in a phenolic honeycomb, gunned cell by cell into the honeycomb
    bonded on the carrier, cured, then machined to its outline. A sphere section `T_ABL` thick."""

    material = "ablator"
    colour = "#5C4A3A"

    def build(self):
        edge_out = (R, Z_EDGE)
        w = ((0 - R) / RS, (RS - Z_EDGE) / RS)  # the unit ray from the rim toward the sphere's centre
        edge_in = (R + T_ABL * w[0], Z_EDGE + T_ABL * w[1])
        c = (0, RS)
        section = (Sketch.path().arc_to(P(*edge_out), through=through((0, 0), edge_out, c)).line_to(P(*edge_in))
                   .arc_to(P(0, T_ABL), through=through(edge_in, (0, T_ABL), c)).close())
        self.axial = Datum.axial("+z")
        self.body = Revolve(section.on(self.axial))


class Carrier(Part):
    """The heat shield's carrier: a carbon/epoxy sandwich on aluminium honeycomb, the ablator bonded on its outside,
    the capsule's aft structure bolted to its inside (the bolts not modelled)."""

    material = "cfrp_honeycomb"
    colour = "#2F2F2F"

    def build(self):
        w = (-R / RS, (RS - Z_EDGE) / RS)
        a, b, c = T_ABL, T_ABL + T_CAR, (0, RS)
        ea, eb = (R + a * w[0], Z_EDGE + a * w[1]), (R + b * w[0], Z_EDGE + b * w[1])
        section = (Sketch.path(start=P(0, a)).arc_to(P(*ea), through=through((0, a), ea, c))
                   .line_to(P(*eb)).arc_to(P(0, b), through=through(eb, (0, b), c)).close())
        self.axial = Datum.axial("+z")
        self.body = Revolve(section.on(self.axial))


class LowerShell(Part):
    """The pressure shell's lower half: the aft dome and the cone to the girth flange, spun-formed from one 2219
    plate and machined (its isogrid smeared: `T_PS`). The flange's top face carries the girth O-ring's groove and
    96 M10 clearance holes. Its port `girth`: the flange's face, n up."""

    colour = "#B9C2CC"

    def build(self):
        g = Z_GIRTH
        c, out, inn = (0, ZC), (PS_OUT.r(Z_DOME_OUT), Z_DOME_OUT), (PS_IN.r(Z_DOME_IN), Z_DOME_IN)
        section = (Sketch.path(start=P(0, ZD)).arc_to(P(*out), through=through((0, ZD), out, c))
                   .line_to(P(PS_OUT.r(g - FL_T), g - FL_T)).line_to(P(PS_OUT.r(g) + FL_OUT, g - FL_T))
                   .line_to(P(PS_OUT.r(g) + FL_OUT, g))
                   .line_to(P(PS_IN.r(g), g), key="flange")
                   .line_to(P(*inn)).arc_to(P(0, ZD + T_PS), through=through(inn, (0, ZD + T_PS), c)).close())
        self.axial = Datum.axial("+z")
        self.body = Revolve(section.on(self.axial))
        self.seal_groove = Revolve(GIRTH_SEAL.section(g * mm).on(self.axial), cut=True)
        self.girth_face = Datum.frame(at=(0 * mm, 0 * mm, g * mm), normal="+z")
        self.bolts = Holes(hole.clearance(M10), depth=FL_T * mm,
                           at=[P(GIRTH_BOLT_R * math.cos(a), GIRTH_BOLT_R * math.sin(a))
                               for a in (2 * math.pi * (i + 0.5) / GIRTH_BOLTS for i in range(GIRTH_BOLTS))]
                           ).through(self.girth_face)


class UpperShell(Part):
    """The pressure shell's upper half: the cone from the girth flange, the flat forward bulkhead and the docking
    tunnel with the hatch's lip, spun-formed and machined like the lower; two window openings in the cone. Its
    ports: `girth` (the flange's underside, n down), `window[i]` (a frame 12mm in from the cone's inside at each
    window, n into the cabin: the pane's seat)."""

    colour = "#B9C2CC"

    def build(self):
        g = Z_GIRTH
        section = (Sketch.path(start=P(PS_IN.r(g), g)).line_to(P(PS_OUT.r(g) + FL_OUT, g), key="flange")
                   .line_to(P(PS_OUT.r(g) + FL_OUT, g + FL_T)).line_to(P(PS_OUT.r(g + FL_T), g + FL_T))
                   .line_to(P(PS_OUT.r(ZF), ZF)).line_to(P(TUN_R + T_TUN, ZF))
                   .line_to(P(TUN_R + T_TUN, Z_TT)).line_to(P(LIP_R, Z_TT), key="tunnel_top")
                   .line_to(P(LIP_R, Z_TT - T_LIP)).line_to(P(TUN_R, Z_TT - T_LIP), key="lip")
                   .line_to(P(TUN_R, ZF - T_BF)).line_to(P(PS_IN.r(ZF - T_BF), ZF - T_BF)).close())
        self.axial = Datum.axial("+z")
        self.body = Revolve(section.on(self.axial))
        self.girth_face = Datum.frame(at=(0 * mm, 0 * mm, g * mm), normal="-z")
        n = PS_OUT.n  # the cone's inward normal in (r, z): the window's axis
        out = (-n[0], -n[1])
        for i, a in enumerate((0.0, math.pi)):
            c, s = math.cos(a), math.sin(a)
            r0 = PS_OUT.r(WINDOW_Z)
            outside = Datum.frame(at=(r0 * c * mm, r0 * s * mm, WINDOW_Z * mm),
                                  normal=(out[0] * c, out[0] * s, out[1]))
            setattr(self, f"window_face_{i}", outside)
            cut = Holes(WINDOW_D * mm, depth=(T_PS + 10) * mm).through(outside)
            setattr(self, f"window_cut_{i}", cut)
            self.allow("hole-edge", on=cut, reason="a window square through the cone: its bore breaks out of the "
                                                   "cone's two curved faces, which the lint reads as an edge")
            k = T_PS + 12.0  # the pane's seat: 12mm in from the cone's inside (its sag over the pane is 9mm)
            seat = Datum.frame(at=((r0 + k * n[0]) * c * mm, (r0 + k * n[0]) * s * mm, (WINDOW_Z + k * n[1]) * mm),
                               normal=(n[0] * c, n[0] * s, n[1]))
            setattr(self, f"seat_{i}", seat)
            self.port(f"window_{i}", seat)


class Hatch(Part):
    """The docking tunnel's hatch: a 6061 plate under the tunnel's lip, so the cabin's pressure seats it (it opens
    down, into the cabin); its O-ring in a face groove on top. Its own z 0 is its underside."""

    material = "aluminium_6061"
    colour = "#9AA5B1"

    def build(self):
        self.body = Cylinder(HATCH_R * mm, T_HATCH * mm)
        self.axial = Datum.axial("+z")
        self.seal_groove = Revolve(HATCH_SEAL.section(T_HATCH * mm).on(self.axial), cut=True)


class Window(Part):
    """A window: two fused silica panes as one 22mm block (the pressure pane and the redundant one), on a seat 12mm
    inside the cone: its frame, a machined boss with its two seals, is not modelled. Its port `seat`: its outer
    face."""

    material = "fused_silica"
    colour = "#9FD3E6"

    def build(self):
        self.body = Cylinder((WINDOW_D / 2 + 30) * mm, WINDOW_T * mm)
        self.port("seat", self.body.top)


class Backshell(Part):
    """The backshell: a carbon sandwich cone with its thermal blankets (lumped in its density), from the shield's
    rim to the forward bay; two window openings in line with the pressure shell's."""

    material = "backshell"
    colour = "#E8E6E1"

    def build(self):
        inner = BACKSHELL.offset(T_BS)
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[P(R, BS_BOTTOM), P(inner.r(BS_BOTTOM), BS_BOTTOM),
                                                   P(inner.r(BS_TOP), BS_TOP), P(BS_TOP_R, BS_TOP)][::-1])
                            .on(self.axial))
        n = BACKSHELL.n
        for i, a in enumerate((0.0, math.pi)):
            c, s = math.cos(a), math.sin(a)
            z = WINDOW_Z + (T_BS + GAP) * n[1]  # along the window's axis from the pressure shell's opening
            r0 = BACKSHELL.r(z)
            outside = Datum.frame(at=(r0 * c * mm, r0 * s * mm, z * mm), normal=(-n[0] * c, -n[0] * s, -n[1]))
            setattr(self, f"window_face_{i}", outside)
            cut = Holes((WINDOW_D + 60) * mm, depth=(T_BS + 10) * mm).through(outside)
            setattr(self, f"window_cut_{i}", cut)
            self.allow("hole-edge", on=cut, reason="a window square through the cone: its bore breaks out of the "
                                                   "cone's two curved faces, which the lint reads as an edge")


class ForwardCover(Part):
    """The forward bay's cover: a carbon sandwich ring over the parachute bay, round the docking ring; thrown off by
    its pyrotechnic bolts to let the drogues out."""

    material = "backshell"
    colour = "#E8E6E1"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[P(650, BS_TOP), P(BS_TOP_R, BS_TOP), P(BS_TOP_R, BS_TOP + 30),
                                                   P(650, BS_TOP + 30)]).on(self.axial))


class DockingRing(Part):
    """The docking system's passive ring (an IDSS-compatible interface: its guide petals, latches and seals bought
    with it, not modelled), on the tunnel's top."""

    material = "aluminium_6061"
    colour = "#C7CDD3"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[P(420, Z_TT), P(620, Z_TT), P(620, Z_TT + 40), P(520, Z_TT + 60),
                                                   P(520, TOP), P(470, TOP), P(470, Z_TT + 40),
                                                   P(420, Z_TT + 40)]).on(self.axial))


class Pack(Part):
    """A parachute in its bag, pressure packed (a canopy, its lines and riser, lumped)."""

    material = "packed_parachute"
    colour = "#E07B39"
    radius: Length = 260 * mm
    height: Length = 480 * mm

    def build(self):
        self.body = Cylinder(self.radius, self.height)


class Seat(Part):
    """A crew member, supine on a seat with its stroking attenuators (lumped: 140kg over its envelope)."""

    material = "crew_seat"
    colour = "#3B6EA5"

    def build(self):
        self.body = Box(1800 * mm, 520 * mm, 550 * mm)


class Equipment(Part):
    """A rack of the cabin's equipment, lumped: `material` names what it holds."""

    colour = "#7A8B5A"
    width: Length = 600 * mm
    depth: Length = 400 * mm
    height: Length = 500 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.height)


class Avionics(Equipment):
    material = "avionics"


class LifeSupport(Equipment):
    material = "eclss"


class CrewModule(Assembly):
    """The crew module: the heat shield on its carrier, the pressure shell's two halves bolted at the girth with the
    O-ring between, the hatch under the tunnel's lip, two windows, the backshell, the forward cover and docking
    ring, the parachute packs and the cabin's fit-out."""

    def build(self):
        self.shield = HeatShield()
        self.carrier = Carrier()
        self.lower = LowerShell()
        self.upper = UpperShell()
        self.girth_ring = fluid.ORing(GIRTH_SEAL, Z_GIRTH * mm)
        drill(self.upper, "bolts", hole.clearance(M10), under=self.lower.bolts)
        self.hatch = Hatch().at(0 * mm, 0 * mm, (Z_TT - T_LIP - T_HATCH) * mm)
        self.hatch_ring = fluid.ORing(HATCH_SEAL, T_HATCH * mm).at(0 * mm, 0 * mm, (Z_TT - T_LIP - T_HATCH) * mm)
        self.windows = [Window() for _ in range(2)]
        for i, w in enumerate(self.windows):
            joint(getattr(self.upper, f"window_{i}"), w.seat)
        self.backshell = Backshell()
        self.cover = ForwardCover()
        self.docking = DockingRing()
        r = 820.0
        self.mains = [Pack().at(r * math.cos(a) * mm, r * math.sin(a) * mm, (ZF + 10) * mm)
                      for a in (math.radians(d) for d in (0, 120, 240))]
        self.drogues = [Pack(radius=150 * mm, height=350 * mm).at(r * math.cos(a) * mm, r * math.sin(a) * mm,
                                                              (ZF + 10) * mm)
                        for a in (math.radians(d) for d in (60, 180))]
        self.seats = [Seat().at(0 * mm, y * mm, 600 * mm) for y in (-840, -280, 280, 840)]
        self.avionics = [Avionics().at(0 * mm, y * mm, 1300 * mm) for y in (-800, 800)]
        self.life_support = LifeSupport(width=500 * mm, depth=800 * mm, height=400 * mm).at(-750 * mm, 0 * mm,
                                                                                       1250 * mm)

    def checks(self):
        p_ult = ULTIMATE * MDP.value  # MPa
        # the shell as membranes: the cone's hoop stress at its widest, p r / (t cos a); the aft dome's p R / 2t
        cos_a = PS_OUT.d[1]
        r_max = PS_OUT.r(Z_DOME_OUT)
        for what, stress in (("the cone's hoop stress", p_ult * r_max / (T_PS * cos_a)),
                             ("the aft dome's membrane stress", p_ult * RD / (2 * T_PS))):
            yield check(f"pressure shell: {what} at {ULTIMATE:g} x MDP", stress <= AL2219["uts"],
                        measured=f"{stress:.0f}MPa", expected=f"<= {AL2219['uts']:.0f}MPa (2219-T87's ultimate)")
            yield check(f"pressure shell: {what} at {PROOF:g} x MDP", stress * PROOF / ULTIMATE <= AL2219["yield"],
                        measured=f"{stress * PROOF / ULTIMATE:.0f}MPa",
                        expected=f"<= {AL2219['yield']:.0f}MPa (its yield)")
        # the flat forward bulkhead: a clamped round plate over the cone's inside radius (the tunnel's stiffening
        # ignored: conservative), Roark
        a = PS_IN.r(ZF - T_BF)
        for factor, allow, what in ((ULTIMATE, AL2219["uts"], "ultimate"), (PROOF, AL2219["yield"], "yield")):
            stress = flight.plate(factor * MDP.value, a, T_BF, edge="clamped")
            yield check(f"forward bulkhead at {factor:g} x MDP", stress <= allow, measured=f"{stress:.0f}MPa",
                        expected=f"<= {allow:.0f}MPa (2219-T87's {what}; a {T_BF:g}mm plate clamped at r {a:.0f}mm)")
        # the girth flange: its bolts take the pressure's end load inside the O-ring at the ultimate pressure
        seal_r = GIRTH_SEAL.seal_d.value / 2
        per_bolt = p_ult * math.pi * seal_r ** 2 / GIRTH_BOLTS
        yield check(f"girth bolts: {GIRTH_BOLTS} M10 12.9 at {ULTIMATE:g} x MDP", per_bolt <= M10_PROOF,
                    measured=f"{per_bolt / 1000:.1f}kN a bolt",
                    expected=f"<= {M10_PROOF / 1000:.1f}kN (its proof load)")
        pitch = 2 * math.pi * GIRTH_BOLT_R / GIRTH_BOLTS
        yield check("girth bolts' pitch", pitch <= 12 * 10, measured=f"{pitch:.0f}mm",
                    expected="<= 12 d (120mm: an O-ring flange's bolts close enough to keep its faces shut, typical)")
        yield from GIRTH_SEAL.checks(PROOF * MDP)
        # the hatch: under the lip, so the pressure seats it; its plate simply supported on its seal
        yield check("the hatch seats with the pressure", LIP_R < HATCH_R < TUN_R,
                    measured=f"the hatch Ø{2 * HATCH_R:g} under a lip Ø{2 * LIP_R:g} in a Ø{2 * TUN_R:g} tunnel",
                    expected="under the lip (it opens into the cabin) and inside the tunnel")
        yield check("the docking passage", 2 * LIP_R >= 800, measured=f"Ø{2 * LIP_R:g}mm",
                    expected="Ø800mm or more (IDSS's passageway, from memory)")
        stress = flight.plate(p_ult, HATCH_SEAL.seal_d.value / 2, T_HATCH)
        yield check(f"hatch plate at {ULTIMATE:g} x MDP", stress <= 310, measured=f"{stress:.0f}MPa",
                    expected="<= 310MPa (6061-T6's ultimate)")
        yield from HATCH_SEAL.checks(PROOF * MDP)
        # the windows: each pane simply supported over its opening
        stress = flight.plate(MDP.value, WINDOW_D / 2, WINDOW_T)
        yield check("window pane at MDP", stress <= SILICA_ALLOW, measured=f"{stress:.1f}MPa",
                    expected=f"<= {SILICA_ALLOW:g}MPa (fused silica's long-term design stress, typical)")
        litres = cabin_volume()
        yield check("pressurised volume", abs(litres - LISTED_VOLUME) <= 0.2 * LISTED_VOLUME,
                    measured=f"{litres:.1f}m³", expected=f"{LISTED_VOLUME:g}m³ ±20% (the class's)")


class Nozzle(Part):
    """A thruster: its chamber (the valve and injector lumped into it) and a conical nozzle, radiation cooled, of
    niobium C103. Its port `mount`: the chamber's back, n back (its exhaust goes out its own +z)."""

    material = "niobium_c103"
    colour = "#6E6A73"
    shape = RCS

    def build(self):
        cr, cl, tr, er, length, w = self.shape
        cv = (cr - tr) * 1.2  # the converging cone
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[P(0, 0), P(cr, 0), P(cr, cl), P(tr + w, cl + cv),
                                                   P(er + w, length), P(er, length), P(tr, cl + cv),
                                                   P(cr - w, cl), P(cr - w, 3 * w), P(0, 3 * w)]).on(self.axial))
        self.back = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("mount", self.back)


class Omac(Nozzle):
    """An orbital manoeuvring thruster: 6.7kN, the pods' main engine."""

    shape = OMAC


class Abort(Nozzle):
    """An abort engine: a pusher, fed from the service module's tanks, its nozzle canted out from the axis."""

    material = "stainless_316"
    shape = LAE


class SmShell(Part):
    """The service module's shell: a 2219 cylinder, its outside the radiators (their panels and loops not modelled),
    rising round the heat shield to just under its rim (the separation ring and the umbilical between them are not
    modelled)."""

    colour = "#D9D9D6"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[P(R - T_SM, SM_BOTTOM), P(R, SM_BOTTOM), P(R, SM_TOP),
                                                   P(R - T_SM, SM_TOP)]).on(self.axial))


class AftDeck(Part):
    """The aft deck: the service module's thrust structure, a carbon sandwich, the tanks and the abort engines on
    it. Its ports `abort[i]`: the abort engines' mounts on its underside, canted `LAE_CANT` out."""

    material = "cfrp_honeycomb"
    colour = "#4A4A4A"

    def build(self):
        self.body = Cylinder((R - T_SM) * mm, DECK_T * mm)
        c = math.radians(LAE_CANT)
        for i in range(4):
            a = math.radians(45 + 90 * i)
            frame = Datum.frame(at=(1350 * math.cos(a) * mm, 1350 * math.sin(a) * mm, -ABORT_DROP * mm),
                                normal=(math.sin(c) * math.cos(a), math.sin(c) * math.sin(a), -math.cos(c)))
            setattr(self, f"abort_frame_{i}", frame)
            self.port(f"abort_{i}", frame)


class Tank(Part):
    """A propellant tank: a Ti-6Al-4V sphere, two hemispheres machined from forgings and welded at the equator
    (its diaphragm, ports and girth weld not modelled). MMH in two, NTO in two."""

    material = "titanium_6al4v"
    colour = "#A39E93"

    def build(self):
        o, i = TANK_R, TANK_R - TANK_T
        self.axial = Datum.axial("+z")
        self.body = Revolve((Sketch.path(start=P(0, -o)).arc_to(P(0, o), through=P(o, 0)).line_to(P(0, i))
                             .arc_to(P(0, -i), through=P(i, 0)).close()).on(self.axial))


class Pod(Part):
    """A thruster pod (doghouse): the fairing over six RCS thrusters, an orbital manoeuvring thruster and their
    valves, lines and heaters, lumped. Its own +x points out from the axis. Ports: `out`, `cw`, `ccw`, `up`,
    `down`, its faces."""

    material = "rcs_pod"
    colour = "#C9C3B5"

    def build(self):
        self.body = Box(400 * mm, 600 * mm, 900 * mm)
        for name, face in (("out", self.body.right), ("cw", self.body.front), ("ccw", self.body.back),
                           ("up", self.body.top), ("down", self.body.bottom)):
            self.port(name, face)


class Liner(Part):
    """A helium bottle's liner: Ti-6Al-4V, spun and machined, its neck threaded for the valve."""

    process = "turn"
    material = "titanium_6al4v"
    colour = "#A39E93"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(HE.liner_section().on(self.axial))
        self.cavity = Revolve(HE.cavity_section().on(self.axial), cut=True)
        self.allow("turn-stock", reason="spun from a forged blank, not turned from bar: only its neck is turned")
        self.allow("cnc-thin-wall", reason="a 0.8mm titanium liner, spun and chemically milled, not machined: the "
                                           "carbon carries the pressure")


class Helical(Part):
    """A helium bottle's helical plies: T700S/epoxy over the liner and its domes."""

    process = "wound"
    material = "carbon_epoxy"
    colour = "#2B2B2B"

    def section(self):
        return HE.helical_section()

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(self.section().on(self.axial))


class Hoop(Helical):
    """A helium bottle's hoop plies, on the cylinder."""

    colour = "#4A4A4A"

    def section(self):
        return HE.hoop_section()


class Bottle(Assembly):
    """A helium bottle: the titanium liner wound with carbon (helical over the domes, hoop on the cylinder)."""

    def build(self):
        self.liner = Liner()
        self.helical = Helical()
        self.hoop = Hoop()
        self.on_liner = composite.wound(self.helical, onto=self.liner)
        self.on_helical = composite.wound(self.hoop, onto=self.helical)


class ServiceModule(Assembly):
    """The service module: shell, aft deck, four propellant tanks, two helium bottles, four thruster pods with their
    thrusters, four abort engines under the deck."""

    def build(self):
        self.shell = SmShell()
        self.deck = AftDeck().at(0 * mm, 0 * mm, SM_BOTTOM * mm)
        a = TANK_AT / math.sqrt(2)
        self.tanks = [Tank().at(x * mm, y * mm, TANK_Z * mm) for x, y in ((a, a), (-a, a), (-a, -a), (a, -a))]
        z = SM_BOTTOM + DECK_T + 30 + HE_DOME.depth + HE.liner.boss  # the aft boss 30mm over the deck
        self.bottles = [Bottle().at(0 * mm, y * mm, z * mm) for y in (-420, 420)]
        self.pods = [Pod().at(POD_AT * math.cos(math.radians(t)) * mm, POD_AT * math.sin(math.radians(t)) * mm,
                              POD_Z * mm, turn=t * deg) for t in (0, 90, 180, 270)]
        faces = (("out", (0, 250)), ("out", (0, -250)), ("cw", (0, 300)), ("ccw", (0, 300)), ("up", (0, 0)),
                 ("down", (120, 0)))
        self.rcs = [Nozzle() for _ in range(len(self.pods) * len(faces))]
        self.omac = [Omac() for _ in self.pods]
        for i, pod in enumerate(self.pods):
            for k, (face, (u, v)) in enumerate(faces):
                joint(getattr(pod, face), self.rcs[i * len(faces) + k].mount, offset=(u * mm, v * mm, 0 * mm))
            joint(pod.down, self.omac[i].mount, offset=(-100 * mm, 0 * mm, 0 * mm))
        self.aborts = [Abort() for _ in range(4)]
        for i, engine in enumerate(self.aborts):
            joint(getattr(self.deck, f"abort_{i}"), engine.mount)

    def checks(self):
        # the tanks: a sphere's membrane stress p r / 2t, factored 2.0 on ultimate (crewed, typical) and 1.5 on yield
        stress = TANK_MEOP.value * (TANK_R - TANK_T) / (2 * TANK_T)
        for factor, allow, what in ((2.0, TI["uts"], "ultimate"), (1.5, TI["yield"], "yield")):
            yield check(f"propellant tanks at {factor:g} x MEOP", factor * stress <= allow,
                        measured=f"{factor * stress:.0f}MPa", expected=f"<= {allow:.0f}MPa (Ti-6Al-4V's {what})")
        # the helium bottles (the composite kit, to ISO 11119-2: a ground cylinder's rules, the only ones it has):
        # proof 1.5 x MEOP, burst twice that, the fibre stress ratio 2.4; autofrettage just past proof; a hundred fills
        yield from HE.checks(working=HE_MEOP, test=1.5 * HE_MEOP, autofrettage=1.55 * HE_MEOP, cycles=100,
                             name="helium bottle")
        # the helium manifold's flange seals at the bottles' proof pressure (their compound is NBR: aicad has no other,
        # and none is read against helium's permeation or the propellants' vapour)
        yield from HE_FLANGE.checks(1.5 * HE_MEOP)
        # what the bottles hold against what the tanks need to be emptied at their pressure
        tanks = 4 * 4 / 3 * math.pi * ((TANK_R - TANK_T) / 1000) ** 3
        full, empty = HE_MEOP.value * 1e6, 1.1 * TANK_MEOP.value * 1e6  # Pa: down to just over the tanks'
        held = len(self.bottles) * flight.helium_held(HE.capacity() / 1e9, full, empty)
        needed = flight.helium_needed(tanks, TANK_MEOP.value * 1e6)
        yield check("helium: the bottles empty the tanks", held >= needed,
                    measured=f"{held:.1f}kg given up from {full / 1e5:.0f} to {empty / 1e5:.0f}bar",
                    expected=f">= {needed:.1f}kg to hold {tanks:.2f}m³ at {TANK_MEOP.value * 10:.0f}bar")



class Capsule(Assembly):
    """The crew module on its service module."""

    def build(self):
        self.cm = CrewModule()
        self.sm = ServiceModule()

    def checks(self):
        cm = self.cm
        drawn = mass(self).value / 1000
        dry = drawn + sum(UNMODELLED.values())
        # the propellant: the tanks full less 5% ullage, MMH in two and NTO in two (an O/F of 1.64 by volume alike)
        each = 0.95 * 4 / 3 * math.pi * ((TANK_R - TANK_T) / 1000) ** 3
        propellant = 2 * each * (MMH + NTO)
        wet = dry + propellant
        yield check("mass at launch", abs(wet - LISTED_MASS) <= 0.15 * LISTED_MASS,
                    measured=f"{wet:.0f}kg ({drawn:.0f}kg drawn, {sum(UNMODELLED.values())}kg not drawn, "
                             f"{propellant:.0f}kg of propellant)",
                    expected=f"{LISTED_MASS:.0f}kg ±15% (the class's)")
        # orbit: insertion's top-up, rendezvous, station keeping, the deorbit burn and a reserve (assumed, typical
        # of the class's mission: about 400m/s), the crew module's entry mass left after the service module is cast
        dv = flight.delta_v(ISP, wet, dry)
        yield check("delta-v", dv >= 400, measured=f"{dv:.0f}m/s at Isp {ISP:g}s", expected=">= 400m/s (assumed)")
        # abort: the four engines push the whole vehicle off a failing booster on the pad
        thrust = 4 * LAE_THRUST * math.cos(math.radians(LAE_CANT))
        tw = thrust / (wet * flight.G0)
        yield check("abort: thrust to weight on the pad", tw >= 4.0, measured=f"{tw:.1f}",
                    expected=">= 4 (to clear a failing booster, assumed)")
        burn = 4 * LAE_THRUST / (LAE_ISP * flight.G0) * 5.0
        yield check("abort: five seconds' burn from the tanks", burn <= propellant, measured=f"{burn:.0f}kg",
                    expected=f"<= the {propellant:.0f}kg in the tanks")
        # entry: the crew module alone, on its heat shield
        cm_kg = mass(cm).value / 1000
        run = flight.entry(cm_kg, math.pi * (R / 1000) ** 2, RS / 1000)
        yield check("entry: peak deceleration", run["g_peak"] <= 5.0, measured=f"{run['g_peak']:.1f}g",
                    expected="<= 5g (a deconditioned crew, supine, about NASA-STD-3001's: assumed)")
        needed, receded = flight.ablator_needed(run["load"], run["time"] + 300.0)
        yield check("entry: ablator thickness", needed <= T_ABL,
                    measured=f"{T_ABL:g}mm (needs {needed:.1f}mm: {receded:.1f}mm receded under "
                             f"{run['load'] / 1e7:.1f}kJ/cm², peak {run['q_peak'] / 1e4:.0f}W/cm²)",
                    expected="the recession plus the soak, x1.5")
        # landing: the crew module less the heat shield (dropped to open the airbags) and the forward cover
        landing = cm_kg - mass(cm.shield, cm.carrier, cm.cover).value / 1000
        for n, most in ((3, 7.6), (2, 8.5)):
            v = flight.descent(landing, MAIN_D, n)
            yield check(f"landing on {n} mains", v <= most, measured=f"{v:.1f}m/s at {landing:.0f}kg",
                        expected=f"<= {most:g}m/s (assumed: Orion's 2-of-3 figure is 8.5m/s)")
        canopy = math.pi * MAIN_D ** 2 / 4 * CANOPY_KG_M2
        pack = math.pi * 0.26 ** 2 * 0.48
        yield check("main parachute packs", canopy / pack <= 650,
                    measured=f"{canopy / pack:.0f}kg/m³ ({canopy:.0f}kg canopy in {pack * 1000:.0f}L)",
                    expected="<= 650kg/m³ (pressure packed, typical)")
        # the crew module's centre of mass: low and near the axis, so it flies heat shield first
        x, y, z = (v.value for v in centre_of_mass(cm))
        yield check("crew module: centre of mass height", z <= 0.3 * 2 * R, measured=f"z {z:.0f}mm "
                    f"({z / (2 * R):.2f} D), {math.hypot(x, y):.0f}mm off the axis",
                    expected="<= 0.3 D over the shield's nose (a statically stable capsule, typical)")


__main_part__ = Capsule

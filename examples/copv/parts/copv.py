"""A 6.8 L, 300 bar breathing-air cylinder: aicad's composite overwrapped pressure vessel (the COPV generality test,
2026-10-28).

Intake (assumed: this is an example, the size Daniel's "maybe we can do a copv next?" left open):
- Purpose: the air bottle on a firefighter's breathing set (SCBA): 6.8 L of water capacity filled to 300 bar
  (working pressure, given by the class: the common European SCBA size), tested at 450 bar (1.5 x, ISO 11119-2 7.2.4
  e: working at most 0.67 x the test pressure) and bursting at no less than 900 bar (twice the test pressure).
- Compared with (given by the maker's page, kbcylinders.com, product CFFC157-6.8-30-A): Ø157 x 528mm, 3.8kg, a
  seamless aluminium liner fully wrapped in carbon fibre, an M18x1.5 valve thread, tested at 450 bar to EN 12245.
- Construction (typical, assumed: the makers' own are not open): a Type 3 cylinder. A seamless 6061-T6 aluminium
  liner (drawn and spun, its neck machined) carries part of the load and keeps the gas in; carbon fibre (T700S in
  epoxy) is wound over it in helical layers that cover the domes and hoop layers on the cylinder, and a thin E-glass
  hoop layer goes over them against knocks. The liner's neck takes the valve on an EN 144-1 M18x1.5 thread.
- Plain, not fancy: no valve (bought, and sold apart), no foot ring, no paint or label.

Options considered:
1. Type 3: a load-sharing aluminium liner, carbon over it (chosen). The common SCBA cylinder; its liner is the
   mandrel it is wound on, and autofrettage (a first pressure above the test pressure that yields the liner) leaves
   the liner in compression, which is what gives it a fatigue life.
2. Type 4: a polymer (HDPE or PA) liner with metal bosses at its poles: lighter, but the liner carries nothing, the
   bosses are separate parts the plies must hold (a boss blow-out check aicad does not have), and gas permeates.
3. Type 2: a steel or aluminium cylinder hoop-wrapped only: the metal domes carry the axial load, so it is heavier;
   no helical winding to test.

Layout (z up the axis, mm): the liner's cylinder from z 0 to `LENGTH`, an isotensoid dome above (to z 431) and below,
the neck above the fore dome's polar opening (r 16mm) to z 456, and a boss stub below the aft one (the winding
machine's shaft holds it). The helical plies (3 layers of 0.6mm at ±12.6deg, the geodesic angle for the 16mm
opening) cover the liner from neck to boss, thickening toward each opening (1.8mm on the cylinder, 6.0mm at the
neck); the hoop plies (8 of 0.4mm) run 16mm onto each dome, each ply stepping back 2mm at its ends, so the cylinder
has all eight of them to its very ends; the glass cover (one of 0.5mm) covers the cylinder.

How it is made: the liner is drawn from a 6061 slug, its ends spun closed and its neck machined and threaded, then
heat treated to T6. It turns on a winding machine on its neck and boss: the helical layers (a band of 10mm, eight
tows, at ±12.6deg, turning at the openings), the hoop layers and the glass layer, wet with epoxy. Cured in an oven,
then autofrettaged at 520 bar (the liner yields; the plies hold it), proof tested at 450 bar, and its valve fitted.

What aicad checks: the capacity (6.8 L), the size and mass against the maker's; the strength by `VESSEL.checks`:
the burst against 900 bar and that it starts in the hoop plies (a side-wall split), ISO 11119-2's fibre stress ratio
(2.4 for carbon), the liner after autofrettage (its compression at zero, its stress at 300 and 450 bar), its fatigue
over 10,000 fills to the test pressure and the fibres' bridging; the neck's thread holding the valve's end load at
the test pressure; and the layers apart. The burst is read over the whole vessel, domes included. What it does not:
the liner's stress and fatigue on the domes and in the neck (the cylinder's only), impact and damage tolerance,
stress rupture, fire (a pressure relief device), temperature, the valve's seal and the tows' winding pattern on the
machine."""
from aicad import (Assembly, Datum, Holes, N, Part, Revolve, build_order, check, hole, mass, mm, no_interference,
                   thread)
from aicad.kits import composite, fluid

bar = composite.bar
M18 = thread.metric("M18x1.5")  # EN 144-1's thread for a small cylinder's valve

# --- the cylinder's figures --------------------------------------------------------------------------------------
WORKING, TEST, AUTOFRETTAGE = 300 * bar, 450 * bar, 520 * bar
CAPACITY = 6.8e6  # mm³ of water
LISTED_OD, LISTED_LENGTH, LISTED_MASS = 157.0, 528.0, 3800.0  # mm, mm, g (KB Cylinders CFFC157-6.8-30-A)

# --- the liner and its winding -------------------------------------------------------------------------------------
DOME = composite.Dome.isotensoid(73.25 * mm, 16 * mm)  # the netting dome for the neck's 16mm polar opening
LENGTH = 378 * mm  # the cylinder: what the capacity asks for between the domes
VESSEL = composite.Vessel(DOME, LENGTH,
                          liner=composite.Liner(composite.AL6061_T6, 2.7 * mm, neck=25 * mm, boss=12 * mm),
                          helical=composite.Plies(composite.T700_EPOXY, 3, 0.6 * mm),
                          hoop=composite.Plies(composite.T700_EPOXY, 8, 0.4 * mm, reach=(16 * mm, 16 * mm)),
                          cover=composite.Plies(composite.EGLASS_EPOXY, 1, 0.5 * mm, reach=(0 * mm, 0 * mm)),
                          band=10 * mm)
MOUTH = VESSEL.top + VESSEL.liner.neck  # the neck's end
THREAD = 16  # mm of the valve's thread in the neck (assumed: EN 144-1's M18x1.5 valves run about 16mm)


class Liner(Part):
    """The liner: 6061-T6, 2.7mm on the cylinder, thickening to 5.4mm at each opening; the neck with the M18x1.5
    valve thread, the aft boss stub the winding machine holds. Drawn and spun, then turned at the neck: modelled as a
    turned part (aicad has no drawing or spinning process). Its port `valve`: the neck's end, n up."""

    process = "turn"
    material = "aluminium_6061"
    colour = "#C8CCD0"  # bare aluminium

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(VESSEL.liner_section().on(self.axial))
        self.cavity = Revolve(VESSEL.cavity_section().on(self.axial), cut=True)
        self.mouth = Datum.frame(at=(0 * mm, 0 * mm, MOUTH * mm), normal="+z")
        self.neck_hole = Holes(hole.tapped(M18, thread_length=THREAD * mm),
                               depth=(MOUTH - VESSEL.roof + 1) * mm).through(self.mouth)
        self.allow("turn-stock", reason="drawn from a slug and spun closed, not turned from bar: only its neck is "
                                        "turned")
        self.port("valve", self.mouth)


class Wound(Part):
    """A family of wound plies, revolved from its section."""

    process = "wound"

    def wound(self, section):
        self.axial = Datum.axial("+z")
        return Revolve(section.on(self.axial))


class Helical(Wound):
    """The helical plies: T700S/epoxy, three ±12.6deg layers over the whole liner, thickening toward the openings."""

    material = "carbon_epoxy"
    colour = "#2B2B2B"

    def build(self):
        self.body = self.wound(VESSEL.helical_section())


class Hoop(Wound):
    """The hoop plies: T700S/epoxy, eight layers at about 90deg over the cylinder and 16mm onto each dome, each
    2mm shorter at its ends."""

    material = "carbon_epoxy"
    colour = "#4A4A4A"

    def build(self):
        self.body = self.wound(VESSEL.hoop_section())


class Cover(Wound):
    """The cover: one E-glass/epoxy hoop layer over the carbon, against knocks and abrasion."""

    material = "glass_epoxy"
    colour = "#D9C98F"  # glass in epoxy, a pale amber

    def build(self):
        self.body = self.wound(VESSEL.cover_section())


class Cylinder(Assembly):
    """The cylinder: the liner and its three families of plies."""

    def build(self):
        self.liner = Liner()
        self.helical = Helical()
        self.hoop = Hoop()
        self.cover = Cover()
        self.on_liner = composite.wound(self.helical, onto=self.liner)
        self.on_helical = composite.wound(self.hoop, onto=self.helical)
        self.on_hoop = composite.wound(self.cover, onto=self.hoop)

    def checks(self):
        yield from VESSEL.checks(working=WORKING, test=TEST, autofrettage=AUTOFRETTAGE, cycles=10000,
                                 name="cylinder")
        litres = VESSEL.capacity() / 1e6
        yield check("capacity", abs(litres * 1e6 - CAPACITY) <= 0.01 * CAPACITY, measured=f"{litres:.3f}L",
                    expected="6.8L ±1%")
        od = 2 * VESSEL.cover_r()[1]
        yield check("diameter", abs(od - LISTED_OD) <= 0.02 * LISTED_OD, measured=f"Ø{od:.1f}mm",
                    expected=f"Ø{LISTED_OD:g}mm ±2% (the maker's)")
        long = MOUTH + DOME.depth + VESSEL.liner.boss
        yield check("length", abs(long - LISTED_LENGTH) <= 0.05 * LISTED_LENGTH, measured=f"{long:.0f}mm",
                    expected=f"{LISTED_LENGTH:g}mm ±5% (the maker's)")
        grams = mass(self).value
        yield check("mass", abs(grams - LISTED_MASS) <= 0.1 * LISTED_MASS, measured=f"{grams / 1000:.2f}kg",
                    expected=f"{LISTED_MASS / 1000:g}kg ±10% (the maker's)")
        # the valve's end load on the neck's thread at the test pressure, over the seal on its Ø18 face
        yield from fluid.thread_holds_ok(M18, THREAD * mm, TEST, 18 * mm, yield_strength=276 * N / mm / mm,
                                      safety=2, name="the neck's M18x1.5")
        yield no_interference(self.liner, self.helical)
        yield no_interference(self.helical, self.hoop)
        yield no_interference(self.hoop, self.cover)
        yield build_order(self)  # the plies are wound on the liner for good: it comes off as one


__main_part__ = Cylinder

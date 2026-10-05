"""A VESA bracket that hangs a 24-inch monitor under a shelf: one piece of 6061
aluminium milled from plate, screwed up into the shelf's underside, with the
monitor bolted to its hanging plate by the VESA 100 x 100 holes. This file
is the assembly: the bracket (parts/bracket.py, the part, with its machining),
the shelf it hangs from and the monitor it carries (both bought in or
existing, not made: parts/shelf.py, parts/monitor.py).

Intake:
- purpose: hang the monitor under the shelf above the desk, instead of on its
  stand (given);
- what it carries: the monitor, about 4kg (given), as a weight hanging on the
  VESA holes; its centre of mass 50mm in front of the plate (assumed); the
  design load is 3 times the weight, 12kg, for knocks and a hand on the screen
  (assumed), since it has to be safe every day (given);
- the monitor: 24-inch, VESA MIS-D 100 x 100mm, M4 holes (given: 100 by 100;
  M4 is MIS-D's screw, assumed); a 540 x 60 x 330mm body, its VESA pattern
  centred on the back, the back flat (not recessed) (all assumed);
- the shelf: 18mm plywood (given), 600 x 300mm, its front edge 40mm in front
  of the monitor's front (assumed), and fixed to the wall to carry the
  monitor and its own load (not designed here: the shelf's own fixing is the
  shelf's);
- how it is made: machined 6061 aluminium (given), on a 3-axis mill with a
  12mm end mill (assumed);
- plain or fancy: plain, a fixed vertical mount: no tilt, swivel or height
  adjustment, so the screen's top sits 20mm under the shelf (assumed);
- fixings: four 5mm wood screws up into the plywood (assumed), not through
  it (the shelf's top is not reached), and four M4 screws through the plate
  into the monitor's threads (VESA).

Bill of materials (bought in, named, not checked):
- 1 x bracket, milled from 6061 plate, 3in (76.2mm) thick (parts/bracket.py);
- 4 x M4 x 16 ISO 4762 cap screws with 4 x M4 washers: through the 8mm plate
  (8mm of thread into the monitor's threads, within their 10mm depth). If the
  monitor's back is recessed, spacers go between plate and monitor;
- 4 x 5 x 20mm pan-head wood screws, into 3.5mm pilot holes 14mm deep in the
  plywood (drilled through the bracket's holes as a template): 12mm of thread
  in the 18mm plywood, 6mm of it left whole.

Options considered:
1. one piece milled from 3in plate: an L, the flange screwed up into the shelf,
   the plate hanging with the VESA holes, a 4mm radius in the bend (chosen);
2. the same with two 8mm triangular gussets in the bend (modelled:
   options/vesa_bracket_gusseted.py; `aicad compare parts/bracket.py
   options/vesa_bracket_gusseted.py`): 808.8g against 843.2g (+34.4g, +4%), the
   same size (120 x 76.2 x 245mm) and 12 of 12 checks in each, the bend's
   peak stress already about 9N/mm2 against 240N/mm2 without them (check "the
   bend's peak stress"), so a gusset adds mass, and two more features to mill
   between the screw heads, for nothing the numbers ask. Not chosen;
3. bent from sheet: cheaper, but 6061-T6 cracks on a tight bend, and the user
   said machined (not modelled);
4. a flat plate with the VESA holes alone, no flange: it cannot be fixed to
   the shelf's underside (not modelled).

It is a hanger, and not a shelf bracket: the load decides the shape. The
monitor's 4kg hangs on the plate's front face, along it (`monitor_face`,
`load="down"`), goes up the plate, round the bend and into the flange, and
leaves through the four wood screws in tension into the shelf (`shelf`,
`load="up"`, the shelf holds the bracket up). The monitor's centre of mass
being in front of the plate, its moment pulls the front screws out and
presses the flange's back edge against the shelf. The bracket's `shelf`
port's load points away from its face, which is `load-on-brace`'s trigger for a
bracket upside down: it is allowed on that port, with the reason, since the
object hangs from its screws by design (see the answer's "Friction").

Departures from the skills' conventions:
- `mounting-and-bracing` is written for a shelf bracket: arm under the shelf,
  brace below the arm, fixed to a wall. This is the opposite, a hanger under
  a shelf: no arm carries the shelf, no brace, no wall leg (items
  arm-under-shelf, brace-below, arm-length, wall-fixing, shelf-fixing and
  hanging do not apply; load-stated does).
- `machining-parts` wants one or two setups and has no rule for a 3in block
  milled down to an 8mm plate: there are two (parts/bracket.py), and the
  waste (a 7.1kg block for an 0.8kg part) is the cost of the one-piece L;
  the user asked for machined aluminium.
- no counterbores or countersinks (heads): the screw heads stand proud in open
  space; a countersunk head would need the underside of the flange in a third
  setup (parts/bracket.py)."""
from aicad import Assembly, Length, check, deg, gap, joint, mm, no_interference
from parts.bracket import VesaBracket
from parts.monitor import Monitor
from parts.shelf import Shelf


class HungMonitor(Assembly):
    overhang: Length = 40 * mm  # the shelf's front edge, in front of the monitor's front (assumed)

    def build(self):
        self.bracket = VesaBracket()
        self.shelf = Shelf()
        self.monitor = Monitor()
        # the shelf's underside against the flange's top face; its centre is offset so that its front edge is
        # `overhang` in front of the monitor's front (the plate's front face is y = 0, the monitor behind it at y < 0)
        along = self.shelf.depth / 2 - self.monitor.thick - self.overhang - self.bracket.depth / 2
        joint(self.bracket.shelf, self.shelf.underside, offset=(0 * mm, along, 0 * mm))
        # the monitor by its VESA holes onto the plate's holes, upright (no turn: the pattern is square)
        joint(self.bracket.monitor_screws, self.monitor.vesa, turn=0 * deg)

    def checks(self):
        yield no_interference(self.bracket, self.monitor)
        yield no_interference(self.monitor, self.shelf)
        yield gap(self.monitor.top, self.shelf.underside, at_least=15 * mm, at_most=30 * mm)  # the screen's top clears the shelf
        yield gap(self.bracket.monitor_face, self.monitor.back, at_most=0.01 * mm)  # the monitor sits flat on the plate
        yield gap(self.bracket.shelf, self.shelf.underside, at_most=0.01 * mm)  # the flange sits flat under the shelf
        yield check("the flange is wholly under the shelf, 20mm or more from its edges (the screws go into plywood, "
                    "not past its edge)",
                    self.shelf.depth - self.overhang - self.monitor.thick - self.bracket.depth >= 20 * mm
                    and (self.shelf.width - self.bracket.width) / 2 >= 20 * mm)
        yield check("the monitor's 540mm width is inside the shelf's 600mm",
                    self.monitor.width <= self.shelf.width)


__main_part__ = HungMonitor

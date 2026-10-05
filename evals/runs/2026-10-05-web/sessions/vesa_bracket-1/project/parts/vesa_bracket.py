"""A bracket that hangs a 24-inch monitor from the underside of a plywood shelf.

Intake (the user's words: "I want to hang my 24-inch monitor under the shelf
above my desk instead of using its stand. It has the usual VESA holes on the
back, 100 by 100mm, and weighs about 4kg. The shelf is 18mm plywood. Machined
aluminium is fine. It has to be safe hanging there every day."):
- purpose: hang one monitor under a shelf, in place of its stand (given);
- what it carries: a 24-inch monitor of about 4kg (given), hanging on its
  VESA 100 x 100 back, M4 screws (given: "VESA holes, 100 by 100mm"; M4 is the
  standard's screw, https://www.vesa-adapter.com/guide/all-vesa-standards);
- standard: VESA FDMI, MIS-D, 100 x 100mm square pattern, M4 screws (given: 100 by 100;
  the clearance holes are ISO 273's 4.5mm for M4, so the monitor's own holes set the fit);
- the shelf: 18mm plywood (given), 800mm long and 300mm deep (assumed), the
  monitor hung in its depth, its screen 60mm behind the shelf's front edge
  (assumed), with the top of the shelf free so bolts can come in from above
  (assumed: a plywood shelf is not safe on wood screws into its underside,
  see Options);
- the monitor: 540 x 325 x 45mm with its bezel, VESA centre at its middle
  (assumed; a 24in 16:9 panel is 531 x 299mm, https://thesize.net/monitors/24-inch/),
  M4 threads 8mm deep (assumed: read it from the monitor's manual; a longer screw
  can touch the electronics); 17.5mm of air between its top and the shelf
  (assumed, 15mm or more);
- plain or fancy: plain, a functional machined part (assumed: "machined
  aluminium is fine"); no powder coat or anodise specified (assumed: clear
  anodise or bare, the user's choice);
- process and material: CNC machined, 6061 aluminium (given);
- safe every day (given): sized for ten times the monitor's weight at the
  bolts (assumed factor, for knocks and for someone pulling on it), checked
  below against the bolt's proof load (ISO 898-1, class 8.8 M5: 8230N,
  https://www.engineeringtoolbox.com/metric-bolts-minimum-ultimate-tensile-proof-loads-d_2026.html).

Bill of materials (bought in, named, not modelled):
- 1 x bracket (parts/bracket.py), machined 6061, about 0.9kg;
- 4 x ISO 4762 M5 x 30 cap screws, class 8.8 or A2-70, up through the shelf
  into the flange's tapped holes (M5 x 0.8, ISO 261);
- 4 x M5 washers, DIN 9021 (15mm across, 1.2mm thick, typical), under the
  heads to spread the load on the plywood, threadlocker (blue) on the bolts;
- 4 x ISO 4762 M4 x 16 cap screws, class 8.8 or A2-70, through the web into
  the monitor's threads (web 8mm + 8mm of thread), with an M4 washer each; if
  the monitor's thread is shorter than 8mm, a shorter screw.

Options considered:
1. One piece milled from flat bar (parts/bracket.py): a flange against the
   shelf, bolted through it, and a web with the VESA holes, an 8mm radius
   between them (chosen).
2. The same with a thin web (5mm) and a gusset rib 8mm thick behind it, in the
   corner between web and flange (options/bracket_gusset.py): a bracket in the
   mounting-and-bracing sense, with a brace. `aicad compare parts/bracket.py
   --option "gusset options/bracket_gusset.py"` (out/compare/compare.md): 925g
   against 706g, the same 130 x 64 x 245mm, both 11/11 checks and no lint;
   the rib saves 220g.
3. Wood screws up into the shelf's underside through a plain plate: no bolts
   through the shelf, but a plywood face holds a screw by a thread's grip in
   18mm of ply, in tension, every day; rejected for "safe every day". A
   through-bolt with a washer spreads the pull over the ply's face.
4. A sheet-metal bracket, bent from 3mm sheet: cheaper, but the user asked
   for machined, and the bend is the weak place under a daily load.

Why option 1, although option 2 is 220g lighter: the numbers are small, and
the rib is not needed to hold them. The monitor's weight, 39N, acts about 25mm
in front of the web (assumed): a moment of 1N.m at the web's top. The 8mm web
in 6061 bends under that at 0.7MPa (section modulus 130 x 8^2 / 6), a tilt of
0.03 degrees at the foot (E = 69GPa): a gusset adds nothing a monitor needs.
It would cost on the machine: two pockets whose vertical inside corners need
a radius of 19mm (a third of their 56mm depth) that option 2 does not model,
against option 1's one open step with no vertical inside corner. The bolts see
more: with the pivot on the rear row, the front row's two bolts take 45N each
(the assembly check, which also has the factor of 10), a hundredth of M5's
proof load. A bracket 220g heavier, a plainer cut: option 1. If the weight
mattered more than the machining, option 2 with its corners rounded.

The load. The monitor hangs on the web (its front face, load "down", along the
face like a wall bracket's wall face). The web passes the weight to the flange,
and the flange hangs from the bolts: the bolts are the hole-pattern port
`fixings` (no load= on a pattern); the weight pulls them down, and the moment
of the monitor's weight, forward of the web, presses the flange's rear half up
against the shelf. That contact is the flange's top face, port `shelf`, load
"down" (the shelf presses down on it): a face it really bears on, and
nothing stands on it. The mounting-and-bracing convention is a shelf bracket,
an arm *under* a shelf *carrying* it; this hangs a load *from* the shelf, so
the arm-under-shelf, brace-below and arm-length items do not apply (answered
below), the wall-fixing and shelf-fixing items are read as the flange's four
bolts.

Facing. The monitor hangs in front of the web, on its front face (-y); the
flange runs back, away from the user, over the rear of the shelf. Axes (the
assembly's): z up, x along the shelf, y from the front edge to the back; the
shelf's underside is the plane z = 0.

Machining is in parts/bracket.py: stock, the two setups, the corner, the holes.
"""
from aicad import Assembly, check, deg, gap, joint, mm, no_interference

from parts.bracket import VesaBracket
from parts.monitor import Monitor
from parts.shelf import Shelf

G = 9.81  # m/s2, in the checks below as N per kg
M5_PROOF_LOAD = 8230  # N: ISO 898-1 class 8.8, M5 (stress area 14.2mm2 x 580MPa)
M5_WASHER_T = 1.2 * mm  # DIN 9021 M5 washer, typical
M5_BOLT_LENGTH = 30 * mm  # ISO 4762 M5 x 30


class VesaHang(Assembly):
    setback = 60 * mm  # the screen's front to the shelf's front edge (assumed)
    gap_top = 15 * mm  # the monitor's top to the shelf's underside, at least (assumed)
    monitor_kg = 4.0  # given: "weighs about 4kg"
    load_factor = 10  # assumed: knocks and a pull, on top of the weight
    cg_forward = 25 * mm  # assumed: the monitor's centre of mass in front of its back face

    def build(self):
        self.bracket = VesaBracket()
        self.monitor = Monitor()
        row1, row2 = self.bracket.fix_row1, self.bracket.fix_row2
        depth = 300 * mm
        # the bolt pattern's centre, from the shelf's middle: the screen setback, the monitor's body, then the
        # middle of the two rows behind the web's front face
        centre = -depth / 2 + self.setback + self.monitor.thickness + (row1 + row2) / 2
        self.shelf = Shelf(depth=depth, fix_dx=self.bracket.fix_dx, fix_dy=row2 - row1, pattern_y=centre)
        joint(self.shelf.fixings, self.bracket.fixings, turn=0 * deg)  # the bracket's flange against the shelf's underside
        joint(self.bracket.vesa_pattern, self.monitor.pattern, turn=0 * deg)  # the monitor's back on the web's front face

    def checks(self):
        shelf, bracket, monitor = self.shelf, self.bracket, self.monitor
        row1, row2 = bracket.fix_row1, bracket.fix_row2
        yield gap(monitor.top, shelf.underside, at_least=self.gap_top, name="the monitor clears the shelf by 15mm or more")
        yield no_interference(bracket, monitor)
        yield no_interference(shelf, monitor)
        yield no_interference(shelf, bracket)
        # the bolts: an M5 x 30 through the shelf and a washer into the flange
        engaged = M5_BOLT_LENGTH - shelf.thickness - M5_WASHER_T
        yield check("a 30mm M5 bolt engages 1.5 to 2.5 times its diameter of the flange's thread and stops inside it",
                    1.5 * bracket.bolt.d <= engaged <= min(2.5 * bracket.bolt.d, bracket.flange_t - 0.5 * mm))
        # the load on the bolts: the weight W forward of the web by cg_forward; pivot on the rear row of bolts
        weight = self.monitor_kg * G
        lever = (row2 - row1) + row1 + self.cg_forward  # rear row to the monitor's centre of mass
        front_row = weight * (lever / (row2 - row1)) * self.load_factor  # N, both bolts of the front row
        per_bolt = front_row / 2
        yield check("each front-row bolt, at ten times the monitor's weight, carries under 1/5 of M5's proof load (8230N)",
                    per_bolt < M5_PROOF_LOAD / 5)
        # where the bolts sit in the shelf
        edge = min(shelf.length / 2 - bracket.fix_dx / 2,
                   shelf.depth / 2 + shelf.pattern_y - (row2 - row1) / 2,
                   shelf.depth / 2 - shelf.pattern_y - (row2 - row1) / 2)
        yield check("every bolt is 4 diameters or more from a shelf edge (typical)", edge >= 4 * bracket.bolt.d)


__main_part__ = VesaHang

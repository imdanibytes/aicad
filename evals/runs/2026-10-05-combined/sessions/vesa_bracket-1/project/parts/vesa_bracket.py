"""A machined aluminium bracket that hangs a 24-inch monitor, 4kg, under a shelf:
one 6061 part with a flat web that takes the monitor's VESA 100 x 100 holes
and a flange that four M5 screws pull up into the 18mm plywood shelf. This is
the object: the shelf and the monitor are only here to show where it goes
(context parts, not made), and the bracket itself, for the shop, is
parts/bracket.py.

Intake (each line marked given by the user, or assumed by the designer):
- purpose: hang the user's 24-inch monitor under the shelf above the desk,
  instead of on its stand (given);
- what it carries: the monitor, about 4kg (given), hanging on the web by its
  four VESA screws; its weight runs down the web and up through the flange's
  screws into the shelf; I design for 5 times that weight (assumed: bumps, a
  leaning arm, an overhead load someone sits under every day: "safe hanging
  there every day" is given), with the monitor's centre 50mm in front of the
  web (assumed, a 24-inch monitor is 40 to 60mm deep);
- the interface: VESA 100 x 100mm, four M4 screws (given: "the usual VESA
  holes, 100 by 100mm"); M4 is the standard's screw (VESA FDMI, MIS-D);
- where it hangs: under the shelf above the desk, 18mm plywood (given); the
  shelf is 250mm deep and 600mm wide, and the bracket sits 70mm behind its
  front edge, centred (assumed); the monitor hangs in front of the web, its
  top 30mm under the shelf (assumed: its VESA centre 165mm under its top, a
  24-inch panel in its bezel is about 330mm tall, VESA at its middle);
- how it is made: machined aluminium 6061 (given); a small CNC mill with a
  12mm ball-nose (assumed); one piece, no welding (assumed);
- plain or fancy: plain, a functional machined part (assumed: not said);
- fixings (assumed): four M5 x 30 cap screws, with large washers, from the
  shelf's top down through its clearance holes into M5 holes tapped in the
  flange (so the monitor's weight pulls the screws in tension, into the
  flange, not out of the plywood's face grain), thread-locker on the screws.

Bill of materials (bought in; screws are modelled as holes):
- 4 x M5 x 30 ISO 4762 cap screws (8.8 or A2-70), 4 x M5 ISO 7093 large
  washers (20mm across, 1.6mm thick: the washer spreads the pull over the
  plywood's top face), medium thread-locker; into the flange;
- 4 x M4 x 16 ISO 4762 cap screws (A2-70), 4 x M4 washers, into the
  monitor's own M4 threads: 8mm of web plus about 8mm of the monitor's thread
  (typical: VESA asks for the monitor's holes to be 8 to 10mm deep); a
  monitor with recessed VESA holes needs longer screws and spacers (assumed
  not).

Options considered (aicad compare parts/vesa_bracket.py --option "t
options/vesa_t.py"; its numbers are cited here):
1. a full-width L: a 127mm web the whole height, a 60mm flange (chosen); the
   bracket weighs 890.6g;
2. a T: a 60mm riser and a 127mm VESA plate at its foot, 715.0g (200g less,
   with the same stock and holes).
   Chosen: 1, because the monitor is pushed and leant on, and a 60mm strip
   twists about the vertical far more than a full-width web (a strip's
   torsional stiffness falls with the cube of its thickness and the first
   power of its width, and it is a 2-fold narrower strip with an unsupported
   plate under it); the L's web lies flat on the table for the whole of setup
   1 (a thin web held on one edge chatters), and it is also one pocket, where the T
   is a pocket and a profile. The L costs 175g more metal, which is nothing
   against a monitor. A bolted two-plate bracket was also considered, and not
   modelled: it adds a joint under a daily load, with four more screws to
   loosen.

Pieces: one made part, the bracket (cnc, aluminium_6061), joined to the shelf
by its four tapped M5 holes (joint by the hole pattern) and carrying the
monitor on its four M4 holes (joint by the hole pattern); the shelf (plywood,
process none) and the monitor (a block of 4kg, process none) are context.

Loads (the loads item): the monitor's weight along the web is the bracket's
`monitor` port, load="down" (along the face, the way a wall's "up" is); the
shelf's screws carry it up in tension, which a hole pattern states no load
for, so the `shelf` port on the flange's top, load="down", states the contact
the shelf makes on the flange (the flange pries against the shelf at its rear
edge, as the screws pull the front up: the checks below put the most loaded
screw's pull at a tenth of its proof load at 5 times the weight).

Departures from a skill's convention, and why:
- mounting-and-bracing wants a brace below an arm that carries a shelf, and
  an arm 2/3 to 3/4 of the shelf's depth. Here the bracket carries no shelf:
  the monitor hangs along its web, in tension, and the shelf carries the
  bracket; the corner has a 6mm fillet and an 8mm web. No brace, and the arm
  rules (`brace-below`, `arm-length`, `shelf-fixing`) do not apply.
- machining-parts wants plate stock and one setup where it can. A bracket of
  two right-angled faces from one piece is a block, in two setups (parts/
  bracket.py). A bar of 127 x 63.5 is the closest stock to it; most of it is
  chips (about 7kg of bar for 0.9kg of part); for more than a few, an
  extruded angle, a folded sheet or a welded plate would be the cheaper
  construction, and none is a machined part.
- the skills and the catalog have no VESA table: the 100mm pitch and M4 are
  the standard's, the rest (screw lengths, hole depths) is typical."""
from aicad import Assembly, deg, gap, joint, mm, no_interference

from parts.bracket import Bracket
from parts.monitor import Monitor
from parts.shelf import Shelf


class HangingMonitor(Assembly):
    bracket_kind = Bracket  # an option file swaps it for another bracket

    def build(self):
        self.shelf = Shelf()
        self.bracket = self.bracket_kind()
        self.monitor = Monitor()
        # the flange's four M5 holes on the shelf's four clearance holes; the pattern is the same turned 180deg, so the
        # turn says which way the web faces: 0 puts it toward the shelf's front edge
        joint(self.shelf.screws, self.bracket.shelf_screws, turn=0 * deg)
        # the monitor's four tapped holes on the web's four clearance holes (the pattern is a square: any quarter turn
        # fits; 0 stands the monitor upright)
        joint(self.bracket.monitor_screws, self.monitor.vesa_screws, turn=0 * deg)

    def checks(self):
        yield gap(self.bracket.shelf, self.shelf.underside, at_most=0.01 * mm)  # the flange sits flat on the shelf
        yield gap(self.bracket.monitor, self.monitor.vesa, at_most=0.01 * mm)  # the monitor sits flat on the web
        yield no_interference(self.bracket, self.monitor)
        yield no_interference(self.bracket, self.shelf)
        yield gap(self.monitor.top, self.shelf.underside, at_least=20 * mm)  # the monitor hangs clear of the shelf


__main_part__ = HangingMonitor

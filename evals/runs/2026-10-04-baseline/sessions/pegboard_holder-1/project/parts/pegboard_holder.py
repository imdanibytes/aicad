"""A printed rack for six screwdrivers, hung on the user's pegboard: the holder (parts/holder.py, printed PETG)
hooked onto the board (parts/pegboard.py: the user's hardboard sheet, context, not made) and checked against it.

Intake (each marked given, by the user, or assumed, by the designer):
- purpose: hold six screwdrivers on a pegboard over a workbench, handles up, shafts down through the holder (given);
- what it carries: six screwdrivers, the biggest shaft 8mm and the handles about 30mm across (given); about 250g
  each, 1.5kg in all (assumed: ordinary hand screwdrivers); no shaft thicker than 8mm, so all six holes take the
  biggest and a thinner shaft hangs in its hole while its handle stands on the shelf (assumed);
- the board: quarter-inch holes an inch apart (given); 1/8in tempered hardboard, 3.175mm (assumed: the common one;
  `board_t=6.35mm` in Holder takes a 1/4in board);
- it must not come off the board when a screwdriver is pulled out (given): see "Staying on";
- plain or fancy: plain, one printed part, no fixings or tools to hang it (assumed);
- process and material: FDM, PETG (given), on a 220 x 220 x 250mm printer with a 0.4mm nozzle (assumed);
- layout: one row of six, 38.1mm (1.5in) apart, so a 30mm handle has 8mm either side (assumed).

Options considered:
1. one bar, a row of six holes (chosen): the plain rack, 228.6mm long, 38mm deep;
2. two zigzag rows of three, 25.4mm apart along the board and 25mm apart in depth (options/zigzag.py): `aicad
   compare parts/holder.py --option "zigzag options/zigzag.py"` gives 47.2 x 228.6 x 37.9mm and 166.0g against
   72.2 x 152.4 x 37.9mm and 167.2g, both with 10/10 checks and no lints. The zigzag prints shorter (152mm tall on
   a 63mm foot, against 229mm on a 38mm foot) but its shelf is 63mm deep, so its handles stand 26.5 and 51.5mm
   in front of the board (39mm on average) against 26.5mm: 1.5 times the lever on the pegs. The row is the plain,
   conventional rack and the lever is the cost that matters on a board; the zigzag is the answer if the tall print
   gives trouble;
3. straight pegs only, or one hook: a pull on a screwdriver lifts it straight off the board, so not chosen.

Staying on: the holder hangs on two hooks and rests on two lower pegs, in a column of the board each, 6 holes
(152.4mm) apart. Each hook is a peg through a hole with a leg dropping 4mm behind the board, so it cannot slide
off toward you; each lower peg is a straight peg in the hole an inch below, with 0.6mm of play in it, so the
holder cannot lift the 4mm a hook needs to free itself (a screwdriver's friction pulls up, not out). To take it
off, tilt the shelf's front down to draw the lower pegs out, then lift the hooks off.

Pieces: the holder (fdm, PETG; one body, the shelf, plate and pegs fuse) and the board (process none, hardboard, the
user's, a context part). The board is placed so its middle row of holes is the lower pegs' row and the holder is
seated on the holes' lower edges, 0.3mm below the pegs' nominal height, the play a peg has in its hole. Checks:
the holder's back lies on the board (`gap`, 0), its pegs go through the holes with no interference
(`no_interference`), each leg stands 1mm behind the board's back (`gap`, 0.5 to 2mm), and each hook and lower peg
rests on its hole's lower edge (`gap`, 0).

Loads (`aicad inspect`): `shelf` (the handles rest on it, "down"); `back` (the board holds the plate, "+x");
`hook_seat_j` and `peg_seat_j` (the hole's lower edge holds each peg, "up"); `hook_lock_j` (the board's back
stops the leg, "-x"). The pegs rest on round hole edges, a line, and the legs stand 1mm behind the board until the
holder is pulled off: `load-unsupported` is allowed on those six ports, in holder.py, with that reason.

Printing and the departure from a skill's convention are in parts/holder.py's docstring (standing on one end, hooks
in the layers' plane; no 1mm fillet at the pegs' roots, which lie in the board's holes).

Bill of materials: nothing bought in; the board is the user's."""
import math

from aicad import Assembly, check, gap, mm, no_interference
from parts.holder import PEG_BACK, PEG_H, Holder
from parts.pegboard import HOLE, PITCH, ROWS, THICKNESS, Pegboard


class PegboardHolder(Assembly):
    def build(self):
        # the board's middle row of holes is the holder's lower pegs' row (z = 6mm, half the shelf)
        self.board = Pegboard().at(-THICKNESS / 2, 0 * mm, 6 * mm - ROWS * PITCH / 2)
        # seated: the pegs' flats rest on the holes' lower edges (the flat's far corner meets the round hole)
        sit = math.sqrt((HOLE / mm / 2) ** 2 - (PEG_BACK / mm) ** 2) - PEG_H / mm / 2
        self.holder = Holder().at(0 * mm, 0 * mm, -sit * mm)

    def checks(self):
        yield no_interference(self.holder, self.board)
        yield gap(self.holder.back, self.board.front, at_most=0.01 * mm)
        for j in range(2):
            yield gap(getattr(self.holder, f"hook_lock_{j}"), self.board.back, at_least=0.5 * mm, at_most=2 * mm)
            yield gap(getattr(self.holder, f"hook_seat_{j}"), self.board.hole_walls, at_most=0.01 * mm)
            yield gap(getattr(self.holder, f"peg_seat_{j}"), self.board.hole_walls, at_most=0.01 * mm)


__main_part__ = PegboardHolder

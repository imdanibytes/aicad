"""Option B for the Pi case: the lid screwed into corner bosses, the common design, instead of the hold-down
posts on the board's own holes (parts/pi_case.py, option A). The corner bosses need the board 6.5mm from the
SD end's wall to clear its corners, and no boss fits at the sockets' end (the board's USB and Ethernet side is
a web 1.2mm from the outside, its USB-C side 1mm from the wall), so only two bosses, at the SD end, hold the
lid: the compare sheet shows the cost. It is kept out of parts/ (aicad test builds every file there).

    aicad compare parts/pi_case.py --option "bosses options/pi_case_bosses.py" --root ."""
from aicad import Length, mm
from parts.pi_case import Case, Lid, PiCase


class BossCase(Case):
    bosses = True


class BossLid(Lid):
    bosses = True


class PiCaseBosses(PiCase):
    gap_left: Length = 6.5 * mm  # the bosses' corners clear the board's
    case_class = BossCase
    lid_class = BossLid


__main_part__ = PiCaseBosses

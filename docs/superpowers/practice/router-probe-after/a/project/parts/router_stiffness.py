"""A probe of what aicad can say about the router's stiffness: the machine of parts/router.py, with only holds()
checks (a 30N cut at the tip, the design point of parts/router.py). Kept as evidence for the report."""
from aicad import *

from parts.router import CUT, Router


class Stiffness(Router):
    """The router; its checks are only the stiffness questions."""

    def checks(self):
        tip = Load(self.x.cutter.tip, (CUT, 0 * N, 0 * N), kind="short")
        # 1. the X beam alone, held at its ends by the uprights, the cut at the tip: how far does the tip move?
        yield holds(self.x.bed, loads=tip, supports=[Support(self.left), Support(self.x.mplate)],
                    deflection=0.05 * mm)
        # 2. the gantry's frame: beam, uprights, brackets, standing on the Y plates
        yield holds(self.left, self.x.bed, self.x.mplate, loads=tip,
                    supports=[Support(self.pl), Support(self.pr)], deflection=0.05 * mm)
        # 3. the cross members under the Y beds (extrusion has catalogue sections)
        yield holds(self.member1, self.member2, loads="weight")


__main_part__ = Stiffness

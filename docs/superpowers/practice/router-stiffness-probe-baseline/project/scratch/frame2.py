"""holds() on the gantry: the X beam, both uprights, the foot brackets and the base, the cut at the beam's rail plane."""
from aicad import *
from parts.router import Router


class Trial(Router):
    def checks(self):
        path = (self.x.bed, self.left, self.x.mplate, self.brackets_l, self.brackets_r, self.base)
        port = self.x.bed.rail_mid
        for name, f in (("x", (30 * N, 0 * N, 0 * N)), ("y", (0 * N, 30 * N, 0 * N)), ("z", (0 * N, 0 * N, -30 * N))):
            yield holds(*path, loads=Load(port, f, kind="short"), supports=Support(self.base, "feet"),
                        name=f"gantry-{name}")


__main_part__ = Trial

"""The CNC kit (engine spec §2.7): what makes a mechanism a machine tool, kept out of aicad's core.

    from aicad.kits import cnc

    self.spindle = cnc.Spindle("DC52_500W", nose=45 * mm)             # a spindle or trim router, clamped by its band
    self.cutter = cnc.EndMill("C3D_201", collet="ERM11")             # its tip where the collet's hold leaves it
    cut = cnc.cutting_force("hardwood", self.cutter, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm)
    yield cnc.tip_ok(self.cutter.tip, self.spoil, load=30 * N, cut=cut, within=0.1 * mm, by=[x, y, z])
    yield cnc.controller_ok(self)                                    # grbl's `$` settings and FluidNC's axes

- the cutting head: `Spindle`, `EndMill`, their catalogue (`tool_data`: `spindle()`, `collet()`, `end_mill()`,
  `SPINDLES`, `COLLETS`, `END_MILLS`) and `cutting_force` (`aicad help cutting`);
- `tip_ok`: `structure.stiffness_ok` with a tool at its point (the cutter at its cut's peak, the spindle's nose, the
  routers' reference figures; `aicad help tip`);
- `controller_ok`: the motion controller's settings from the model, and the fab pack's `controller/` (grbl `$`
  settings, FluidNC's axes, commissioning; `aicad help controller`);

Today's names stay: `aicad.parts.Spindle`, `aicad.parts.EndMill`, `aicad.parts.cutting_force`, `aicad.controller_ok`,
`mech.tip_ok`, `mech.Dial` and every old module path are these. Pure Python: never imports OCP or `aicad.kernel`."""
# the catalogue first: `aicad.parts` re-exports this kit's parts under their old names (Spindle, EndMill,
# cutting_force), so a first import of the kit loads it before the kit's own modules ask it for their bases
import aicad.parts  # noqa: F401
from aicad.kits.cnc import tool_data
from aicad.kits.cnc.controller import FIRMWARES, ControllerOk, Firmware, controller_ok
from aicad.kits.cnc.cutting import CUT_MATERIALS, CutForces, CutMaterial, cutting_force
from aicad.kits.cnc.tip import Dial, TipOk, tip_ok
from aicad.kits.cnc.tool_data import (COLLETS, END_MILLS, SPINDLES, ColletSpec, EndMillSpec, SpindleShaft, ToolSpec,
                                      collet, end_mill, spindle)
from aicad.kits.cnc.tools import EndMill, Spindle

__all__ = ["COLLETS", "CUT_MATERIALS", "END_MILLS", "FIRMWARES", "SPINDLES", "ColletSpec", "ControllerOk",
           "CutForces", "CutMaterial", "Dial", "EndMill", "EndMillSpec", "Firmware", "Spindle",
           "SpindleShaft", "TipOk", "ToolSpec", "collet", "controller_ok", "cutting_force", "end_mill", "spindle",
           "tip_ok", "tool_data"]

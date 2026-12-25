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
- `homing`: a controller's homing a limit switch is read against (`mech.trips_ok(..., homing=)`: `GRBL` for grbl's defaults);
- `pull_up`: grbl's input pull-up, 5mA, declared for the MKS DLC32 (`aicad.kits.wiring.pull_ups`): what a signal input
  on it draws where its port states no `amps=`;
- the drag chain: `DragChain` (`chains`; a slide rolls it, `mech.Slide(..., chains=[self.chain])`, and a sweep re-solves
  it at each pose by its `aicad.flexible` re-solver, `kernel.chain_body.ChainBody`) and its catalogue (`chain_data`:
  `drag_chain()`, `ChainSpec`, `CHAINS`, igus' series 08 by name, `cnc.IGUS_08_20_R38`).

The kit sells a machine's frame, head, boards and drag chains (`Kit(rows=...)`, open core O5): `Extrusion`, `TNut`,
`Bracket` (`frame_data`: `HFS5_2040`, `HNTT5_5`, ...), `Spindle`, `EndMill` (`tool_data`), `Board` (`board_data`:
`MKS_DLC32`, `ARDUINO_UNO`, ...) and `DragChain` (`chain_data`: `IGUS_08_20_R38`, ...), each found by `aicad catalog`
and imported from here (`from aicad.kits.cnc import HFS5_2040`). Pure Python: never imports OCP or `aicad.kernel`."""
from importlib import import_module

from aicad.core.relations import RelationKind
from aicad.kit import Kit, register
from aicad.kits.cnc import board_data, chain_data, cnc_kinds, cnc_materials, cnc_traits, frame_data, tool_data
from aicad.kits.cnc.board_data import *  # noqa: F403 (the boards' data)
from aicad.kits.cnc.boards import Board
from aicad.kits.cnc.chain_data import *  # noqa: F403 (the drag chains' data)
from aicad.kits.cnc.chains import DragChain, SlotPort
from aicad.kits.cnc.frame import Bracket, Extrusion, TNut
from aicad.kits.cnc.frame_data import *  # noqa: F403 (the frame's data)
from aicad.kits.cnc.tool_data import *  # noqa: F403 (the cutting head's data)
from aicad.kits.cnc.tools import EndMill, Spindle

# name -> the kit's module it is read from, on first use (PEP 562): the catalogue loads, never tip_ok or the
# controller's measure
_NAMES = {
    **dict.fromkeys(("FIRMWARES", "ControllerOk", "Firmware", "controller_ok"), "aicad.kits.cnc.controller"),
    **dict.fromkeys(("CUT_MATERIALS", "CutForces", "CutMaterial", "cutting_force"), "aicad.kits.cnc.cutting"),
    **dict.fromkeys(("GRBL", "Homing"), "aicad.kits.cnc.homing"),
    **dict.fromkeys(("Dial", "TipOk", "tip_ok"), "aicad.kits.cnc.tip"),
}


def __getattr__(name: str):
    """One of the kit's names, read from its own module on first use (PEP 562)."""
    module = _NAMES.get(name)
    if module is None:
        raise AttributeError(f"module '{__name__}' has no attribute '{name}'")  # builtin-ok: the attribute protocol
    value = globals()[name] = getattr(import_module(module), name)
    return value

from aicad.kits.cnc import pull_up  # noqa: F401  grbl's input pull-up, declared for its boards on import

CATALOGUE = ["Board", "Bracket", "DragChain", "EndMill", "Extrusion", "SlotPort", "Spindle", "TNut", "board_data",
             "chain_data", "frame_data", "tool_data", *board_data.__all__, *chain_data.__all__, *frame_data.__all__,
             *tool_data.__all__]
__all__ = sorted({*_NAMES, *CATALOGUE})

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/cnc.kit`
KIT = register(Kit(
    name="cnc", module=__name__, requires=("devices", "mech", "structure", "wiring"),
    summary="a machine tool's frame, head, boards, drag chains and controller: Extrusion, TNut, Bracket, Spindle, "
            "EndMill, Board, DragChain, cutting_force, tip_ok, controller_ok, homing",
    packs=("aicad.kits.cnc.kernel.fab_controller",),  # the fab pack's controller/ (a passing controller_ok)
    traits=cnc_traits.TRAITS,
    rows=("aicad.kits.cnc.frame_data:ITEMS", "aicad.kits.cnc.tool_data:ITEMS", "aicad.kits.cnc.board_data:ITEMS",
          "aicad.kits.cnc.chain_data:ITEMS"),
    kinds=cnc_kinds.KINDS,
    materials=cnc_materials.MATERIALS,  # its spindles' and extrusions' pseudo-materials (effective densities)
    # W1: a cutter jointed at a Spindle's nut is held in its collet, its shank drawn inside the nose by design
    relation_kinds=(RelationKind("collet", "none", True, True, False,
                                 "a cutter held in a spindle's collet: its shank drawn inside the nose by design; "
                                 "joined, clamped in", ("clamped in", "clamped round")),),
    relation_finders=("aicad.kits.cnc.kernel.collet_relations:find",)))

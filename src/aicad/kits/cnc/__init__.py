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
- `pull_up`: grbl's input pull-up, 5mA, declared for the MKS DLC32 (`aicad.electrics.pull_ups`): what a signal input
  on it draws where its port states no `amps=`;
- the drag chain: `DragChain` (`chains`; a slide rolls it, `mech.Slide(..., chains=[self.chain])`, and a sweep re-solves
  it at each pose by its `aicad.flexible` re-solver, `kernel.chain_body.ChainBody`) and its catalogue (`chain_data`:
  `drag_chain()`, `ChainSpec`, `CHAINS`, igus' series 08 by name, `cnc.chain_data.IGUS_08_20_R38`).

The catalogue sells the kit's parts too (`aicad.parts.Spindle`, `aicad.parts.EndMill`, `aicad.parts.cutting_force`), and
`aicad.controller_ok` is the kit's. Pure Python: never imports OCP or `aicad.kernel`."""
# the catalogue first: `aicad.parts` re-exports this kit's parts under their old names (Spindle, EndMill,
# cutting_force), so a first import of the kit loads it before the kit's own modules ask it for their bases
import aicad.parts  # noqa: F401, E402
from aicad.kit import Kit, register  # noqa: E402
from importlib import import_module  # noqa: E402

# name -> the kit's module it is read from, on first use (PEP 562): `aicad.parts` loads the cutting head, never
# tip_ok or the controller's measure
_NAMES = {
    **dict.fromkeys(("FIRMWARES", "ControllerOk", "Firmware", "controller_ok"), "aicad.kits.cnc.controller"),
    **dict.fromkeys(("CUT_MATERIALS", "CutForces", "CutMaterial", "cutting_force"), "aicad.kits.cnc.cutting"),
    **dict.fromkeys(("GRBL", "Homing"), "aicad.kits.cnc.homing"),
    **dict.fromkeys(("Dial", "TipOk", "tip_ok"), "aicad.kits.cnc.tip"),
    **dict.fromkeys(("COLLETS", "END_MILLS", "SPINDLES", "ColletSpec", "EndMillSpec", "SpindleShaft", "ToolSpec",
                     "collet", "end_mill", "spindle"), "aicad.kits.cnc.tool_data"),
    **dict.fromkeys(("EndMill", "Spindle"), "aicad.kits.cnc.tools"),
}


def __getattr__(name: str):
    """One of the kit's names, read from its own module on first use (PEP 562)."""
    module = _NAMES.get(name)
    if module is None:
        raise AttributeError(f"module '{__name__}' has no attribute '{name}'")  # builtin-ok: the attribute protocol
    value = globals()[name] = getattr(import_module(module), name)
    return value

# the drag chain, read at once: the catalog lists its part class (`aicad.library`) and its rows by name
from aicad.kits.cnc.chain_data import CHAIN_10X15, CHAINS, IGUS_08_CHAINS, ChainSpec, drag_chain  # noqa: E402
from aicad.kits.cnc.chains import DragChain, SlotPort  # noqa: E402
from aicad.kits.cnc import pull_up  # noqa: F401, E402  grbl's input pull-up, declared for its boards on import

__all__ = sorted([*_NAMES, "CHAINS", "CHAIN_10X15", "ChainSpec", "DragChain", "IGUS_08_CHAINS", "SlotPort",
                  "drag_chain"])

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/cnc.kit`
KIT = register(Kit(
    name="cnc", module=__name__, requires=("devices", "mech"),
    summary="a machine tool's head and controller: Spindle, EndMill, cutting_force, tip_ok, controller_ok, homing",
    packs=("aicad.kits.cnc.kernel.fab_controller",)))  # the fab pack's controller/ (a passing controller_ok)

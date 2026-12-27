"""The resin kit: `process = "sla"`, a part cured from liquid resin layer by layer against a film (SLA, MSLA, DLP).

- `resin_process`: the process and what each of its lints measures; `resin_settings`: `[sla]`, the printer, its
  layers and the limits, each on its source or marked provisional; `resin_materials`: the resins, and the limits a
  resin may give its own of;
- `pry_notch`: `resin.PryNotch`, the feature that lets a screwdriver under a flat print; `kernel/notch_cut` builds it;
- `kernel/way_under`: whether there is such a place already;
- `kernel/resin_layers`: a body read layer by layer in the way it prints; `kernel/resin_lints`: the lints over that
  reading; `kernel/fab_resin`: the fab pack's `resin.md` (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.resin.pry_notch import PryNotch
from aicad.kits.resin.resin_materials import MATERIALS, PROPERTIES
from aicad.kits.resin.resin_process import PROCESSES
from aicad.kits.resin.resin_settings import SETTINGS

__all__ = ["PryNotch"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/resin.kit`
KIT = register(Kit(
    name="resin", module=__name__,
    summary="resin printing: the sla process, its lints (supports in holes, suction cups, large layers, the first "
            "layers' swelling, a way under for a screwdriver, which way up), two resins and the fab pack's resin.md",
    processes=PROCESSES, settings=SETTINGS, properties=PROPERTIES, materials=MATERIALS))

"""Moved to `aicad.kits.cnc.kernel.fab_controller` (engine spec §2.7, E7: CNC out of the core, into `aicad.kits.cnc`): this name is the same module, kept so existing imports work."""
import sys

from aicad.kits.cnc.kernel import fab_controller as _moved

sys.modules[__name__] = _moved

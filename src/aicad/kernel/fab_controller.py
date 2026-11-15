"""Moved to `aicad.kits.cnc.kernel.fab_controller` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.kits.cnc.kernel import fab_controller as _moved

sys.modules[__name__] = _moved

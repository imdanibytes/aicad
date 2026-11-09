"""Moved to `aicad.processes.sheet.kernel.bend_order` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.sheet.kernel import bend_order as _moved

sys.modules[__name__] = _moved

"""Moved to `aicad.processes.wood.kernel.fab_wood` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.wood.kernel import fab_wood as _moved

sys.modules[__name__] = _moved
